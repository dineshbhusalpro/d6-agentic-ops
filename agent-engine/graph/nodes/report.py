"""
graph/nodes/report.py — Report generation node for the LangGraph workflow.
Retrieves time-decayed memories, generates a structured report via Sonnet,
runs LLM-as-judge eval, and logs cost.
"""
import json
import logging
import string

from llm import call_llm as call_claude
from config import settings
from graph.state import OnboardingState
from memory.retrieve import retrieve_memories
from memory.store import store_memory
from optimizations.cost_tracker import CostTracker
from optimizations.eval_judge import evaluate_report
from prompts.manager import prompt_manager
from tracing.langfuse_client import tracer

logger = logging.getLogger(__name__)


def _serialize_tracker(tracker: CostTracker) -> list[dict]:
    """Convert CostTracker call records to serializable dicts."""
    return [
        {
            "model": c.model,
            "task": c.task,
            "input_tokens": c.input_tokens,
            "output_tokens": c.output_tokens,
            "cache_read_tokens": c.cache_read_tokens,
            "cache_write_tokens": c.cache_write_tokens,
        }
        for c in tracker.calls
    ]


async def report_node(state: OnboardingState) -> dict:
    """
    Report node: generates the final structured onboarding report.

    Flow:
    1. Retrieve time-decayed memories from pgvector
    2. Emit memory_retrieved SSE event
    3. Render report prompt with research data and memory context
    4. Call Claude (Sonnet) to generate structured report JSON
    5. Run LLM-as-judge eval on the report
    6. Store report as pgvector embedding for future runs
    7. Log cost via CostTracker and Langfuse
    8. Return updated state fields
    """
    client_name = state["client_name"]
    run_id = state["run_id"]
    research = state.get("research") or {}
    events = list(state.get("events", []))
    existing_cost_calls = list(state.get("cost_tracker", {}).get("calls", []))
    memories_stored = list(state.get("memories_stored", []))

    local_tracker = CostTracker()
    trace = tracer.start_trace(run_id=run_id, client_name=client_name)
    span = tracer.start_span(trace, "report-node", input_data={"client_name": client_name})

    report_result: dict = {}
    eval_scores: dict = {}

    try:
        # 1. Retrieve time-decayed memories
        memories: list[dict] = []
        try:
            memories = await retrieve_memories(
                client_name=client_name,
                query=json.dumps(research),
            )
        except Exception as exc:
            logger.warning("retrieve_memories failed: %s", exc)

        events.append({"type": "memory_retrieved", "count": len(memories)})

        # 2. Build memory context string
        if memories:
            memories_text = "\n\n".join(
                f"[{m['content_type']} — {m['age_days']}d ago, score={m['final_score']}]\n{m['content']}"
                for m in memories
            )
            memory_context = prompt_manager.render_template(
                "memory_context",
                {"memories": memories_text, "memory_count": str(len(memories))},
            )
        else:
            memory_context = ""

        # 3. Render report prompt
        report_prompt_template = prompt_manager.get_node_prompt("report")
        report_prompt = string.Template(report_prompt_template).safe_substitute(
            client_name=client_name,
            research_json=json.dumps(research, indent=2),
            memory_context=memory_context,
        )

        system_prefix = prompt_manager.get_cacheable_prefix()
        messages = [{"role": "user", "content": report_prompt}]

        # 4. Call Claude (Sonnet) for report generation
        response = await call_claude(
            task="report_generation",
            system_prefix=system_prefix,
            messages=messages,
            cost_tracker=local_tracker,
            max_tokens=settings.llm_report_max_tokens,
        )

        tracer.log_generation(
            parent=span,
            name=f"{settings.llm_provider}-report",
            model=response.model,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cache_hit=response.cache_hit,
            latency_ms=response.latency_ms,
        )

        raw = response.first_text()
        try:
            report_result = json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Report output was not valid JSON: %s", raw[:200])
            report_result = {"raw_output": raw, "client_name": client_name}

        events.append({"type": "report_ready", "client_name": client_name})

        # 5. Run LLM-as-judge eval
        try:
            eval_scores = await evaluate_report(
                run_id=run_id,
                client_name=client_name,
                report=report_result,
                research=research,
            )
            events.append({"type": "eval_complete", "scores": eval_scores})
            # Log eval scores to Langfuse
            for dim in ("completeness", "actionability", "accuracy", "clarity", "overall"):
                if dim in eval_scores:
                    tracer.log_score(trace, dim, eval_scores[dim])
        except Exception as exc:
            logger.warning("evaluate_report failed: %s", exc)

        # 6. Store report as memory
        try:
            mem_id = await store_memory(
                client_name=client_name,
                content=json.dumps(report_result),
                content_type="report",
                metadata={"run_id": run_id},
            )
            memories_stored.append({"id": mem_id, "content_type": "report", "run_id": run_id})
        except Exception as exc:
            logger.warning("store_memory (report) failed: %s", exc)

        # 7. Emit cost summary event
        all_cost_calls = existing_cost_calls + _serialize_tracker(local_tracker)
        full_tracker = CostTracker()
        for call in all_cost_calls:
            full_tracker.log_call(**call)
        cost_summary = full_tracker.get_summary()

        tracer.log_event(trace, "cost-summary", cost_summary)
        events.append({"type": "run_complete", "cost_summary": cost_summary})
        tracer.end_span(span, output={"report_keys": list(report_result.keys())})
        tracer.end_trace(trace)

    except Exception as exc:
        logger.exception("report_node failed: %s", exc)
        tracer.end_span(span, output={"error": str(exc)})
        return {
            "status": "error",
            "events": events,
            "report": {},
            "eval_scores": {},
            "cost_tracker": {"calls": existing_cost_calls},
        }

    return {
        "status": "complete",
        "report": report_result,
        "eval_scores": eval_scores,
        "memories_stored": memories_stored,
        "memories_retrieved": memories,
        "events": events,
        "cost_tracker": {"calls": existing_cost_calls + _serialize_tracker(local_tracker)},
    }
