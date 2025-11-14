import json
import uuid
from typing import Dict, Any, List
from .base import Agent

# DB helper (optional: if db_config missing, DB operations become no-ops)
try:
    from .db_config import get_db_connection
except Exception:
    get_db_connection = None

def _ensure_quotes_table(conn):
    """Create quotes table if it doesn't exist (idempotent)."""
    try:
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS quotes (
            quote_id VARCHAR(128) PRIMARY KEY,
            conversation_id VARCHAR(128),
            payload TEXT,
            sent BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        conn.commit()
    except Exception:
        pass
    finally:
        try:
            cur.close()
        except Exception:
            pass

def _save_quote_to_db(quote_id: str, conversation_id: str, payload: Dict[str, Any]):
    """Insert a quote record into DB. No-op if DB not configured."""
    if not get_db_connection:
        return

    try:
        conn = get_db_connection()
        _ensure_quotes_table(conn)
        cur = conn.cursor()
        payload_json = json.dumps(payload, ensure_ascii=False)
        cur.execute(
            """
            INSERT INTO quotes (quote_id, conversation_id, payload, sent)
            VALUES (%s, %s, %s, %s)
            """,
            (quote_id, conversation_id, payload_json, False)
        )
        conn.commit()
    except Exception as e:
        # Non-fatal: print for debugging
        print("quote_builder: DB write failed:", e)
    finally:
        try:
            cur.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass


class QuoteBuilderAgent(Agent):
    """
    Turns sourcing results into a customer-ready quote structure.
    Could write an XLSX/HTML/PDF; for now returns a dict payload for emailing.
    """

    def build_summary_lines(self, quotes: List[Dict[str, Any]]) -> str:
        lines = []
        for q in quotes:
            if "sku" in q:
                lines.append(f"- {q.get('vendor','')} | {q.get('sku','')} | ${q.get('unit_price','')} | {q.get('lead_time_days','-')} days")
            else:
                lines.append(f"- {q.get('vendor','')} | Grade {q.get('grade','')} | ${q.get('unit_price','')} | {q.get('warranty_months','-')} mo warranty")
        return "\n".join(lines)

    def run(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Expects event to include:
          - requirements: parsed requirements
          - quotes: list of supplier quote dicts
          - customer: dict with name and email
          - conversation_id: optional (string)
        Returns generated quote payload and persists it to DB (if configured).
        """
        req = event.get("requirements", {})
        quotes = event.get("quotes", [])
        customer = event.get("customer", {"name": "ACME", "email": "buyer@example.com"})
        conversation_id = event.get("conversation_id") or str(uuid.uuid4())
        quote_id = str(uuid.uuid4())

        summary = self.build_summary_lines(quotes)
        subject = f"Quote: {req.get('model','unknown')} x{req.get('qty', 1)}"
        text = (
            f"Hi {customer.get('name')},\n\n"
            f"Here are options for {req.get('model','unknown')} x{req.get('qty', 1)}:\n"
            f"{summary}\n\n"
            "Reply with your preferred option to proceed."
        )

        payload = {
            "quote_id": quote_id,
            "conversation_id": conversation_id,
            "to": [customer.get("email")],
            "subject": subject,
            "text": text,
            "requirements": req,
            "quotes": quotes,
            "next": "send_quote"
        }

        # attempt to persist to DB (non-fatal)
        try:
            _save_quote_to_db(quote_id, conversation_id, payload)
        except Exception:
            pass

        return {
            "success": True,
            "quote_id": quote_id,
            "conversation_id": conversation_id,
            "quote_email": {
                "to": payload["to"],
                "subject": subject,
                "text": text
            },
            "next": "send_quote"
        }
