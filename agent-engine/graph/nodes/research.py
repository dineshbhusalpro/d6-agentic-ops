"""
graph/nodes/research.py — Research node for the LangGraph workflow.
Calls Claude with mock tools to research the client.
Uses: PromptManager, ModelRouter, PromptCache, CostTracker, Langfuse, memory/store.
"""
import json
import logging
import time

from llm import call_llm as call_claude
from config import settings
from graph.state import OnboardingState
from memory.store import store_memory
from optimizations.cost_tracker import CostTracker
from prompts.manager import prompt_manager
from tools.registry import ALL_TOOLS, dispatch_tool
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


async def research_node(state: OnboardingState) -> dict:
    """
    Research node: calls Claude with tools to gather client intelligence.

    Flow:
    1. Load system prompt via PromptManager (cacheable prefix)
    2. Render research prompt with client_name
    3. Start Langfuse span
    4. Agentic tool-use loop: call Claude → dispatch tools → repeat until end_turn
    5. Parse final JSON research output
    6. Emit SSE events for each tool call and final result
    7. Store research results as pgvector embedding
    8. Log cost via CostTracker
    9. Return updated state fields
    """
    client_name = state["client_name"]
    run_id = state["run_id"]
    events = list(state.get("events", []))
    existing_cost_calls = list(state.get("cost_tracker", {}).get("calls", []))

    local_tracker = CostTracker()
    trace = tracer.start_trace(run_id=run_id, client_name=client_name)
    span = tracer.start_span(trace, "research-node", input_data={"client_name": client_name})

    tool_calls_log: list[dict] = []
    research_result: dict = {}

    try:
        system_prefix = prompt_manager.get_cacheable_prefix()
        research_prompt = prompt_manager.render_template(
            "client_brief", {"client_name": client_name}
        ) if False else prompt_manager.get_node_prompt("research")
        # Render $client_name in the research prompt
        import string
        research_prompt = string.Template(research_prompt).safe_substitute(
            client_name=client_name
        )

        messages: list[dict] = [{"role": "user", "content": research_prompt}]
        turns = 0

        while turns < settings.max_tool_turns_per_research:
            response = await call_claude(
                task="tool_selection",
                system_prefix=system_prefix,
                messages=messages,
                tools=ALL_TOOLS,
                cost_tracker=local_tracker,
            )

            # Record assistant turn
            assistant_content = [
                b.model_dump() if hasattr(b, "model_dump") else b
                for b in response.content
            ]
            messages.append({"role": "assistant", "content": assistant_content})

            tracer.log_generation(
                parent=span,
                name=f"{settings.llm_provider}-research-turn-{turns + 1}",
                model=response.model,
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                cache_hit=response.cache_hit,
                latency_ms=response.latency_ms,
            )

            if response.stop_reason == "end_turn":
                raw = response.first_text()
                try:
                    research_result = json.loads(raw)
                except json.JSONDecodeError:
                    # Some models (e.g. Amazon Nova) prepend <thinking>...</thinking> before
                    # the JSON output. Strip the thinking block and retry.
                    import re as _re
                    cleaned = _re.sub(r"<thinking>.*?</thinking>", "", raw, flags=_re.DOTALL).strip()
                    try:
                        research_result = json.loads(cleaned)
                    except json.JSONDecodeError:
                        # Last resort: find the first '{' and parse from there
                        brace_idx = cleaned.find("{")
                        if brace_idx != -1:
                            try:
                                research_result = json.loads(cleaned[brace_idx:])
                            except json.JSONDecodeError:
                                pass
                    if not research_result:
                        logger.warning("Research output was not valid JSON after stripping: %s", raw[:200])
                        research_result = {"client_name": client_name}
                break

            if response.stop_reason != "tool_use":
                logger.warning("Unexpected stop_reason: %s", response.stop_reason)
                break

            # Dispatch each tool Claude requested
            tool_results = []
            for tool_block in response.tool_use_blocks():
                t_start = time.monotonic()
                tool_name = tool_block.name
                tool_input = dict(tool_block.input)

                events.append({"type": "tool_called", "tool": tool_name, "input": tool_input})

                try:
                    tool_output = await dispatch_tool(tool_name, tool_input)
                except Exception as exc:
                    tool_output = {"error": str(exc)}

                duration_ms = int((time.monotonic() - t_start) * 1000)
                events.append(
                    {
                        "type": "tool_result",
                        "tool": tool_name,
                        "output": tool_output,
                        "duration_ms": duration_ms,
                    }
                )

                tool_calls_log.append(
                    {
                        "tool": tool_name,
                        "input": tool_input,
                        "output": tool_output,
                        "duration_ms": duration_ms,
                        "model_used": response.model,
                    }
                )

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_block.id,
                        "content": json.dumps(tool_output),
                    }
                )

                tool_span = tracer.start_span(
                    trace,
                    f"tool-{tool_name}",
                    input_data={"input": tool_input},
                )
                tracer.end_span(tool_span, output={"output": tool_output, "duration_ms": duration_ms})

            messages.append({"role": "user", "content": tool_results})
            turns += 1

        # Store research as pgvector memory
        memory_id = None
        if research_result:
            try:
                memory_id = await store_memory(
                    client_name=client_name,
                    content=json.dumps(research_result),
                    content_type="research",
                    metadata={"run_id": run_id},
                )
                events.append({
                    "type": "memory_stored",
                    "content_preview": research_result.get("summary", json.dumps(research_result)[:120]),
                    "embedding_dims": 1024,
                })
            except Exception as exc:
                logger.warning("store_memory failed: %s", exc)

        events.append(
            {
                "type": "research_complete",
                "client_name": client_name,
                "tools_used": research_result.get("tools_used", []),
                "summary": research_result.get("summary", ""),
            }
        )

        tracer.end_span(span, output={"research_keys": list(research_result.keys())})
        tracer.end_trace(trace)

    except Exception as exc:
        logger.exception("research_node failed: %s", exc)
        tracer.end_span(span, output={"error": str(exc)})
        tracer.end_trace(trace)
        return {
            "status": "error",
            "events": events,
            "research": {},
            "tool_calls": tool_calls_log,
            "cost_tracker": {"calls": existing_cost_calls},
        }

    new_cost_calls = existing_cost_calls + _serialize_tracker(local_tracker)
    memories_stored = list(state.get("memories_stored", []))
    if memory_id:
        memories_stored.append({"id": memory_id, "content_type": "research", "run_id": run_id})

    return {
        "status": "awaiting_approval",
        "research": research_result,
        "tool_calls": list(state.get("tool_calls", [])) + tool_calls_log,
        "memories_stored": memories_stored,
        "events": events,
        "cost_tracker": {"calls": new_cost_calls},
    }
