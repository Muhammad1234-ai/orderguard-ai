# OrderGuard AI

Production-grade e-commerce customer support AI agent built with **FastAPI**, **PostgreSQL**, **Agentic RAG**, **LLM-as-a-Judge Evals**, and a **Model-Agnostic Provider Layer**.

Instead of relying solely on LLM prompts for financial rules, OrderGuard AI enforces strict deterministic Python guardrails and atomic PostgreSQL transactions so prompt injections and edge cases cannot trigger unauthorized refunds.

---

## Architecture

```mermaid
flowchart LR
    UI["Web Chat UI & Live DB Monitor"] -->|HTTP / JSON| API["FastAPI Server (src/api.py)"]
    API --> Agent["OrderGuardAgent (src/agent.py)"]
    Agent --> Provider["Model-Agnostic Layer (src/providers.py)"]
    Provider -->|Gemini / OpenAI / Ollama| LLM["LLM API + Smart Retry"]
    Provider -->|Tool Calling| Tools["Deterministic Guardrails (src/tools.py)"]
    Tools -->|Atomic SQL Transactions| DB[("PostgreSQL: orders & refund_audit_logs")]
    Tools -->|Cosine Similarity Search| RAG["Agentic RAG (src/rag.py + company_policy.md)"]
```

---

## Core Engineering Highlights

* **Deterministic Financial Guardrails (`src/tools.py`):**
  * **Zero-Trust Policy Enforcement:** Every refund re-validates order status and return windows (`> 3 days` delayed or `<= 14 days` delivered) in strict Python code — immune to prompt injection.
  * **Idempotency:** Already-refunded orders are blocked at the database layer to prevent double payouts.
  * **Human-in-the-Loop Escalation:** Refunds exceeding `$100` are automatically routed to `pending_human_approval` instead of auto-executing.
* **Transactional Persistence & Auditability (`src/database.py`):** Parameterized `psycopg` queries (SQL injection safe) execute order status updates and `refund_audit_logs` inserts inside a single atomic transaction.
* **From-Scratch Agentic RAG (`src/rag.py`):** Splits `data/company_policy.md` into section chunks, generates embeddings via `gemini-embedding-001` with lazy initialization, and retrieves top-K sections via NumPy cosine similarity only when policy questions arise.
* **Model-Agnostic Provider Pattern (`src/providers.py`):** Switch between native `google-genai` and any OpenAI-compatible backend (OpenAI, DeepSeek, Groq, local Ollama) via `.env` without touching agent or business logic. Includes an explicit tool-calling loop with a `max_tool_steps` safeguard.
* **Rate-Limit-Aware Resilience (`src/retry.py`):** Handles transient HTTP `429` and `5xx` errors across both SDKs using adaptive backoff.
* **Automated Evaluation Suite (`evals/run_evals.py`):** Combines clean PostgreSQL state resets (`reset_db`), deterministic DB state assertions, and Structured Output **LLM-as-a-Judge** checks — scoring **7/7 (100.0%)**.

---

## Project Structure

```text
orderguard_ai/
├── data/
│   └── company_policy.md      # Knowledge base for Agentic RAG
├── evals/
│   └── run_evals.py           # Automated DB + LLM-as-a-Judge evaluation suite
├── src/
│   ├── agent.py               # Stateful model-agnostic agent wrapper
│   ├── api.py                 # FastAPI backend + session management
│   ├── database.py            # PostgreSQL schema, seeding, atomic transactions
│   ├── parser.py              # Structured output extraction demo
│   ├── providers.py           # Gemini & OpenAI-compatible provider implementations
│   ├── rag.py                 # Gemini Embeddings + NumPy cosine similarity retriever
│   ├── retry.py               # Adaptive HTTP 429/5xx retry handler
│   ├── schemas.py             # Pydantic data models
│   └── tools.py               # Tool functions + financial guardrails
├── static/
│   └── index.html             # Live Web Chat UI + PostgreSQL monitoring panel
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── requirements.txt
```

---

## Quick Start (Docker Compose — Recommended)

1. Clone the repository and configure environment variables:
   ```bash
   git clone https://github.com/Muhammad1234-ai/orderguard-ai.git
   cd orderguard-ai
   cp .env.example .env
   ```
   Set your `GEMINI_API_KEY` inside `.env`.

2. Start PostgreSQL and the FastAPI server with one command:
   ```bash
   docker compose up --build
   ```

3. Open the live dashboard in your browser:
   * **Web Chat & Live DB Monitor:** `[http://127.0.0.1:8000](http://127.0.0.1:8000)`
   * **Interactive Swagger API Docs:** `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)`

---

## Local Development & Running Evals

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

# Run the FastAPI server locally (requires local PostgreSQL configured in .env)
uvicorn src.api:app --reload

# Run the automated evaluation suite (7/7 test scenarios)
python -m evals.run_evals
```

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Live Web Chat UI + PostgreSQL Monitor |
| `GET` | `/health` | Service status, active LLM provider/model, session count |
| `POST` | `/chat` | Send a message within an isolated stateful `session_id` |
| `DELETE` | `/sessions/{session_id}` | Clear conversation history for a session |
| `GET` | `/orders` | Fetch live order records from PostgreSQL |
| `GET` | `/audit-logs` | Fetch recent refund audit decisions |
| `POST` | `/reset-db` | Reset PostgreSQL tables and sessions for demo runs |