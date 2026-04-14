"""
optimizations/model_router.py — Routes LLM calls to the cheapest sufficient model.
All model names read from config.py — never hardcoded in this file.
"""
from typing import Literal
from config import settings

TaskType = Literal["tool_selection", "data_extraction", "report_generation", "eval_judging", "default"]

_TASK_TO_SETTING = {
    "tool_selection": "model_tool_selection",
    "data_extraction": "model_data_extraction",
    "report_generation": "model_report_generation",
    "eval_judging": "model_eval_judge",
    "default": "model_default",
}

# Suffix appended to each setting name for the active provider
# 'anthropic' uses no suffix (the base setting names)
_PROVIDER_SUFFIX: dict[str, str] = {
    "google": "_gemini",
    "bedrock": "_bedrock",
}


class ModelRouter:
    """
    Routes each LLM task type to the appropriate model for the active provider.
    Reads all model names from settings — no magic strings in logic.

    Anthropic task → model mapping:
        tool_selection     → settings.model_tool_selection        (Haiku — fast)
        data_extraction    → settings.model_data_extraction       (Haiku — fast)
        report_generation  → settings.model_report_generation     (Sonnet — quality)
        eval_judging       → settings.model_eval_judge            (Haiku — mechanical)
        default            → settings.model_default               (Sonnet — safe fallback)

    Google task → model mapping (same logic, _gemini suffix settings):
        tool_selection     → settings.model_tool_selection_gemini (gemini-2.0-flash)
        data_extraction    → settings.model_data_extraction_gemini
        report_generation  → settings.model_report_generation_gemini (gemini-1.5-pro)
        eval_judging       → settings.model_eval_judge_gemini
        default            → settings.model_default_gemini

    Bedrock task → model mapping (same logic, _bedrock suffix settings):
        tool_selection     → settings.model_tool_selection_bedrock (claude-3-5-haiku)
        data_extraction    → settings.model_data_extraction_bedrock
        report_generation  → settings.model_report_generation_bedrock (claude-3-5-sonnet)
        eval_judging       → settings.model_eval_judge_bedrock
        default            → settings.model_default_bedrock

    When settings.enable_model_routing is False, all tasks use the provider default.
    """

    def get_model(self, task: TaskType) -> str:
        """
        Return the model ID for the given task type and active provider.

        Args:
            task: Task type identifier

        Returns:
            Model ID string for the active provider
        """
        suffix = _PROVIDER_SUFFIX.get(settings.llm_provider, "")
        default_setting = f"model_default{suffix}"

        if not settings.enable_model_routing:
            return getattr(settings, default_setting)

        setting_name = _TASK_TO_SETTING.get(task, "model_default")
        return getattr(settings, f"{setting_name}{suffix}")

    def get_baseline_model(self) -> str:
        """
        Return the baseline (most expensive) model for cost comparison.
        Used by CostTracker to calculate savings vs. naive approach.
        """
        suffix = _PROVIDER_SUFFIX.get(settings.llm_provider, "")
        return getattr(settings, f"model_default{suffix}")


# Module-level singleton
model_router = ModelRouter()
