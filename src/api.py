from contextlib import asynccontextmanager
import os
from pathlib import Path
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.agent import OrderGuardAgent
from src.database import fetch_all_orders, fetch_audit_logs, init_db, reset_db, seed_orders

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# In-memory session store: maps session_id -> isolated OrderGuardAgent instance
sessions: dict[str, OrderGuardAgent] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize PostgreSQL tables and sample data when the server starts."""
    init_db()
    seed_orders()
    yield


app = FastAPI(
    title="OrderGuard AI API",
    description="Production-grade e-commerce customer support AI agent with PostgreSQL, Agentic RAG, and financial guardrails.",
    version="1.0.0",
    lifespan=lifespan,
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Customer message text.")
    session_id: str | None = Field(
        default=None,
        description="Existing session ID to continue a conversation. Leave empty to start a new one.",
    )


class ChatResponse(BaseModel):
    session_id: str
    reply: str


@app.get("/", include_in_schema=False)
def serve_ui() -> FileResponse:
    """Serve the live web chat and PostgreSQL monitoring dashboard."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health_check() -> dict:
    """Verify that the API server is running and show active LLM configuration."""
    return {
        "status": "ok",
        "provider": os.getenv("LLM_PROVIDER", "gemini"),
        "model": os.getenv("LLM_MODEL", "gemini-3.5-flash-lite"),
        "active_sessions": len(sessions),
    }


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Send a message to OrderGuard AI within a stateful customer session."""
    session_id = request.session_id or str(uuid.uuid4())

    if session_id not in sessions:
        sessions[session_id] = OrderGuardAgent()

    agent = sessions[session_id]
    try:
        reply = agent.send_message(request.message)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent failed to respond: {exc}") from exc

    return ChatResponse(session_id=session_id, reply=reply)


@app.delete("/sessions/{session_id}")
def clear_session(session_id: str) -> dict:
    """Clear conversation memory for a specific session."""
    removed = sessions.pop(session_id, None)
    return {"session_id": session_id, "cleared": removed is not None}


@app.get("/orders")
def list_orders() -> dict:
    """List current orders directly from PostgreSQL."""
    return {"orders": fetch_all_orders()}


@app.get("/audit-logs")
def list_audit_logs(limit: int = 20) -> dict:
    """List recent refund decisions recorded in PostgreSQL."""
    return {"audit_logs": fetch_audit_logs(limit=limit)}


@app.post("/reset-db")
def reset_demo_database() -> dict:
    """Reset PostgreSQL tables and active chat sessions for clean demo runs."""
    reset_db()
    sessions.clear()
    return {"status": "reset"}