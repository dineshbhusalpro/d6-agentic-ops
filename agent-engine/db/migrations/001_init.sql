-- 001_init.sql — Initial database schema for d6-agent-ops
-- Creates all tables, indexes, and triggers.
-- Run via: python scripts/setup_db.py

-- ── Extensions ───────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ── Table: runs ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    client_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'started'
        CHECK (status IN (
            'started', 'researching', 'awaiting_approval',
            'approved', 'rejected', 'generating_report', 'complete', 'error'
        )),
    research_result JSONB,
    report JSONB,
    eval_scores JSONB,
    cost_summary JSONB,
    feedback TEXT,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ── Table: tool_calls ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS tool_calls (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    run_id UUID REFERENCES runs(id) ON DELETE CASCADE,
    tool_name TEXT NOT NULL,
    input JSONB NOT NULL,
    output JSONB NOT NULL,
    model_used TEXT NOT NULL,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cache_hit BOOLEAN DEFAULT FALSE,
    duration_ms INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tool_calls_run_id ON tool_calls(run_id);

-- ── Table: memories ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS memories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    client_name TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type TEXT NOT NULL
        CHECK (content_type IN ('research', 'report', 'feedback', 'call_note')),
    embedding VECTOR(1024),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- IVFFlat index for approximate nearest-neighbor vector search
-- lists=100 is appropriate for up to ~1M rows; tune for production
CREATE INDEX IF NOT EXISTS idx_memories_embedding
    ON memories USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE INDEX IF NOT EXISTS idx_memories_client ON memories(client_name);

-- ── Table: failed_runs (Dead Letter Queue) ────────────────────
CREATE TABLE IF NOT EXISTS failed_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    run_id UUID REFERENCES runs(id) ON DELETE SET NULL,
    client_name TEXT NOT NULL,
    error_message TEXT NOT NULL,
    error_type TEXT NOT NULL
        CHECK (error_type IN ('auth_expired', 'rate_limited', 'llm_error', 'timeout', 'unknown')),
    context JSONB,
    retry_count INTEGER DEFAULT 0,
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_failed_runs_resolved ON failed_runs(resolved);

-- ── Table: evals ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS evals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    run_id UUID REFERENCES runs(id) ON DELETE CASCADE,
    completeness REAL NOT NULL,
    actionability REAL NOT NULL,
    accuracy REAL NOT NULL,
    clarity REAL NOT NULL,
    overall REAL NOT NULL,
    issues JSONB DEFAULT '[]',
    suggestions JSONB DEFAULT '[]',
    model_used TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_evals_run_id ON evals(run_id);

-- ── Trigger: auto-update updated_at on runs ───────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS runs_updated_at ON runs;
CREATE TRIGGER runs_updated_at
    BEFORE UPDATE ON runs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
