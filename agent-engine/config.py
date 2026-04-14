"""
config.py — Centralized configuration for the d6-agent-ops agent engine.
ALL tunables, thresholds, model names, and API keys live here.
Override any value via environment variables or a .env file.
NEVER import os.environ or hardcode values outside this file.
"""
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """All agent engine settings. Loaded from environment / .env file."""

    # ── API Keys ──────────────────────────────────────────────
    anthropic_api_key: str = Field(default="", description="Anthropic Claude API key")
    google_api_key: str = Field(default="", description="Google AI / Gemini API key")

    # ── AWS / Bedrock ─────────────────────────────────────────
    aws_access_key_id: str = Field(default="", description="AWS access key ID (Bedrock)")
    aws_secret_access_key: str = Field(default="", description="AWS secret access key (Bedrock)")
    aws_region: str = Field(default="us-east-1", description="AWS region for Bedrock calls")
    langfuse_public_key: str = Field(..., description="Langfuse public key for tracing")
    langfuse_secret_key: str = Field(..., description="Langfuse secret key for tracing")
    langfuse_host: str = Field(
        default="https://cloud.langfuse.com", description="Langfuse instance URL"
    )
    voyage_api_key: str = Field(default="", description="Voyage AI key for embeddings")
    supabase_url: str = Field(default="http://localhost:54321", description="Supabase URL")
    supabase_anon_key: str = Field(default="", description="Supabase anonymous key")
    supabase_service_role_key: str = Field(default="", description="Supabase service role key")
    database_url: str = Field(
        default="postgresql://postgres:postgres@localhost:54321/d6_agent_ops",
        description="Direct PostgreSQL connection URL",
    )

    # ── Server ────────────────────────────────────────────────
    agent_engine_port: int = Field(default=8000, description="FastAPI server port")
    web_port: int = Field(default=3001, description="Express server port")
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://localhost:3001"],
        description="Allowed CORS origins",
    )

    # ── LLM Provider ─────────────────────────────────────────
    llm_provider: str = Field(
        default="anthropic",
        description="LLM provider: 'anthropic', 'google', or 'bedrock'",
    )

    # ── Model Routing — Anthropic ─────────────────────────────
    model_tool_selection: str = Field(
        default="claude-haiku-4-5-20251001",
        description="Claude model for tool selection (cheap + fast)",
    )
    model_data_extraction: str = Field(
        default="claude-haiku-4-5-20251001",
        description="Claude model for structured data extraction",
    )
    model_report_generation: str = Field(
        default="claude-sonnet-4-20250514",
        description="Claude model for high-quality report generation",
    )
    model_eval_judge: str = Field(
        default="claude-haiku-4-5-20251001",
        description="Claude model for LLM-as-judge evaluation scoring",
    )
    model_default: str = Field(
        default="claude-sonnet-4-20250514",
        description="Claude fallback model when task type is unknown",
    )

    # ── Model Routing — Google Gemini ─────────────────────────
    model_tool_selection_gemini: str = Field(
        default="gemini-2.0-flash",
        description="Gemini model for tool selection (cheap + fast)",
    )
    model_data_extraction_gemini: str = Field(
        default="gemini-2.0-flash",
        description="Gemini model for structured data extraction",
    )
    model_report_generation_gemini: str = Field(
        default="gemini-1.5-pro",
        description="Gemini model for high-quality report generation",
    )
    model_eval_judge_gemini: str = Field(
        default="gemini-2.0-flash",
        description="Gemini model for LLM-as-judge evaluation scoring",
    )
    model_default_gemini: str = Field(
        default="gemini-1.5-pro",
        description="Gemini fallback model when task type is unknown",
    )

    # ── Model Routing — AWS Bedrock ───────────────────────────
    model_tool_selection_bedrock: str = Field(
        default="anthropic.claude-3-5-haiku-20241022-v1:0",
        description="Bedrock model for tool selection (cheap + fast)",
    )
    model_data_extraction_bedrock: str = Field(
        default="anthropic.claude-3-5-haiku-20241022-v1:0",
        description="Bedrock model for structured data extraction",
    )
    model_report_generation_bedrock: str = Field(
        default="anthropic.claude-3-5-sonnet-20241022-v2:0",
        description="Bedrock model for high-quality report generation",
    )
    model_eval_judge_bedrock: str = Field(
        default="anthropic.claude-3-5-haiku-20241022-v1:0",
        description="Bedrock model for LLM-as-judge evaluation scoring",
    )
    model_default_bedrock: str = Field(
        default="anthropic.claude-3-5-sonnet-20241022-v2:0",
        description="Bedrock fallback model when task type is unknown",
    )

    # ── Prompt Caching ────────────────────────────────────────
    enable_prompt_caching: bool = Field(
        default=True, description="Enable Anthropic prompt caching on system prefix"
    )

    # ── Memory ────────────────────────────────────────────────
    memory_time_decay_half_life_days: int = Field(
        default=30, description="Half-life for memory time decay (days)"
    )
    memory_retrieval_top_k: int = Field(
        default=5, description="Number of memories to return after time-decay re-ranking"
    )
    memory_retrieval_pre_filter_k: int = Field(
        default=20, description="Number of candidates to fetch before time-decay re-ranking"
    )
    memory_min_similarity_threshold: float = Field(
        default=0.3, description="Minimum cosine similarity to consider a memory relevant"
    )
    embedding_model: str = Field(default="voyage-3", description="Voyage AI embedding model")
    embedding_dimensions: int = Field(default=1024, description="Embedding vector dimensions")

    # ── Workflow ──────────────────────────────────────────────
    max_retries_per_tool: int = Field(default=3, description="Max retries for a failing tool call")
    tool_timeout_seconds: int = Field(default=30, description="Timeout for tool execution")
    approval_timeout_hours: int = Field(
        default=72, description="Hours before an awaiting_approval run is auto-expired"
    )
    max_tool_turns_per_research: int = Field(
        default=6, description="Max agentic tool-use loop iterations in the research node"
    )

    # ── LLM Token Limits ─────────────────────────────────────
    llm_default_max_tokens: int = Field(
        default=4096, description="Default max output tokens for LLM calls"
    )
    llm_report_max_tokens: int = Field(
        default=8096, description="Max output tokens for report generation (needs more room)"
    )
    llm_eval_max_tokens: int = Field(
        default=1024, description="Max output tokens for LLM-as-judge eval (short JSON response)"
    )

    # ── Database Pool ─────────────────────────────────────────
    db_pool_min_size: int = Field(default=2, description="Minimum asyncpg connection pool size")
    db_pool_max_size: int = Field(default=10, description="Maximum asyncpg connection pool size")
    db_command_timeout_seconds: int = Field(
        default=60, description="asyncpg command timeout in seconds"
    )

    # ── SSE Streaming ─────────────────────────────────────────
    sse_poll_timeout_seconds: float = Field(
        default=0.5, description="Timeout when draining the trailing SSE sentinel after a terminal event"
    )

    # ── Eval Judge ────────────────────────────────────────────
    eval_min_acceptable_score: float = Field(
        default=3.0, description="Minimum overall score to consider a report acceptable"
    )
    eval_flag_threshold: float = Field(
        default=2.5, description="Score below which a run is flagged for human review"
    )

    # ── Cost Tracking ─────────────────────────────────────────
    enable_model_routing: bool = Field(
        default=True, description="Use model routing (Haiku/Sonnet). False = Sonnet for all."
    )
    cost_alert_threshold_usd: float = Field(
        default=1.0, description="Log a warning if a single run exceeds this cost"
    )

    # ── Dead Letter Queue ─────────────────────────────────────
    dlq_max_retry_attempts: int = Field(
        default=3, description="Max retries before sending a run to the dead letter queue"
    )
    dlq_alert_enabled: bool = Field(
        default=True, description="Enable DLQ alerts (logs + DB insert)"
    )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


# Singleton — import this everywhere: from config import settings
settings = Settings()  # type: ignore[call-arg]
