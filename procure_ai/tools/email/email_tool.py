# procure_ai/tools/email/email_tool.py
from typing import Dict, Any, List, Optional, Union
from .mailgun_service import MailgunEmailService

class EmailTool:
    """Reusable email tool; create an instance and call .run(payload) from any agent."""
    def __init__(self, service: Optional[MailgunEmailService] = None):
        self.service = service or MailgunEmailService()

    def run(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        to: Union[str, List[str]] = payload.get("to")
        subject: str = payload.get("subject", "")
        text: Optional[str] = payload.get("text")
        html: Optional[str] = payload.get("html")
        cc = payload.get("cc")
        bcc = payload.get("bcc")
        attachments = payload.get("attachments")
        headers = payload.get("headers")

        if not to or not subject or (not text and not html):
            return {"success": False, "message": "to, subject and (text|html) are required"}

        # delegate to provider service (Mailgun)
        try:
            resp = self.service.send_email(
                to=to,
                subject=subject,
                text=text,
                html=html,
                cc=cc,
                bcc=bcc,
                attachments=attachments,
                headers=headers,
            )
        except Exception as e:
            # provider call failed
            return {"success": False, "message": "email provider call failed", "error": str(e)}

        # resp is expected to be a dict-like object from Mailgun service.
        # Common mailgun responses include 'id' or 'message' or similar; pass-through for caller
        result = {"success": True, "provider_response": resp}

        # try to normalise common provider message id locations
        provider_msg_id = None
        if isinstance(resp, dict):
            provider_msg_id = resp.get("id") or resp.get("message_id") or resp.get("message") or resp.get("Message-Id")

        if provider_msg_id:
            result["provider_message_id"] = provider_msg_id

        return result
