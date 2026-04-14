"""
optimizations/eval_judge.py — LLM-as-judge automatic report scoring.
Uses Haiku to score reports on 4 dimensions (1-5 scale).
Stores results in the evals table. Flags low-scoring reports.
"""
import json
import logging
import string
from typing import Any

from llm import call_llm as call_claude
from config import settings
from db.client import get_pool
from optimizations.cost_tracker import CostTracker
from prompts.manager import prompt_manager

logger = logging.getLogger(__name__)


async def evaluate_report(
    run_id: str,
    client_name: str,
    report: dict[str, Any],
    research: dict[str, Any],
) -> dict[str, Any]:
    """
    Score a generated report using LLM-as-judge (Haiku model).

    Dimensions scored 1-5:
        completeness  — Did the report cover all key areas?
        actionability — Are recommendations specific and actionable?
        accuracy      — Is data consistent with the research inputs?
        clarity       — Is the writing clear and well-structured?
        overall       — Weighted average of the above

    If overall < settings.eval_flag_threshold, the run is flagged for review.
    Results are stored in the evals table.

    Args:
        run_id: UUID of the workflow run
        client_name: Client name (for context)
        report: Generated report dict to evaluate
        research: Source research data (for accuracy checking)

    Returns:
        Eval scores dict: {completeness, actionability, accuracy, clarity,
                           overall, issues, suggestions, model_used}
    """
    local_tracker = CostTracker()

    eval_prompt_template = prompt_manager.get_node_prompt("eval")
    eval_prompt = string.Template(eval_prompt_template).safe_substitute(
        research_json=json.dumps(research, indent=2),
        report_json=json.dumps(report, indent=2),
    )

    system_prefix = prompt_manager.get_cacheable_prefix()
    response = await call_claude(
        task="eval_judging",
        system_prefix=system_prefix,
        messages=[{"role": "user", "content": eval_prompt}],
        cost_tracker=local_tracker,
        max_tokens=settings.llm_eval_max_tokens,
    )

    raw = response.first_text().strip()
    # Strip markdown code fences if the LLM wrapped the JSON despite instructions
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]  # drop opening fence line
        raw = raw.rsplit("```", 1)[0].strip()
    try:
        scores = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Eval output was not valid JSON: %s", raw[:200])
        scores = {
            "completeness": 3.0,
            "actionability": 3.0,
            "accuracy": 3.0,
            "clarity": 3.0,
            "overall": 3.0,
            "issues": ["Eval output parse failed"],
            "suggestions": [],
        }

    scores["model_used"] = response.model

    if scores.get("overall", 5.0) < settings.eval_flag_threshold:
        logger.warning(
            "Run %s flagged: eval overall=%.1f < threshold=%.1f",
            run_id,
            scores["overall"],
            settings.eval_flag_threshold,
        )

    # Store in evals table
    try:
        pool = await get_pool()
        await pool.execute(
            """
            INSERT INTO evals
                (run_id, completeness, actionability, accuracy, clarity, overall,
                 issues, suggestions, model_used)
            VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9)
            """,
            run_id,
            float(scores.get("completeness", 3.0)),
            float(scores.get("actionability", 3.0)),
            float(scores.get("accuracy", 3.0)),
            float(scores.get("clarity", 3.0)),
            float(scores.get("overall", 3.0)),
            json.dumps(scores.get("issues", [])),
            json.dumps(scores.get("suggestions", [])),
            response.model,
        )
    except Exception as exc:
        logger.warning("Failed to store eval scores: %s", exc)

    return scores
