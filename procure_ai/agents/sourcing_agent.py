from typing import Dict, Any
from .base import Agent

class SourcingAgent(Agent):
    """
    For NEW: prepares RFQ payloads for distributors (TD SYNNEX / Ingram) incl. deal reg data.
    For REFURB: (future) scrape vendor offers / BrokerBin.
    Returns a normalized list of vendor quotes or an RFQ-dispatched status.
    """
    def __init__(self, email_tool=None):
        self.email_tool = email_tool

    def run(self, event: Dict[str, Any]) -> Dict[str, Any]:
        intent = event.get("intent", "NEW")
        req = event.get("requirements", {})
        customer = event.get("customer", {"name": "ACME", "email": "buyer@example.com"})
        if intent == "NEW":
            # Build and (optionally) send RFQ via email tool
            rfq_subject = f"RFQ: {req.get('model')} x{req.get('qty')} for {customer.get('name')}"
            rfq_body = (
                f"Customer: {customer.get('name')}\n"
                f"Contact: {customer.get('email')}\n"
                f"Model: {req.get('model')}\n"
                f"Qty: {req.get('qty')}\n"
                f"CPU: {req.get('cpu')} | RAM: {req.get('ram')} | SSD: {req.get('ssd')}\n"
                "Please share best pricing, lead time, and deal-reg if applicable."
            )
            if self.email_tool and event.get("send_rfq"):
                self.email_tool.run({
                    "to": event.get("distros", ["quotes@dist.example.com"]),
                    "subject": rfq_subject,
                    "text": rfq_body
                })
            # Stubbed vendor quote normalization
            quotes = [
                {"vendor": "TD SYNNEX", "sku": "SKU123", "unit_price": 999.0, "lead_time_days": 5},
                {"vendor": "Ingram", "sku": "SKU456", "unit_price": 995.0, "lead_time_days": 7},
            ]
            return {"success": True, "quotes": quotes, "next": "quote_builder"}
        elif intent == "REFURB":
            # TODO: implement scraping / BrokerBin lookup
            quotes = [
                {"vendor": "RefurbCo", "grade": "A", "unit_price": 550.0, "warranty_months": 6},
            ]
            return {"success": True, "quotes": quotes, "next": "quote_builder"}
        else:
            return {"success": False, "message": f"Unsupported intent: {intent}"}
