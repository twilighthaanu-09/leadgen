# Procure AI – Modular Mailgun Email Tool

A minimal, modular design that adds a reusable **Email Tool** to your **Procure** agent using **Mailgun**.

## Structure
```
procure_ai/
  app.py
  agents/
    __init__.py
    procure_agent.py
  tools/
    __init__.py
    email/
      __init__.py
      base.py
      mailgun_service.py
      email_tool.py
  utils/
    __init__.py
    config.py
  tests/
    test_email_tool.py
requirements.txt
.env.example
```

## Quickstart
1. Create `.env` from `.env.example` and fill values.
2. Install deps:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the demo:
   ```bash
   python procure_ai/app.py
   ```

## Environment
- `MAILGUN_API_KEY` — Mailgun private API key (starts with `key-...`)
- `MAILGUN_DOMAIN` — Your Mailgun domain (e.g., `mg.example.com`)
- `FROM_EMAIL` — From address (e.g., `Procure Bot <no-reply@mg.example.com>`)

## Notes
- The **email tool** is modular and reusable across other agents. Import and wire it exactly the same way.
- Attachments are supported (pass local file paths).

## Agents (modular)
- **OrchestratorAgent** — chains the flow (Intake → Sourcing → QuoteBuilder → Email).
- **LeadIntakeAgent** — parses specs & intent (NEW/REFURB/BUYBACK).
- **SourcingAgent** — builds RFQs for NEW (TD SYNNEX/Ingram) or stubs REFURB.
- **QuoteBuilderAgent** — turns quotes into a customer-ready email payload.

All agents are independent classes implementing a simple `run(event)` contract and can be reused across other projects. The Email capability remains a **tool** (`EmailTool`) injected where needed.
