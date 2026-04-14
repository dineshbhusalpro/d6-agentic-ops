"""
main.py — FastAPI entry point for the d6-agent-ops agent engine.
Port: 8000 (configured via AGENT_ENGINE_PORT env var).
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from config import settings
from db.client import close_pool

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan: startup and graceful DB pool shutdown."""
    yield
    await close_pool()


app = FastAPI(
    title="d6-agent-ops Agent Engine",
    description="LangGraph-powered AI onboarding agent for Digital Six",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.agent_engine_port,
        reload=True,
    )
