"""dq-explainer: rule-based data quality checks with plain-English explanations."""
from .checks import Issue, run_all, load_csv
from .explain import explain_issue, build_report, ai_summary

__all__ = ["Issue", "run_all", "load_csv", "explain_issue", "build_report", "ai_summary"]
