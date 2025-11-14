# procure_ai/router.py
import uuid
import json
from typing import Dict, Any
from .base import Agent

# DB helper (optional: if db_config missing, DB operations become no-ops)
try:
    from .db_config import get_db_connection
except Exception:
    get_db_connection = None

class OrchestratorAgent(Agent):
    """
    Simple state router that chains LeadIntake -> Sourcing -> QuoteBuilder -> Send Email.
    """

    def __init__(self, intake, sourcing, quote_builder, email_tool):
        self.intake = intake
        self.sourcing = sourcing
        self.quote_builder = quote_builder
        self.email_tool = email_tool

    def _mark_quote_sent_in_db(self, quote_id: str, provider_message_id: str | None):
        """Mark quote as sent and store provider message id (no-op if DB missing)."""
        if not get_db_connection or not quote_id:
            return
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            # add provider_message_id column if missing; we assume migrations are handled separately.
            try:
                cur.execute(
                    "UPDATE quotes SET sent = TRUE, provider_message_id = %s WHERE quote_id = %s",
                    (provider_message_id, quote_id)
                )
                conn.commit()
            except Exception as e:
                # print for debugging, don't raise
                print("router: failed to update quotes table:", e)
            finally:
                try: cur.close()
                except: pass
                try: conn.close()
                except: pass
        except Exception as e:
            print("router: DB connection failed in _mark_quote_sent_in_db:", e)

    def run(self, event: Dict[str, Any]) -> Dict[str, Any]:
        # Ensure canonical conversation_id exists
        conversation_id = event.get("conversation_id") or str(uuid.uuid4())
        event["conversation_id"] = conversation_id

        # 1) Intake
        r1 = self.intake.run(event)
        if not r1.get("success"):
            return r1

        # ensure conversation_id flows through
        r1["conversation_id"] = conversation_id
        event.update(r1)  # add intent/requirements

        # 2) Sourcing
        r2 = self.sourcing.run(event)
        if not r2.get("success"):
            return r2

        r2["conversation_id"] = conversation_id
        event.update(r2)  # add quotes

        # 3) Quote build
        r3 = self.quote_builder.run(event)
        if not r3.get("success"):
            return r3

        # Ensure conversation & quote ids present on result
        quote_id = r3.get("quote_id")
        # If quote_builder did not attach conversation_id, ensure it is present
        r3["conversation_id"] = r3.get("conversation_id") or conversation_id

        # 4) Send email via tool
        quote_payload = r3.get("quote_email")
        if quote_payload:
            # Make sure the payload includes conversation/quote ids so downstream can relate
            if "conversation_id" not in quote_payload:
                quote_payload["conversation_id"] = r3.get("conversation_id")
            if "quote_id" not in quote_payload and quote_id:
                quote_payload["quote_id"] = quote_id

            send_res = self.email_tool.run(quote_payload)

            # Try to extract provider message id
            provider_message_id = None
            if isinstance(send_res, dict):
                # from EmailTool we return provider_message_id (if available) or provider_response dict
                provider_message_id = send_res.get("provider_message_id")
                if not provider_message_id:
                    prov = send_res.get("provider_response")
                    if isinstance(prov, dict):
                        provider_message_id = prov.get("id") or prov.get("message_id") or prov.get("Message-Id") or prov.get("message")

            # persist sent flag and provider id if we have quote_id
            if quote_id:
                try:
                    self._mark_quote_sent_in_db(quote_id, provider_message_id)
                except Exception as e:
                    print("router: error while marking quote sent:", e)

            # Return a structured response including upstream metadata
            return {
                "success": bool(send_res.get("success", False)),
                "email_result": send_res,
                "quote_id": quote_id,
                "conversation_id": conversation_id,
                "stage": "quote_sent"
            }

        return {"success": False, "message": "No quote email payload to send.", "stage": "quote_failed"}
