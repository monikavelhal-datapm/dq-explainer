"""Rule-based data quality checks.

Every check takes a DataFrame of strings and returns a list of Issue objects.
Row numbers in examples match what you see in a spreadsheet (header = row 1).
"""
from __future__ import annotations

import difflib
import re
from dataclasses import asdict, dataclass, field

import pandas as pd

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")

NON_NEGATIVE_HINTS = ("salary", "amount", "age", "price", "quantity", "count", "total")
NO_FUTURE_HINTS = ("hire", "start", "birth", "created")
START_HINTS = ("hire", "start")
END_HINTS = ("term", "end", "leave")

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass
class Issue:
    check: str            # machine name, e.g. "missing_values"
    column: str           # column affected ("(all)" for whole-row checks)
    severity: str         # high | medium | low
    count: int            # number of affected rows
    pct: float            # share of all rows, 0-100
    detail: str           # specific finding, e.g. which variants were found
    example_rows: list = field(default_factory=list)  # spreadsheet row numbers

    def to_dict(self) -> dict:
        return asdict(self)


def load_csv(path_or_buffer) -> pd.DataFrame:
    """Read a CSV with every value as text, so nothing is silently converted."""
    return pd.read_csv(path_or_buffer, dtype=str)


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.reset_index(drop=True).astype("string")
    return df.replace(r"^\s*$", pd.NA, regex=True)


def _rows(mask: pd.Series, limit: int = 5) -> list[int]:
    return [int(i) + 2 for i in mask[mask].index[:limit]]


def _issue(check, column, severity, mask, total, detail) -> Issue | None:
    count = int(mask.sum())
    if count == 0:
        return None
    return Issue(check, column, severity, count, round(100 * count / total, 1), detail, _rows(mask))


def _has(name: str, hints) -> bool:
    return any(h in name.lower() for h in hints)


# --------------------------------------------------------------------------- checks

def _default_optional(df: pd.DataFrame) -> list[str]:
    """End dates are legitimately blank for people/records that are still active."""
    return [c for c in df.columns if "date" in c.lower() and _has(c, END_HINTS)]


def check_missing(df: pd.DataFrame, optional_columns: list[str] | None = None) -> list[Issue]:
    optional = _default_optional(df) if optional_columns is None else optional_columns
    out = []
    for col in df.columns:
        if col in optional:
            continue
        mask = df[col].isna()
        pct = 100 * mask.mean()
        sev = "high" if pct > 20 else "medium" if pct > 5 else "low"
        issue = _issue("missing_values", col, sev, mask, len(df), f"{int(mask.sum())} blank values")
        if issue:
            out.append(issue)
    return out


def check_duplicates(df: pd.DataFrame, key_columns: list[str] | None = None) -> list[Issue]:
    out = []
    issue = _issue("duplicate_rows", "(all)", "high", df.duplicated(keep="first"), len(df),
                   "Rows identical to an earlier row")
    if issue:
        out.append(issue)

    if key_columns is None:  # guess: columns named like an ID that are nearly unique
        key_columns = [
            c for c in df.columns
            if (c.lower() == "id" or c.lower().endswith("_id"))
            and df[c].notna().sum() > 0
            and df[c].nunique() / df[c].notna().sum() >= 0.9
        ][:1]
    for key in key_columns:
        mask = df[key].notna() & df.duplicated(subset=[key], keep="first")
        issue = _issue("duplicate_keys", key, "high", mask, len(df),
                       f"Repeated values in what looks like a unique identifier ({key})")
        if issue:
            out.append(issue)
    return out


def check_email(df: pd.DataFrame) -> list[Issue]:
    out = []
    for col in [c for c in df.columns if "email" in c.lower()]:
        s = df[col]
        mask = s.notna() & ~s.fillna("").str.match(EMAIL_RE)
        issue = _issue("invalid_email", col, "medium", mask, len(df), "Values that do not look like an email address")
        if issue:
            out.append(issue)
    return out


