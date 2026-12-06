"""Canonical model defaults for the GeneralManager Responses evaluation path."""

DEFAULT_EVAL_PROFILE = "sol-terra"
EVAL_PROFILES = (DEFAULT_EVAL_PROFILE, "weak-only", "weak-fallback", "strong-only")
DEFAULT_PLANNER_MODEL = "gpt-6.2-sol"
DEFAULT_PLANNER_REASONING = "high"
DEFAULT_DOWNSTREAM_MODEL = "gpt-6.1-terra"
DEFAULT_DOWNSTREAM_REASONING = "medium"
