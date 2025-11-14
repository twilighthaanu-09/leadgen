from typing import List, Optional, Union, Dict, Any
from abc import ABC, abstractmethod
from pathlib import Path

class EmailService(ABC):
    @abstractmethod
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
        """Send an email and return a dict result with at least keys: success: bool, id: str|None, message: str."""
        raise NotImplementedError
