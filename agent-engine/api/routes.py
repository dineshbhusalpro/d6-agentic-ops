"""
api/routes.py — FastAPI route handlers for the agent engine.
Thin handlers — all logic in graph/ and optimizations/.
"""
import asyncio
import json
import logging
import uuid
from pathlib import Path
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException
from sse_starlette.sse import EventSourceResponse

from api.schemas import (
    ApproveRequest,
    ApproveResponse,
    HealthResponse,
    OnboardRequest,
    OnboardResponse,
)
from config import settings
from db.client import get_pool
from graph.workflow import get_thread_config, graph
from optimizations.dead_letter import send_to_dlq

logger = logging.getLogger(__name__)
router = APIRouter()

# ── In-process state ──────────────────────────────────────────────────────────
# SSE queues: run_id → asyncio.Queue[dict | None]  (None = end-of-stream sentinel)
_sse_queues: dict[str, asyncio.Queue] = {}

# Background tasks: run_id → asyncio.Task
_workflow_tasks: dict[str, asyncio.Task] = {}

# Terminal SSE event types that signal the stream is finished
_TERMINAL_EVENTS = {"workflow_completed", "workflow_error", "workflow_rejected"}


# ── Internal helpers ──────────────────────────────────────────────────────────

async def _push_new_events(run_id: str, state_events: list[dict], seen: int) -> int:
    """
    Drain events from state.events that haven't been pushed yet.
    Returns the updated seen count.
    """
    queue = _sse_queues.get(run_id)
    if queue is None:
        return seen
    for event in state_events[seen:]:
        await queue.put(event)
    return len(state_events)


async def _run_initial_workflow(run_id: str, client_name: str) -> None:
    """
    Background task: run the LangGraph workflow from the start until the
    human-in-the-loop interrupt (before the approve node).
    """
    pool = await get_pool()
    queue = _sse_queues[run_id]
    thread_config = get_thread_config(run_id)

    initial_state = {
        "client_name": client_name,
        "run_id": run_id,
        "research": None,
        "tool_calls": [],
        "approved": None,
        "feedback": None,
        "memories_stored": [],
        "memories_retrieved": [],
        "report": None,
        "eval_scores": None,
        "status": "researching",
        "events": [],
        "cost_tracker": {"calls": []},
    }

    try:
        await pool.execute(
            "UPDATE runs SET status=$1 WHERE id=$2::uuid",
            "researching", run_id,
        )

        seen = 0
        async for state in graph.astream(initial_state, thread_config, stream_mode="values"):
            seen = await _push_new_events(run_id, state.get("events", []), seen)

        # Graph paused at interrupt_before["approve"] — research phase done
        current = graph.get_state(thread_config)
        research_result = current.values.get("research") or {}

        await pool.execute(
            "UPDATE runs SET status=$1, research_result=$2::jsonb WHERE id=$3::uuid",
            "awaiting_approval", json.dumps(research_result), run_id,
        )
        await queue.put({
            "type": "approval_required",
            "run_id": run_id,
            "research": research_result,  # full research data for the ApprovalGate
        })

    except Exception as exc:
        logger.exception("Initial workflow failed run_id=%s", run_id)
        try:
            await send_to_dlq(run_id=run_id, client_name=client_name, error=exc, context={"phase": "research"})
        except Exception:
            logger.exception("send_to_dlq failed for run_id=%s", run_id)
        try:
            await pool.execute(
                "UPDATE runs SET status=$1, error_message=$2 WHERE id=$3::uuid",
                "error", str(exc), run_id,
            )
        except Exception:
            pass
        await queue.put({"type": "workflow_error", "error": str(exc)})
        await queue.put(None)  # end sentinel


