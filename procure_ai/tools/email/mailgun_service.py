from typing import List, Optional, Union, Dict, Any, Tuple
from pathlib import Path
import requests

from .base import EmailService
from ...utils.config import get_mailgun_config

class MailgunEmailService(EmailService):
    def __init__(self, api_key: Optional[str] = None, domain: Optional[str] = None, from_email: Optional[str] = None):
        cfg = get_mailgun_config()
        self.api_key = api_key or cfg.api_key
        self.domain = domain or cfg.domain
        self.from_email = from_email or cfg.from_email
        self.endpoint = f"https://api.mailgun.net/v3/{self.domain}/messages"

    @staticmethod
    def _norm(value: Optional[Union[str, List[str]]]) -> Optional[List[str]]:
        if value is None:
            return None
        if isinstance(value, str):
            value = value.strip()
            return [v.strip() for v in value.split(',')] if ',' in value else [value]
        return value

    def _files_from_paths(self, attachments: Optional[List[Union[str, Path]]]) -> List[Tuple[str, tuple]]:
        files = []
        if not attachments:
            return files
        for p in attachments:
            path = Path(p)
            if not path.exists() or not path.is_file():
                continue
            files.append(("attachment", (path.name, path.open("rb"))))
        return files

    def send_email(
        self,
        to: Union[str, List[str]],
        subject: str,
        text: Optional[str] = None,
        html: Optional[str] = None,
        cc: Optional[Union[str, List[str]]] = None,
        bcc: Optional[Union[str, List[str]]] = None,
        attachments: Optional[List[Union[str, Path]]] = None,
        headers: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "from": self.from_email,
            "to": self._norm(to),
            "subject": subject,
        }
        if text:
            data["text"] = text
        if html:
            data["html"] = html
        if cc := self._norm(cc):
            data["cc"] = cc
        if bcc := self._norm(bcc):
            data["bcc"] = bcc
        if headers:
            for k, v in headers.items():
                data[f"h:{k}"] = v

        files = self._files_from_paths(attachments)

        try:
            resp = requests.post(
                self.endpoint,
                auth=("api", self.api_key),
                data=data,
                files=files if files else None,
                timeout=30,
            )
            ok = resp.ok
            payload = {}
            try:
                payload = resp.json()
            except Exception:
                payload = {"message": resp.text}
            return {
                "success": ok,
                "status_code": resp.status_code,
                "id": payload.get("id"),
                "message": payload.get("message", ""),
                "raw": payload,
            }
        finally:
            # Close any open file handles
            for _, file_tuple in files:
                file_tuple[1].close()
