# SupportFlow AI

**An intelligent customer-support decision engine that decides which messages a machine may answer and which need a human, then drafts policy-grounded replies.**

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-336791)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B)
![Tests](https://img.shields.io/badge/tests-80%2B%20passing-brightgreen)

Built around a fictional online store called **ShopEase**.

---

## The problem

Support teams receive many repetitive messages: refunds, delivery questions, cancellations. Answering all of them by hand is slow. Answering all of them with AI is risky, because one wrong automatic reply, such as promising a refund the company has not approved, costs money and trust.

## The idea

The key question in this project is not *"what should we reply?"* but ***"should the machine reply at all?"***

SupportFlow AI automates the safe cases, sends risky cases to a human agent, grounds every reply in the company's own policy text, and records every decision.

---

## How it works

```
Customer message  (dashboard form or webhook)
        |
        v
  FastAPI backend
        |-- 1. Analysis ........ intent, sentiment, priority, confidence
        |-- 2. Decision engine . auto_resolve / human_review / escalate
        |-- 3. Semantic search . embeddings + PostgreSQL (pgvector)
        |-- 4. Reply draft ..... LLM using policy text (fallback: safe template)
        |-- 5. Save ............ ticket stored in PostgreSQL
        v
  Streamlit dashboard  -->  human agent approves, edits or rejects the draft
```

### Example

Message: *"I am very frustrated, my refund is still pending."*

| Step | Result |
|---|---|
| Analysis | intent: refund, sentiment: negative, priority: high |
| Decision | **human_review** (high priority, money request, upset customer) |
| Retrieval | closest sections from the refund policy |
| Draft | a careful reply that explains the policy and never promises a refund |
| Save | ticket stored as `pending_review` and shown in the Ticket Queue |

More examples (illustrative outcomes that follow the decision rules):

| Customer message | Detected | Decision |
|---|---|---|
| "Where is my order delivery?" | delivery, neutral, medium | auto_resolve |
| "I want a refund" | refund, neutral, medium | human_review (money) |
| "My order arrived late" | delivery, negative, medium | human_review (upset customer) |
| "Please cancel my order immediately" | cancellation, neutral, high | human_review (urgent) |
| "Hello, I have a question" | other, neutral, medium | escalate (unknown request) |

---

## Features

**Decision layer**
- Intent, sentiment and priority detection using whole-word pattern matching (a rule-based baseline)
- Confidence score from keyword evidence, used by the decision engine
- Explainable decision engine that returns an action and a plain-English reason

**Retrieval and replies**
- Semantic policy search with the pretrained `all-MiniLM-L6-v2` model (384-dimensional embeddings) and PostgreSQL **pgvector**
- Replies drafted by an LLM (Google Gemini) using only the retrieved policy text
- Prompt rules that forbid inventing facts or promising refunds, and that treat the customer message as data (a defence against prompt injection)
- Output checks that reject unsafe, empty or cut-off replies, with an automatic fall-back to safe templates

**Human in the loop**
- Review queue where an agent can approve, edit or reject drafts
- Business rules in the API: a ticket that needs no review, or was already reviewed, cannot be reviewed again

**Automation and API**
- Automatic intake through a webhook (`POST /webhook/inbound`) for email, chat or n8n tools
- Optional API-key login and a separate webhook secret (timing-safe comparison)
- Pagination, input validation and length limits

**Reliability**
- Each stage fails safely: if search fails, the ticket goes to a human; if the LLM fails or times out, a template reply is used; database errors roll back cleanly
- 80+ automated tests that run without a database or internet connection

**Dashboard**
- Overview with key numbers and charts (decisions, intents, sentiment, review status, priority)
- New Message page, Ticket Queue for human review, and Policy Search

---

## Decision rules

The first matching rule wins.

| Order | Condition | Decision |
|---|---|---|
| 1 | Unknown intent | `escalate` |
| 2 | High, urgent or critical priority | `human_review` |
| 3 | Money-related intent (refund, payment, billing) | `human_review` |
| 4 | Confidence below 0.60 | `human_review` |
| 5 | Negative sentiment | `human_review` |
| 6 | Anything else | `auto_resolve` |

Extra safety in the API: a ticket also goes to a human if no policy is found or if the reply cannot be generated.

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 |
| Backend | FastAPI, Uvicorn, Pydantic |
| Database | PostgreSQL 16 with pgvector (Docker), SQLAlchemy |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) |
| Reply drafting | Google Gemini API |
| Dashboard | Streamlit, pandas, Altair |
| Testing | pytest |

### Why these choices

- **pgvector inside PostgreSQL**: tickets and policy vectors live in one database, which is simpler to run than a separate vector database.
- **Rules for decisions**: in customer support, decisions must be predictable, explainable and easy to test. The AI is used for retrieval and wording, not for the final safety decision.
- **Templates as a fallback**: the system always has a safe reply, even when the LLM is unavailable.

---

## Project structure

