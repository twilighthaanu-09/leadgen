import os
import json
import re
import uuid
from typing import Dict, Any
from .base import Agent

# Gemini SDK (install: pip install google-generativeai==0.7.2)
try:
    import google.generativeai as genai
except Exception:
    genai = None

# DB helper
try:
    from .db_config import get_db_connection
except Exception:
    # If db_config isn't present, we'll still run but skip DB writes.
    get_db_connection = None

JSON_SCHEMA = {
    "intent": "NEW|REFURB|BUYBACK",
    "model": "string",
    "qty": "integer",
    "cpu": "string",
    "ram": "string",
    "ssd": "string"
}

PROMPT_TEMPLATE = """
You are a procurement intake parser. Extract structured requirements from the user's text.

User text:
---
{user_text}
---

Return ONLY a valid JSON object with these fields:
{schema}

Rules:
- intent must be one of: NEW, REFURB, BUYBACK
- qty must be an integer
- If a field is missing, infer sensibly or set an empty string; never omit keys.
- Output only JSON, no explanation, no markdown.
"""

def _strip_code_fences(s: str) -> str:
    s = s.strip()
    s = re.sub(r"^```[a-zA-Z0-9]*\n", "", s)
    s = re.sub(r"\n```$", "", s)
    return s.strip()

def _ensure_conversations_table(conn):
    """Create conversations table if it doesn't exist (idempotent)."""
    try:
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            conversation_id VARCHAR(128) PRIMARY KEY,
            stage VARCHAR(128),
            history JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        conn.commit()
    except Exception:
        # ignore errors here, caller will handle/log if needed
        pass
    finally:
        try:
            cur.close()
        except Exception:
            pass

def _save_conversation_to_db(conversation_id: str, stage: str, history: Dict[str, Any]):
    """Insert or update a conversation row into DB. No-op if DB not configured."""
    if not get_db_connection:
        return

    try:
        conn = get_db_connection()
        _ensure_conversations_table(conn)
        cur = conn.cursor()
        history_json = json.dumps(history, ensure_ascii=False)
        # Upsert
        cur.execute(
            """
            INSERT INTO conversations (conversation_id, stage, history)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE stage = VALUES(stage), history = VALUES(history)
            """,
            (conversation_id, stage, history_json)
        )
        conn.commit()
    except Exception as e:
        # swallow DB errors but print to stderr for debugging (or integrate with your logger)
        print("lead_intake: DB write failed:", e)
    finally:
        try:
            cur.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass

class LeadIntakeAgent(Agent):
    """
    LLM-powered intake using Gemini 1.5 Pro.
    If GEMINI_API_KEY is missing or the API fails, falls back to a simple rule-based parser.
    """

    def __init__(self, api_key: str | None = None, model_name: str = "gemini-1.5-pro"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name
        self._model = None
        if self.api_key and genai:
            try:
                genai.configure(api_key=self.api_key)
                self._model = genai.GenerativeModel(model_name=self.model_name)
            except Exception:
                self._model = None  # use fallback

    def _fallback_parse(self, text: str) -> Dict[str, Any]:
        """Very light heuristic extraction when LLM isn't available."""
        lower = text.lower()
        intent = "NEW" if "new" in lower else ("REFURB" if "refurb" in lower else "NEW")
        qty = 1
        m = re.search(r"(?:qty|quantity|quantity:|x)\s*(\d+)", lower)
        if m:
            try:
                qty = int(m.group(1))
            except Exception:
                qty = 1
        # crude model guess: keep full text if it mentions known families
        model = ""
        for token in ["latitude", "thinkpad", "precision", "elitebook", "probook", "macbook", "dell"]:
            if token in lower:
                model = text
                break
        return {
            "success": True,
            "intent": intent,
            "requirements": {
                "model": model or "",
                "qty": qty,
                "cpu": "",
                "ram": "",
                "ssd": ""
            },
            "next": "sourcing"
        }

    def run(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Expects event to be a dict that may include:
         - text: the user message
         - conversation_id: optional id for current conversation
        Returns parsed requirements and saves to DB (if available).
        """
        user_text = event.get("text", "") or ""
        conversation_id = event.get("conversation_id") or str(uuid.uuid4())

        # If model not configured or unavailable, use fallback and persist
        if not self._model:
            parsed = self._fallback_parse(user_text)
            # persist to DB
            try:
                _save_conversation_to_db(conversation_id, "lead_intake", {
                    "source": "fallback",
                    "text": user_text,
                    "parsed": parsed
                })
            except Exception:
                pass
            # attach conversation_id so callers can reference it
            parsed["conversation_id"] = conversation_id
            return parsed

        # Use LLM
        prompt = PROMPT_TEMPLATE.format(
            user_text=user_text,
            schema=json.dumps(JSON_SCHEMA, indent=2)
        )
        try:
            resp = self._model.generate_content(prompt)
            raw = getattr(resp, "text", "") or ""
            raw = _strip_code_fences(raw)

            # Attempt to parse JSON from model output
            data = json.loads(raw)

            intent = str(data.get("intent", "NEW")).upper()
            if intent not in {"NEW", "REFURB", "BUYBACK"}:
                intent = "NEW"

            req = {
                "model": str(data.get("model", "") or ""),
                "qty": int(data.get("qty", 1) or 1),
                "cpu": str(data.get("cpu", "") or ""),
                "ram": str(data.get("ram", "") or ""),
                "ssd": str(data.get("ssd", "") or ""),
            }

            parsed = {"success": True, "intent": intent, "requirements": req, "next": "sourcing"}

            # save to DB: include raw model output for traceability
            try:
                _save_conversation_to_db(conversation_id, "lead_intake", {
                    "source": "gemini",
                    "text": user_text,
                    "model_raw": raw,
                    "parsed": parsed
                })
            except Exception:
                pass

            parsed["conversation_id"] = conversation_id
            return parsed

        except Exception:
            # Any error → fallback and persist
            parsed = self._fallback_parse(user_text)
            try:
                _save_conversation_to_db(conversation_id, "lead_intake", {
                    "source": "fallback_on_error",
                    "text": user_text,
                    "parsed": parsed
                })
            except Exception:
                pass
            parsed["conversation_id"] = conversation_id
            return parsed
