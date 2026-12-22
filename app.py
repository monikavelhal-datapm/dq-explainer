"""Streamlit app:  streamlit run app.py"""
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from dq import ai_summary, build_report, explain_issue, load_csv, run_all

SAMPLE = Path(__file__).parent / "data" / "sample_hr_employees.csv"
ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}

st.set_page_config(page_title="Data Quality Explainer", page_icon="🔍", layout="wide")
st.title("🔍 Data Quality Explainer")
st.caption("Upload a CSV. Get flagged issues, plain-English explanations and suggested fixes. "
           "Checks run locally and your rows are never sent anywhere.")

source = st.sidebar.radio("Data source", ["Sample HR data", "Upload a CSV"])
if source == "Upload a CSV":
    up = st.sidebar.file_uploader("CSV file", type="csv")
    if up is None:
        st.info("Upload a CSV in the sidebar, or switch to the sample data.")
        st.stop()
    df, name = load_csv(up), up.name
else:
    df, name = load_csv(SAMPLE), SAMPLE.name

key = st.sidebar.multiselect("Column(s) that should be unique (optional)", list(df.columns))
optional = st.sidebar.multiselect(
    "Columns allowed to be blank (optional)", list(df.columns),
    help="Leave empty to use the default: end-date columns are treated as optional.")
use_ai = st.sidebar.checkbox(
    "Add AI summary", value=False, disabled=not os.getenv("ANTHROPIC_API_KEY"),
    help="Needs ANTHROPIC_API_KEY. Only aggregate findings are sent, never your rows.")

issues = run_all(df, key or None, optional or None)
high = sum(i.severity == "high" for i in issues)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Rows", f"{len(df):,}")
c2.metric("Columns", len(df.columns))
c3.metric("Issues found", len(issues))
c4.metric("High severity", high)

if use_ai:
    with st.spinner("Writing summary..."):
        summary = ai_summary(issues, len(df))
    if summary:
        st.subheader("AI summary")
        st.write(summary)

st.subheader("Issues")
if not issues:
    st.success("No issues found by the current rules.")
for i in issues:
    e = explain_issue(i)
    title = f"{ICON[i.severity]} {i.check.replace('_', ' ').title()} · {i.column} · {i.count} row{'s' if i.count != 1 else ''} ({i.pct}%)"
    with st.expander(title):
        st.markdown(f"**Finding:** {i.detail}")
        st.markdown(f"**Why it matters:** {e['why_it_matters']}")
        st.markdown(f"**Suggested fix:** {e['suggested_fix']}")
        if i.example_rows:
            st.markdown(f"**Example rows (spreadsheet row numbers):** {', '.join(map(str, i.example_rows))}")
            idx = [r - 2 for r in i.example_rows if 0 <= r - 2 < len(df)]
            st.dataframe(df.iloc[idx], width="stretch")

st.download_button("Download report (Markdown)", build_report(issues, len(df), name),
                   file_name="data_quality_report.md", mime="text/markdown")