async def _run_report_workflow(run_id: str, client_name: str) -> None:
    """
    Background task: resume the LangGraph workflow after human approval.
    Runs the approve node + report node and finalises the DB record.
    """
    pool = await get_pool()
    queue = _sse_queues.get(run_id)
    if queue is None:
        queue = asyncio.Queue()
        _sse_queues[run_id] = queue

    thread_config = get_thread_config(run_id)

    try:
        await pool.execute(
            "UPDATE runs SET status=$1 WHERE id=$2::uuid",
            "generating_report", run_id,
        )

        # Capture current event count so we only forward new events
        current = graph.get_state(thread_config)
        seen = len(current.values.get("events", []))

        async for state in graph.astream(None, thread_config, stream_mode="values"):
            seen = await _push_new_events(run_id, state.get("events", []), seen)

        # Persist final results
        final = graph.get_state(thread_config).values
        await pool.execute(
            """UPDATE runs
               SET status=$1, report=$2::jsonb, eval_scores=$3::jsonb, cost_summary=$4::jsonb
               WHERE id=$5::uuid""",
            "complete",
            json.dumps(final.get("report")),
            json.dumps(final.get("eval_scores")),
            json.dumps(final.get("cost_tracker")),
            run_id,
        )
        await queue.put({
            "type": "workflow_completed",
            "run_id": run_id,
            "report": final.get("report"),
            "eval_scores": final.get("eval_scores"),
        })

    except Exception as exc:
        logger.exception("Report workflow failed run_id=%s", run_id)
        try:
            await send_to_dlq(run_id=run_id, client_name=client_name, error=exc, context={"phase": "report"})
        except Exception:
            logger.exception("send_to_dlq failed for run_id=%s", run_id)
        try:
            await pool.execute(
                "UPDATE runs SET status=$1, error_message=$2 WHERE id=$3::uuid",
                "error", str(exc), run_id,
            )
        except Exception:
            pass
        await queue.put({"type": "workflow_error", "error": str(exc)})

    finally:
        await queue.put(None)  # end sentinel


# ── Route handlers ────────────────────────────────────────────────────────────

@router.post("/run", response_model=OnboardResponse)
async def start_run(request: OnboardRequest) -> OnboardResponse:
    """
    Start a new client onboarding workflow run.
    Creates a DB record, starts the LangGraph workflow async, returns immediately.
    """
    run_id = str(uuid.uuid4())
    pool = await get_pool()

    await pool.execute(
        "INSERT INTO runs (id, client_name, status) VALUES ($1::uuid, $2, $3)",
        run_id, request.client_name, "started",
    )

    # Create the SSE queue before spawning the task so events are never lost
    _sse_queues[run_id] = asyncio.Queue()

    task = asyncio.create_task(
        _run_initial_workflow(run_id, request.client_name),
        name=f"workflow-{run_id}",
    )
    _workflow_tasks[run_id] = task

    return OnboardResponse(run_id=run_id, status="started")


@router.post("/approve/{run_id}", response_model=ApproveResponse)
async def approve_run(run_id: str, request: ApproveRequest) -> ApproveResponse:
    """
    Submit approval decision for a paused workflow run.
    Injects the decision into LangGraph state and resumes if approved.
    """
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT client_name, status FROM runs WHERE id=$1::uuid", run_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Run not found")
    if row["status"] != "awaiting_approval":
        raise HTTPException(
            status_code=400,
            detail=f"Run is not awaiting approval (current status: {row['status']})",
        )

    thread_config = get_thread_config(run_id)
    new_status = "approved" if request.approved else "rejected"

    # Inject the human decision into LangGraph state before approve_node runs
    graph.update_state(
        thread_config,
        {
            "approved": request.approved,
            "feedback": request.feedback or "",
            "status": new_status,
        },
    )

    await pool.execute(
        "UPDATE runs SET status=$1, feedback=$2 WHERE id=$3::uuid",
        new_status, request.feedback, run_id,
    )

    if request.approved:
        task = asyncio.create_task(
            _run_report_workflow(run_id, row["client_name"]),
            name=f"report-{run_id}",
        )
        _workflow_tasks[run_id] = task
    else:
        # Close the SSE stream on rejection
        queue = _sse_queues.get(run_id)
        if queue:
            await queue.put({"type": "workflow_rejected", "run_id": run_id})
            await queue.put(None)

    return ApproveResponse(run_id=run_id, status=new_status)


