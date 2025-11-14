# tests/send_quote_local.py
import uuid
from procure_ai.tools.email.email_tool import EmailTool
from procure_ai.tools.email.mailgun_service import MailgunEmailService
from procure_ai.agents.lead_intake import LeadIntakeAgent
from procure_ai.agents.quote_builder import QuoteBuilderAgent
from procure_ai.agents.router import OrchestratorAgent

# Dummy sourcing that produces quotes
class DummySourcing:
    def run(self, event):
        return {"success": True, "quotes": [
            {"vendor": "VendorA", "sku": "SKU-123", "unit_price": 450, "lead_time_days": 7},
            {"vendor": "VendorB", "grade": "B", "unit_price": 400, "warranty_months": 12}
        ]}

def main():
    # Use real Mailgun service (reads from .env)
    email_tool = EmailTool()  # uses default MailgunEmailService via injection
    intake = LeadIntakeAgent(api_key=None)  # fallback parser
    sourcing = DummySourcing()
    quote_builder = QuoteBuilderAgent()
    orch = OrchestratorAgent(intake, sourcing, quote_builder, email_tool)

    event = {
        "text": "Need 3 new ThinkPad Latitude laptops, qty 3",
        "customer": {"name": "shalini", "email": "galingulashalini7@gmail.com"}
    }

    res = orch.run(event)
    print("Orchestrator result:", res)
    # Print last quote row provider id
    from procure_ai.agents.db_config import get_db_connection
    c = get_db_connection(); cur = c.cursor()
    cur.execute("SELECT quote_id, provider_message_id, conversation_id FROM quotes ORDER BY created_at DESC LIMIT 1")
    print("Latest quote row:", cur.fetchone())
    cur.close(); c.close()

if __name__ == "__main__":
    main()
