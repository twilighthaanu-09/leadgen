# run_cli.py
import os
from dotenv import load_dotenv
load_dotenv()

from procure_ai.tools.email.email_tool import EmailTool
from procure_ai.agents.lead_intake import LeadIntakeAgent
from procure_ai.agents.sourcing_agent import SourcingAgent
from procure_ai.agents.quote_builder import QuoteBuilderAgent
from procure_ai.agents.router import OrchestratorAgent

def make_router():
    email_tool = EmailTool()
    intake = LeadIntakeAgent(api_key=os.getenv("GEMINI_API_KEY"))
    sourcing = SourcingAgent(email_tool=email_tool)
    quote_builder = QuoteBuilderAgent()
    router = OrchestratorAgent(intake, sourcing, quote_builder, email_tool)
    return router

def interactive_loop():
    router = make_router()
    print("Procure-AI CLI — type 'quit' to exit.")
    while True:
        text = input("\nEnter customer request: ").strip()
        if not text:
            continue
        if text.lower() in ("quit", "exit"):
            break

        demo_event = {
            "text": text,
            "customer": {"name": "CLI User", "email": "galingulashalini7@gmail.com"},
            "send_rfq": False
        }
        print("Running pipeline...")
        result = router.run(demo_event)
        print("Result:\n", result)

if __name__ == "__main__":
    interactive_loop()
