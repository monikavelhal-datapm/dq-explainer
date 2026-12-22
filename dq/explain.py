"""Turn raw issues into plain-English explanations and reports.

The explanations are rule-based, so they are fast, free and repeatable.
An optional AI summary (Anthropic API) can be layered on top. It only ever
receives aggregate findings, never your rows.
"""
from __future__ import annotations

import json
import os

from .checks import Issue

GUIDE = {
    "missing_values": (
        "Some records have nothing in this field.",
        "Reports and joins that rely on this field will be incomplete or silently drop rows.",
        "Make the field mandatory at source, or agree a default and document it.",
    ),
    "duplicate_rows": (
        "The same record appears more than once.",
        "Counts, headcount and totals will be overstated.",
        "De-duplicate on load and find out which upstream process creates the copies.",
    ),
    "duplicate_keys": (
        "An identifier that should be unique is repeated.",
        "Joins will multiply rows and the wrong record may be updated or reported.",
        "Enforce a uniqueness constraint at source and decide which record survives.",
    ),
    "invalid_email": (
        "These values do not have the shape of an email address.",
        "Notifications fail and identity matching across systems breaks.",
        "Validate format at entry and correct the existing values.",
    ),
    "invalid_date": (
        "These values cannot be read as dates.",
        "Date filters, ageing and tenure calculations will fail or skip these rows.",
        "Standardise to one date format at ingestion and reject values that do not parse.",
    ),
    "mixed_date_format": (
        "Dates are written in more than one format.",
        "Day/month can be swapped without warning, giving wrong dates that look valid.",
        "Agree one format (ISO YYYY-MM-DD is safest) and convert on load.",
    ),
    "future_date": (
        "A date is in the future where only past dates make sense.",
        "Tenure, ageing and effective-dated reporting will be wrong.",
        "Check for entry errors such as the wrong year, then add a validation rule.",
    ),
    "date_order": (
        "An end date comes before its start date.",
        "Durations come out negative and lifecycle reporting is unreliable.",
        "Review the source records. Dates are often swapped or one of them is wrong.",
    ),
    "non_numeric_value": (
        "Text was found in a column that is otherwise numbers.",
        "Totals and averages will fail or ignore these rows.",
        "Fix the values at source and restrict the field to numeric entry.",
    ),
    "negative_value": (
        "A negative number appears where only zero or positive makes sense.",
        "Sums and averages are distorted. This is often a sign or data-entry error.",
        "Check against the source system, correct or reject, and add a range rule.",
    ),
    "outlier": (
        "These values are far outside the normal range for the column.",
        "A few extreme values can skew averages and mislead analysis.",
        "Confirm whether they are genuine. Correct errors and document real exceptions.",
    ),
    "inconsistent_category": (
        "The same category is spelled or capitalised in different ways.",
        "Grouping and filtering split one category into several, so counts are understated.",
        "Standardise to a controlled list of allowed values.",
    ),
    "possible_typo": (
        "A rare value looks very close to a common one and may be a typo.",
        "Records may be grouped under a category that does not really exist.",
        "Confirm and correct, then use a lookup list to prevent new typos.",
    ),
}

DEFAULT = (
    "A data quality rule was triggered.",
    "This may reduce trust in reports that use this data.",
    "Investigate the example rows.",
)


def explain_issue(issue: Issue) -> dict:
    what, why, fix = GUIDE.get(issue.check, DEFAULT)
    return {**issue.to_dict(), "what": what, "why_it_matters": why, "suggested_fix": fix}


def build_report(issues: list[Issue], n_rows: int, source: str = "uploaded file") -> str:
    """Markdown report suitable for sharing or saving."""
    high = sum(i.severity == "high" for i in issues)
    lines = [
        "# Data quality report",
        f"**Source:** {source}  |  **Rows:** {n_rows:,}  |  **Issues:** {len(issues)} ({high} high severity)",
        "",
    ]
    if not issues:
        lines.append("No issues found by the current rules.")
    for i in issues:
        e = explain_issue(i)
        lines += [
            f"## [{i.severity.upper()}] {i.check.replace('_', ' ').title()}: {i.column}",
            f"- **Affected:** {i.count:,} row{'s' if i.count != 1 else ''} ({i.pct}%)",
            f"- **Finding:** {i.detail}",
            f"- **Why it matters:** {e['why_it_matters']}",
            f"- **Suggested fix:** {e['suggested_fix']}",
            f"- **Example rows:** {', '.join(map(str, i.example_rows))}",
            "",
        ]
    return "\n".join(lines)


def ai_summary(issues: list[Issue], n_rows: int, model: str | None = None) -> str | None:
    """Optional executive summary written by an LLM.

    Sends only check names, columns, counts and the short 'detail' text. Row
    values and example rows are never sent. Returns None if no API key is set.
    """
    if not os.getenv("ANTHROPIC_API_KEY") or not issues:
        return None
    import anthropic

    findings = [
        {k: v for k, v in i.to_dict().items() if k != "example_rows"} for i in issues[:25]
    ]
    prompt = (
        f"A dataset with {n_rows} rows was checked by automated data quality rules. "
        "Findings (JSON):\n" + json.dumps(findings, indent=2) + "\n\n"
        "Write a short summary for a business data owner: the three most important problems, "
        "why they matter, and what to fix first. Plain English, under 150 words. "
        "Use only the findings above and do not invent any numbers."
    )
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=model or os.getenv("DQ_MODEL", "claude-sonnet-5-6"),
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in msg.content if b.type == "text")
