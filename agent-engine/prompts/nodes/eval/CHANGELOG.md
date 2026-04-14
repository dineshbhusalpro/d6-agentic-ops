# Eval Prompt Changelog

## v1 — 2026-04-11
Initial version. LLM-as-judge scoring prompt for onboarding reports.
- Scores 4 dimensions: completeness, actionability, accuracy, clarity
- Uses $research_json and $report_json placeholders
- Provides detailed scoring guide in the prompt
- Returns issues[] and suggestions[] for actionable feedback