def _to_dates(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce", format="mixed")


def check_dates(df: pd.DataFrame) -> list[Issue]:
    out = []
    now = pd.Timestamp.today().normalize()
    for col in [c for c in df.columns if "date" in c.lower()]:
        s = df[col]
        parsed = _to_dates(s)

        bad = s.notna() & parsed.isna()
        issue = _issue("invalid_date", col, "high", bad, len(df), "Values that cannot be read as a date")
        if issue:
            out.append(issue)

        iso = s.fillna("").str.match(ISO_DATE_RE)
        non_iso = s.notna() & parsed.notna() & ~iso
        if iso.any() and non_iso.any():
            issue = _issue("mixed_date_format", col, "medium", non_iso, len(df),
                           "Dates written in a different format from the majority (YYYY-MM-DD)")
            if issue:
                out.append(issue)

        if _has(col, NO_FUTURE_HINTS):
            issue = _issue("future_date", col, "high", parsed > now, len(df),
                           "Dates later than today, where a past date is expected")
            if issue:
                out.append(issue)
    return out


def check_date_order(df: pd.DataFrame) -> list[Issue]:
    out = []
    date_cols = [c for c in df.columns if "date" in c.lower()]
    starts = [c for c in date_cols if _has(c, START_HINTS)]
    ends = [c for c in date_cols if _has(c, END_HINTS)]
    for a in starts[:1]:
        for b in ends[:1]:
            mask = _to_dates(df[b]) < _to_dates(df[a])
            issue = _issue("date_order", f"{b} < {a}", "high", mask, len(df),
                           f"{b} is earlier than {a}")
            if issue:
                out.append(issue)
    return out


def check_numeric(df: pd.DataFrame) -> list[Issue]:
    out = []
    for col in df.columns:
        s = df[col]
        nums = pd.to_numeric(s, errors="coerce")
        non_null = s.notna().sum()
        if non_null == 0 or nums.notna().sum() / non_null < 0.8:
            continue  # not a numeric column

        issue = _issue("non_numeric_value", col, "high", s.notna() & nums.isna(), len(df),
                       "Text found in a column that is otherwise numeric")
        if issue:
            out.append(issue)

        if _has(col, NON_NEGATIVE_HINTS):
            issue = _issue("negative_value", col, "high", nums < 0, len(df),
                           "Negative values where only zero or positive makes sense")
            if issue:
                out.append(issue)

        valid = nums.dropna()
        if len(valid) >= 20:
            q1, q3 = valid.quantile(0.25), valid.quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                lo, hi = q1 - 3 * iqr, q3 + 3 * iqr
                mask = (nums < lo) | (nums > hi)
                if _has(col, NON_NEGATIVE_HINTS):
                    mask = mask & (nums >= 0)  # negatives are reported above
                issue = _issue("outlier", col, "medium", mask, len(df),
                               f"Values far outside the normal range ({lo:,.0f} to {hi:,.0f})")
                if issue:
                    out.append(issue)
    return out


def check_categories(df: pd.DataFrame) -> list[Issue]:
    out = []
    for col in df.columns:
        s = df[col]
        non_null = s.notna().sum()
        if non_null == 0 or s.nunique() > 50 or s.nunique() / non_null > 0.5:
            continue  # not a category-like column
        if pd.to_numeric(s, errors="coerce").notna().mean() > 0.8:
            continue

        norm = s.str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
        mask = pd.Series(False, index=df.index)
        examples = []
        for _, group in s.groupby(norm):
            variants = group.value_counts()
            if len(variants) > 1:
                mask |= s.isin(variants.index[1:]) & (norm == norm[group.index[0]])
                examples.append(" / ".join(repr(v) for v in variants.index))
        issue = _issue("inconsistent_category", col, "medium", mask, len(df),
                       "Same value written differently: " + "; ".join(examples[:3]))
        if issue:
            out.append(issue)

        counts = s.value_counts()
        rare = [v for v, n in counts.items() if n <= 2]
        common = [v for v, n in counts.items() if n > 2]
        typos = {}
        for v in rare:
            match = difflib.get_close_matches(v, common, n=1, cutoff=0.85)
            if match and v.lower() != match[0].lower():
                typos[v] = match[0]
        if typos:
            mask = s.isin(list(typos))
            pairs = "; ".join(f"{k!r} may be {v!r}" for k, v in list(typos.items())[:3])
            issue = _issue("possible_typo", col, "low", mask, len(df), pairs)
            if issue:
                out.append(issue)
    return out


# --------------------------------------------------------------------------- runner

def run_all(df: pd.DataFrame, key_columns: list[str] | None = None,
            optional_columns: list[str] | None = None) -> list[Issue]:
    """Run every check and return issues sorted by severity, then size.

    key_columns: columns that must be unique (default: auto-detect an ID column).
    optional_columns: columns allowed to be blank (default: end-date columns).
    """
    df = _prepare(df)
    issues: list[Issue] = check_missing(df, optional_columns)
    for fn in (check_email, check_dates, check_date_order, check_numeric, check_categories):
        issues += fn(df)
    issues += check_duplicates(df, key_columns)
    return sorted(issues, key=lambda i: (SEVERITY_ORDER[i.severity], -i.count))
