from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()

@dataclass
class MailgunConfig:
    api_key: str
    domain: str
    from_email: str

def get_mailgun_config() -> MailgunConfig:
    api_key = os.getenv("MAILGUN_API_KEY", "").strip()
    domain = os.getenv("MAILGUN_DOMAIN", "").strip()
    from_email = os.getenv("FROM_EMAIL", "").strip()
    if not api_key or not domain or not from_email:
        raise ValueError("Missing Mailgun config. Please set MAILGUN_API_KEY, MAILGUN_DOMAIN, FROM_EMAIL.")
    return MailgunConfig(api_key=api_key, domain=domain, from_email=from_email)