```
supportflow-ai/
|-- main.py                  FastAPI app: endpoints and the ticket pipeline
|-- decision_engine.py       Rules that choose auto_resolve / human_review / escalate
|-- ticket_intelligence.py   Intent, sentiment, priority and confidence
|-- semantic_search.py       Embedding search over policies (pgvector)
|-- policy_embeddings.py     Builds and stores policy embeddings
|-- policy_loader.py         Loads policy text files from knowledge_base/
|-- response_generator.py    LLM reply drafting with safety checks and fallback
|-- models.py, base.py, database.py   SQLAlchemy models and database setup
|-- dashboard.py             Streamlit overview page
|-- pages/                   New Message, Ticket Queue, Policy Search pages
|-- ui_helpers.py, style.css Dashboard helpers and styling
|-- knowledge_base/          ShopEase policy documents (refund, return, shipping, ...)
|-- auto_intake_demo.py      Simulates customers sending messages to the webhook
|-- seed_demo.py             Adds sample tickets
|-- check_llm.py             Tests the Gemini connection
|-- tests/                   pytest test suite
|-- .env.example             Template for environment settings
```

---

## Setup

### 1. Install

```
git clone <your-repository-url>
cd supportflow-ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Start the database (PostgreSQL with pgvector)

```
docker run --name supportflow-db -e POSTGRES_PASSWORD=your_password -e POSTGRES_DB=supportflow -p 5432:5432 -d pgvector/pgvector:pg16
```

Next time, restart it with `docker start supportflow-db`.

### 3. Configure

Copy `.env.example` to `.env` and fill in your values.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `GEMINI_API_KEY` | Optional. Without it, template replies are used |
| `GEMINI_MODEL` | Optional model name override |
| `LLM_TIMEOUT_SECONDS` | Optional wait time for the LLM (default 40) |
| `SUPPORTFLOW_API_KEY` | Optional. Turns on API login |
| `WEBHOOK_SECRET` | Optional. Protects the webhook |

### 4. Create the policy embeddings

Run `python policy_embeddings.py` once. It converts the policy sections into vectors and stores them in PostgreSQL. (If the database reports that the `vector` type is missing, run `CREATE EXTENSION IF NOT EXISTS vector;` in the database first.)

### 5. Run

```
python -m uvicorn main:app --port 8001
```

In a second terminal:

```
python -m streamlit run dashboard.py
```

Interactive API documentation: http://127.0.0.1:8001/docs

---

## API reference

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/` | Health check | none |
| POST | `/tickets` | Create a ticket from the dashboard form | `X-API-Key` (if enabled) |
| POST | `/webhook/inbound` | Automatic intake from email, chat or n8n | `X-Webhook-Secret` (if enabled) |
| GET | `/tickets?skip=0&limit=100` | List tickets (newest first, paginated) | `X-API-Key` (if enabled) |
| GET | `/tickets/pending-review` | Tickets waiting for a human | `X-API-Key` (if enabled) |
| PATCH | `/tickets/{id}/review` | Approve or reject a draft | `X-API-Key` (if enabled) |

Example webhook body:

```json
{
  "customer_name": "Asha",
  "message": "I am very frustrated, my refund is still pending",
  "order_id": "ORD-1234"
}
```

Only `message` is required. A missing name becomes "Customer" and a missing order ID becomes "N/A".

---

## Automatic intake demo

With the API running, simulate customers writing in on their own:

```
python auto_intake_demo.py 5
```

A ticket is created every few seconds. Press **Refresh** on the dashboard to watch them arrive.

---

## Testing

```
pytest
```

The suite covers:
- Every decision rule and the confidence threshold
- Intent, sentiment and priority detection (including whole-word edge cases)
- API validation, pagination, login and webhook secrets
- Failure handling: analysis, policy search, reply generation and LLM timeouts
- LLM safety checks: unsafe promises, empty replies and cut-off replies

External services are replaced with fakes, so the tests run in seconds with no database or internet connection.

---

## Current limitations

- Intent, sentiment and priority use keyword rules as a baseline. Accuracy has not been measured yet, and sarcasm or other languages are not handled.
- The confidence score is keyword evidence, not a trained model's probability.
- Retrieval always returns the closest sections and has no similarity cutoff yet.
- Intake is simulated by a script and is not connected to real email or chat.
- Replies are drafted and stored but are not sent to customers, and no order or payment system is connected.
- Customer text is sent to an external LLM, so real deployments would need data masking and a privacy review.
- Requests are processed synchronously, so it is not yet built for high traffic.

## Roadmap

- [ ] Label real tickets, train an intent and sentiment classifier, and evaluate precision, recall and F1
- [ ] Build a retrieval evaluation set (recall@3) and add a similarity cutoff
- [ ] Connect real channels (email, chat, n8n) and order data
- [ ] Queue-based processing, caching and a vector index for scale
- [ ] User accounts and roles for agents and managers
- [ ] Learn from agent edits to improve replies

---

## Author

**Asmita Gawande**, B.Tech Computer Science (AI specialization)

Built as a final-year project. Feedback and suggestions are welcome.