# webhook_server.py
import os
import io
import json
import hmac
import hashlib
import traceback
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, request, jsonify
from procure_ai.utils.store import init_db, get_by_message_id, append_history, save_conv
from procure_ai.tools.email.email_tool import EmailTool
from procure_ai.agents.lead_intake import LeadIntakeAgent
from procure_ai.agents.sourcing_agent import SourcingAgent
from procure_ai.agents.quote_builder import QuoteBuilderAgent
from procure_ai.agents.router import OrchestratorAgent

import uuid
from pathlib import Path

# optional pandas for attachments parsing
try:
    import pandas as pd
except Exception:
    pd = None

app = Flask(__name__)
init_db()

# build router once
email_tool = EmailTool()
intake = LeadIntakeAgent(api_key=os.getenv("GEMINI_API_KEY"))
sourcing = SourcingAgent(email_tool=email_tool)
quote_builder = QuoteBuilderAgent()
router = OrchestratorAgent(intake, sourcing, quote_builder, email_tool)

MAILGUN_API_KEY = os.getenv("MAILGUN_API_KEY")  # used to verify inbound signatures
TMP_DIR = Path(__file__).resolve().parent / "tmp"
TMP_DIR.mkdir(parents=True, exist_ok=True)


@app.route("/", methods=["GET"])
def index():
    return "✅ Procure-AI webhook running. POST to /mailgun/inbound to receive Mailgun inbound messages."


def verify_mailgun_signature(form):
    """
    Mailgun sends timestamp, token, signature.
    Verify: HMAC_SHA256(api_key, timestamp + token) == signature
    If MAILGUN_API_KEY not set, skip verification (dev).
    """
    if not MAILGUN_API_KEY:
        # Not configured — skip verification in dev, but log warning
        print("⚠️ MAILGUN_API_KEY not set — skipping Mailgun signature verification (dev only).")
        return True

    timestamp = form.get("timestamp")
    token = form.get("token")
    signature = form.get("signature")
    if not (timestamp and token and signature):
        print("⚠️ Mailgun signature fields missing.")
        return False

    msg = f"{timestamp}{token}".encode("utf-8")
    computed = hmac.new(MAILGUN_API_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    valid = hmac.compare_digest(computed, signature)
    if not valid:
        print("⚠️ Mailgun signature verification failed.")
    return valid


def normalize_message_id(mid):
    """Normalize message-id string - strip whitespace and ensure angle brackets if present."""
    if not mid:
        return None
    mid = mid.strip()
    # It's common to have or not have angle brackets; store as-is but try both forms when matching
    return mid


def try_parse_attachments(req, event):
    """
    If request.files contains attachments (multipart form), save and try to parse.
    For file types CSV/XLSX we parse into rows and attach to event['attachments'] as list of dicts.
    """
    parsed_attachments = []
    # Mailgun sometimes provides attachment URLs in form fields; we only handle multipart attachments here.
    if req.files:
        for name, fh in req.files.items():
            try:
                filename = fh.filename or f"attachment_{name}"
                target = TMP_DIR / filename
                fh.save(target)
                parsed = {"filename": str(target), "parsed": None}
                # attempt parse if pandas available
                if pd:
                    try:
                        if filename.lower().endswith(".csv"):
                            df = pd.read_csv(target)
                            parsed["parsed"] = df.to_dict(orient="records")
                        elif filename.lower().endswith((".xls", ".xlsx")):
                            df = pd.read_excel(target)
                            parsed["parsed"] = df.to_dict(orient="records")
                    except Exception as e:
                        parsed["parsed_error"] = str(e)
                parsed_attachments.append(parsed)
            except Exception as e:
                parsed_attachments.append({"filename": name, "error": str(e)})
    if parsed_attachments:
        event["attachments"] = parsed_attachments
    return event


@app.route("/mailgun/inbound", methods=["POST"])
def mailgun_inbound():
    try:
        # verify signature first (if available)
        if not verify_mailgun_signature(request.form):
            return jsonify({"success": False, "error": "mailgun_signature_failed"}), 400

        sender = request.form.get("from")
        subject = request.form.get("subject")
        # Mailgun commonly uses 'body-plain' or 'stripped-text'
        body_plain = request.form.get("body-plain") or request.form.get("stripped-text") or ""
        # message id fields can vary in capitalization
        message_id = request.form.get("Message-Id") or request.form.get("message-id") or request.form.get("Message-ID")
        in_reply_to = request.form.get("In-Reply-To") or request.form.get("in-reply-to")

        # normalize
        message_id = normalize_message_id(message_id)
        in_reply_to = normalize_message_id(in_reply_to)

        # Try mapping reply to conversation via In-Reply-To OR message-id (both forms)
        conv = None
        if in_reply_to:
            conv = get_by_message_id(in_reply_to)
            if not conv:
                # try toggling angle brackets
                alt = in_reply_to
                if in_reply_to.startswith("<") and in_reply_to.endswith(">"):
                    alt = in_reply_to[1:-1]
                else:
                    alt = f"<{in_reply_to}>"
                conv = get_by_message_id(alt)

        if not conv and message_id:
            conv = get_by_message_id(message_id)

        event = {
            "text": body_plain,
            "customer": {"name": sender, "email": sender},
            "metadata": {"in_reply_to": in_reply_to, "message_id": message_id, "subject": subject},
            "send_rfq": False
        }

        # try to parse multipart attachments (if any) and add to event
        event = try_parse_attachments(request, event)

        # Debug: show what will be passed to router
        print("EVENT:", json.dumps(event, default=str)[:4000])  # truncate to avoid flooding logs

        conv_id = None
        if conv:
            conv_id = conv.get("conversation_id")
            event["metadata"]["conversation_id"] = conv_id
            try:
                history = json.loads(conv.get("history") or "[]")
                event["metadata"]["history"] = history
            except Exception:
                pass
            append_history(conv_id, "customer", body_plain)
        else:
            conv_id = str(uuid.uuid4())
            save_conv(conv_id, sender, sender, message_id, "inbound", quote_id=None, history=[{"role": "customer", "text": body_plain}])
            event["metadata"]["conversation_id"] = conv_id

        # Run the orchestrator
        try:
            result = router.run(event)
        except Exception as e:
            # show stack trace for debugging
            traceback.print_exc()
            return jsonify({"success": False, "error": f"router_error: {str(e)}"}), 500

        # If router sent an email, capture returned message-id and update conv
        mail_result = result.get("email_result") or {}
        new_message_id = None
        if isinstance(mail_result, dict) and mail_result.get("success"):
            new_message_id = mail_result.get("id") or mail_result.get("message_id") or mail_result.get("raw", {}).get("id")

        # Update DB with latest message id and stage
        save_conv(conv_id, sender, sender, new_message_id or message_id, result.get("stage", "in_progress"), quote_id=result.get("quote_id"))

        return jsonify({"success": True, "result": result})
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"success": False, "error": str(exc)}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    # flask default runs on 127.0.0.1; using 0.0.0.0 makes ngrok and external callbacks easier
    app.run(host="0.0.0.0", port=port)
