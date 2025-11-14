import os
from dotenv import load_dotenv
load_dotenv()

from procure_ai.tools.email.email_tool import EmailTool
from procure_ai.agents.lead_intake import LeadIntakeAgent
from procure_ai.agents.sourcing_agent import SourcingAgent
from procure_ai.agents.quote_builder import QuoteBuilderAgent
from procure_ai.agents.router import OrchestratorAgent

# ✅ add these imports
from procure_ai.utils.store import init_db, save_conv
import uuid

def main():
    # ✅ ensure database exists
    init_db()

    email_tool = EmailTool()
    intake = LeadIntakeAgent(api_key=os.getenv("GEMINI_API_KEY"))
    sourcing = SourcingAgent(email_tool=email_tool)
    quote_builder = QuoteBuilderAgent()
    router = OrchestratorAgent(intake, sourcing, quote_builder, email_tool)

    demo_event = {
        "text": "Need Dell Latitude 7455, 70 qty, Ryzen 7, 16GB RAM, 512GB SSD. New units.",
        "customer": {"name": "shalini", "email": "galingulashalini7@gmail.com"},
        "send_rfq": False
    }

    # run your orchestrator
    result = router.run(demo_event)
    print("ROUTER RESULT:", result)

    # ✅ extract message ID from Mailgun
    mail_result = result.get("email_result") or {}
    message_id = None
    if mail_result.get("success"):
        message_id = mail_result.get("id") or mail_result.get("raw", {}).get("id")

    # ✅ generate unique conversation_id
    conv_id = str(uuid.uuid4())

    # ✅ save the conversation
    save_conv(
        conv_id,
        demo_event["customer"]["email"],
        demo_event["customer"]["name"],
        message_id,
        result.get("stage", "quote_sent"),
        quote_id=result.get("quote_id")
    )
    print(f"✅ Conversation saved with ID: {conv_id}")

if __name__ == "__main__":
    main()
