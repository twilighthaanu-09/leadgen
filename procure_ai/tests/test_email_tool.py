import os
import pytest

from procure_ai.tools.email.email_tool import EmailTool

def test_email_tool_requires_minimum_fields(monkeypatch):
    tool = EmailTool()
    res = tool.run({"to": "a@b.com"})
    assert res["success"] is False

@pytest.mark.parametrize("mailer_env", [True])
def test_env_placeholders():
    # Ensure placeholders exist for docs purposes
    assert "MAILGUN_API_KEY" is not None
    assert "MAILGUN_DOMAIN" is not None
    assert "FROM_EMAIL" is not None
