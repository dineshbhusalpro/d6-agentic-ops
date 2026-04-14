"""
graph/state.py — LangGraph workflow state definition.
OnboardingState is the single source of truth shared across all nodes.
Status: SCAFFOLD — implemented in Step 14.
"""
from typing import TypedDict, Optional


class OnboardingState(TypedDict):
    """
    Shared state passed between LangGraph nodes.
    All fields are optional except client_name and run_id.
    """

    # Core identifiers
    client_name: str          # e.g., "Nike"
    run_id: str               # UUID string for this workflow run

    # Research node outputs
    research: Optional[dict]  # Claude's structured research output
    tool_calls: list[dict]    # [{tool, input, output, duration_ms, model_used}]

    # Approval node
    approved: Optional[bool]  # None until human decision received
    feedback: Optional[str]   # Human reviewer's feedback text

    # Memory
    memories_stored: list[dict]    # Embeddings stored during this run
    memories_retrieved: list[dict] # Memories retrieved for report context

    # Report node outputs
    report: Optional[dict]         # Structured onboarding report
    eval_scores: Optional[dict]    # {completeness, actionability, accuracy, clarity, overall}

    # Workflow metadata
    status: str               # Current status matching runs.status CHECK constraint
    events: list[dict]        # SSE events queue — nodes append, /stream drains
    cost_tracker: dict        # Token counts and cost per call, accumulated across nodes
