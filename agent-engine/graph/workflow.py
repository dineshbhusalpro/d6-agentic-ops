"""
graph/workflow.py — LangGraph StateGraph definition and compilation.
Defines the 3-node workflow: research → approve (interrupt) → report.
workflow.py only defines graph structure — no business logic here.
"""
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from graph.state import OnboardingState
from graph.nodes.research import research_node
from graph.nodes.approve import approve_node
from graph.nodes.report import report_node


def _route_after_approve(state: OnboardingState) -> str:
    """Route to report if approved, otherwise end the workflow."""
    return "report" if state.get("approved") else END


def build_graph():
    """Build and compile the onboarding StateGraph."""
    builder = StateGraph(OnboardingState)

    builder.add_node("research", research_node)
    builder.add_node("approve", approve_node)
    builder.add_node("report", report_node)

    builder.set_entry_point("research")
    builder.add_edge("research", "approve")
    builder.add_conditional_edges("approve", _route_after_approve)
    builder.add_edge("report", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer, interrupt_before=["approve"])


# Module-level compiled graph — import this everywhere
graph = build_graph()


def get_thread_config(run_id: str) -> dict:
    """Return the LangGraph thread config for a given run_id."""
    return {"configurable": {"thread_id": run_id}}
