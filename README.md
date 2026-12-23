# AI Calling Agent

An English-language appointment assistant built with FastAPI, Twilio Voice and ConversationRelay, LangGraph, OpenAI Responses and PostgreSQL. It takes inbound calls, can place host-approved outbound calls, answers business questions from configured facts, books appointments and transfers callers to staff.

[Integration prompt](docs/integrate.md) · [Deployment](docs/deploy.md) · [Cost estimates](docs/cost.md) · [Verification](docs/verification.md)

## Try a call without a phone

Use Docker Compose v2 and Python 3.12. Local mode uses a signed Twilio simulator and deterministic intent matching. It runs the real HTTP and WebSocket endpoints, graph and database. No provider keys are required.

```sh
git clone https://github.com/korrakiran/aicalling.git
cd aicalling
docker compose up --build -d --wait
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python demo.py
```

The demo asks for an appointment, selects option one, confirms, then requests staff. It checks the booking reference and the returned Dial instruction. Each run uses one of three slots seeded for tomorrow. The volume persists across `docker compose down`. To add fresh demo slots after those fill, insert future times as described in the deployment guide.

## Call workflow

[Full-size diagram](docs/workflow.svg) · [Mermaid source](docs/workflow.mmd) · [LangGraph implementation](calling/workflow.py)

![Inbound and outbound calls, routing, booking and handoff](docs/workflow.svg)

Twilio handles audio, speech recognition and playback. Each final transcript starts one graph turn. The model can select a route. Server code selects the appointment, controls the spoken wording and authorizes booking only after an explicit confirmation of a pending time. Facts are read from BUSINESS_INFO. The model receives the current utterance and those facts, with storage disabled in the Responses request. The app does not persist transcripts or audio.

PostgreSQL stores call state by CallSid. A new connection supersedes the previous session and clears any pending confirmation. An interrupt clears a pending time. A unique slot and one booking request key per call prevent double booking. A competing caller gets updated availability. When the commit outcome is uncertain the agent transfers the call for reconciliation. It speaks a booking reference only after commit.

## Code map

| Source | Responsibility |
|---|---|
| [app.py](calling/app.py) and [config.py](calling/config.py) | FastAPI, health checks and configuration |
| [webhooks.py](calling/webhooks.py) | Twilio request verification, Connect and Dial TwiML |
| [relay.py](calling/relay.py) | Signed WebSocket setup, prompts, interrupts and handoff |
| [planner.py](calling/planner.py) | Structured GPT-5.4 mini intent selection and offline fixture |
| [workflow.py](calling/workflow.py) | LangGraph decision, speech and scheduling nodes |
| [booking.py](calling/booking.py) | Available slots and atomic reservation |
| [db.py](calling/db.py) and [schema.sql](calling/schema.sql) | Sessions, request keys and database constraints |
| [outbound.py](calling/outbound.py) | Approved Twilio Calls API submissions |
| [Tests](tests/test_calls.py) | Signed calls, failure paths and concurrent bookings |

## Scope

Use one business, one Twilio number and one appointment calendar per deployment. The included catalog offers up to three future times. Callers can say “option one”, “two” or “third”, then “yes” to confirm. Use staff for special scheduling, cancellations and identity-sensitive tasks. There is no automatic retry of an uncertain dial. The host owns consent, business hours, customer identity and appointment follow-up.

Run tests with a disposable PostgreSQL database whose user can create schemas. Each test creates and drops its own schema.

```sh
TEST_DATABASE_URL=postgresql://localhost/calling_test python -m pytest -q
```