@router.get("/stream/{run_id}")
async def stream_run(run_id: str):
    """
    Stream SSE events for a workflow run.
    Returns text/event-stream with JSON events until a terminal event is emitted.

    On reconnect (e.g. React StrictMode double-mount or browser refresh), replays
    past events from LangGraph state so the client never misses approval_required.
    """
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT status FROM runs WHERE id=$1::uuid", run_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Run not found")

    # Create queue lazily — client may connect before POST /run finishes
    if run_id not in _sse_queues:
        _sse_queues[run_id] = asyncio.Queue()
    queue = _sse_queues[run_id]

    db_status = row["status"]

    async def event_generator() -> AsyncGenerator[dict, None]:
        # On reconnect (browser refresh / React StrictMode double-mount / network blip),
        # replay past events from LangGraph state so the client never misses events.
        #
        # Only replay for stable states — "awaiting_approval" and terminal states.
        # Mid-research reconnects fall through to the live queue so we don't duplicate
        # tool_called / tool_result events that may still be in flight.
        if db_status in ("awaiting_approval", "complete", "rejected", "error"):
            try:
                thread_config = get_thread_config(run_id)
                current = graph.get_state(thread_config)
                if current and current.values:
                    # Replay all past tool/research events
                    for event in current.values.get("events", []):
                        yield {"data": json.dumps(event)}

                    if db_status == "awaiting_approval":
                        # Re-emit the approval gate event from stored research state
                        research = current.values.get("research") or {}
                        yield {"data": json.dumps({
                            "type": "approval_required",
                            "run_id": run_id,
                            "research": research,
                        })}
                        # DO NOT return — stay open and wait on queue for post-approval
                        # events pushed by _run_report_workflow after user approves.

                    elif db_status == "complete":
                        yield {"data": json.dumps({
                            "type": "workflow_completed",
                            "run_id": run_id,
                            "report": current.values.get("report"),
                            "eval_scores": current.values.get("eval_scores"),
                        })}
                        return

                    elif db_status == "rejected":
                        yield {"data": json.dumps({"type": "workflow_rejected", "run_id": run_id})}
                        return

                    elif db_status == "error":
                        yield {"data": json.dumps({"type": "workflow_error", "error": "Run failed"})}
                        return
            except Exception:
                pass  # State not yet persisted — fall through to live queue

        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=10.0)
            except asyncio.TimeoutError:
                # Queue empty for 10 s — poll DB in case we missed a terminal event
                # (e.g. SSE reconnect after workflow_completed was already consumed)
                row = await pool.fetchrow(
                    "SELECT status FROM runs WHERE id=$1::uuid", run_id
                )
                if row and row["status"] == "complete":
                    try:
                        current = graph.get_state(get_thread_config(run_id))
                        yield {"data": json.dumps({
                            "type": "workflow_completed",
                            "run_id": run_id,
                            "report": current.values.get("report") if (current and current.values) else None,
                            "eval_scores": current.values.get("eval_scores") if (current and current.values) else None,
                        })}
                    except Exception:
                        yield {"data": json.dumps({"type": "workflow_completed", "run_id": run_id})}
                    return
                elif row and row["status"] == "rejected":
                    yield {"data": json.dumps({"type": "workflow_rejected", "run_id": run_id})}
                    return
                elif row and row["status"] == "error":
                    yield {"data": json.dumps({"type": "workflow_error", "error": "Run failed"})}
                    return
                # Still in progress — keep waiting
                continue

            if event is None:
                # End-of-stream sentinel — workflow task signalled completion
                break
            yield {"data": json.dumps(event)}
            if event.get("type") in _TERMINAL_EVENTS:
                # Consume the trailing sentinel without blocking
                try:
                    await asyncio.wait_for(queue.get(), timeout=settings.sse_poll_timeout_seconds)
                except (asyncio.TimeoutError, Exception):
                    pass
                break

    return EventSourceResponse(event_generator())


@router.get("/clients")
async def list_clients() -> dict:
    """Return the list of clients that have enriched mock data."""
    clients_dir = Path(__file__).parent.parent / "data" / "clients"
    names = sorted(p.stem.title() for p in clients_dir.glob("*.json"))
    return {"clients": names}


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Check agent engine and database health."""
    db_status = "ok"
    try:
        pool = await get_pool()
        await pool.fetchval("SELECT 1")
    except Exception as exc:
        logger.warning("DB health check failed: %s", exc)
        db_status = "error"

    return HealthResponse(status="ok", db=db_status, version="1.0.0")
