"""
graph/nodes/approve.py — Human-in-the-loop approval node.
The workflow PAUSES before this node via interrupt_before=["approve"] in workflow.py.
When POST /approve/{run_id} is called, the state is updated with approved + feedback
and the workflow resumes. This node records the final decision and emits the event.
"""
from graph.state import OnboardingState
from tracing.langfuse_client import tracer


async def approve_node(state: OnboardingState) -> dict:
    """
    Approval node: records the human decision already present in state.

    By the time this node runs, state.approved and state.feedback have been
    set by the /approve route handler via graph.update_state(). This node
    just emits the human_decision SSE event and updates workflow status.
    """
    approved = state.get("approved", False)
    feedback = state.get("feedback", "")
    run_id = state["run_id"]

    events = list(state.get("events", []))
    events.append(
        {
            "type": "human_decision",
            "approved": approved,
            "feedback": feedback,
        }
    )

    # Log the human decision to Langfuse
    trace = tracer.start_trace(run_id=run_id, client_name=state["client_name"])
    tracer.log_event(
        trace,
        "human-decision",
        {"approved": approved, "feedback": feedback},
    )

    status = "approved" if approved else "rejected"
    return {"status": status, "events": events}
