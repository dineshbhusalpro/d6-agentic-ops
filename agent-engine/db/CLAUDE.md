# agent-engine/db/ — Database Layer Tracker

## Purpose
Supabase PostgreSQL (with pgvector) database layer. Manages connection, migrations,
and provides typed query functions to the rest of the engine.

## File Status

| File | Purpose | Status | Notes |
|------|---------|--------|-------|
| client.py | Async connection pool — pool sizes from config | ✅ | Step 3 |
| migrations/001_init.sql | All tables + indexes + triggers | ✅ | Step 3 |

## Full Schema

### Table: runs
```sql
CREATE TABLE runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    client_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'started'
        CHECK (status IN ('started','researching','awaiting_approval',
                          'approved','rejected','generating_report',
                          'complete','error')),
    research_result JSONB,
    report JSONB,
    eval_scores JSONB,
    cost_summary JSONB,
    feedback TEXT,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Table: tool_calls
```sql
CREATE TABLE tool_calls (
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
```

### Table: memories
```sql
CREATE TABLE memories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    client_name TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type TEXT NOT NULL  -- 'research'|'report'|'feedback'|'call_note'
    embedding VECTOR(1024),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Index: ivfflat for approximate nearest neighbor search
```

### Table: failed_runs (Dead Letter Queue)
```sql
CREATE TABLE failed_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    run_id UUID REFERENCES runs(id) ON DELETE SET NULL,
    client_name TEXT NOT NULL,
    error_message TEXT NOT NULL,
    error_type TEXT NOT NULL  -- 'auth_expired'|'rate_limited'|'llm_error'|'timeout'|'unknown'
    context JSONB,
    retry_count INTEGER DEFAULT 0,
    resolved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Table: evals
```sql
CREATE TABLE evals (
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
```

## Connection Pattern
- Uses asyncpg for async PostgreSQL connections
- Supabase URL and keys from config.py
- Single connection pool shared across the app (lazy init on first use)
- In Docker: DATABASE_URL overrides SUPABASE_URL for direct pg connection

## Config Keys Used
| Key | Default |
|-----|---------|
| `DB_POOL_MIN_SIZE` | 2 |
| `DB_POOL_MAX_SIZE` | 10 |
| `DB_COMMAND_TIMEOUT_SECONDS` | 60 |
| `DATABASE_URL` | postgresql://postgres:postgres@localhost:54321/d6_agent_ops |

## Maintainability Rules
- All SQL in migrations/*.sql files — no raw SQL in Python
- Parameterized queries only (no string interpolation for user data)
- client.py provides typed async functions — no raw SQL in business logic
- Migrations are numbered sequentially (001, 002, etc.) and append-only
- Pool settings from config.py — never hardcoded in client.py

## Dependencies
- Depends on: config.py (for connection strings)
- Consumed by: memory/store.py, memory/retrieve.py, optimizations/dead_letter.py,
              optimizations/eval_judge.py, api/routes.py
