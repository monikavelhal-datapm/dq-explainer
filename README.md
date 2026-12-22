# 🔍 Data Quality Explainer

A small prototype that reads a CSV, **flags data quality issues and explains them in plain English**, so a business data owner knows what is wrong, why it matters and what to fix first.

> Built as a product prototype to test one idea: *can data consumers understand and act on data quality problems without needing an engineer to interpret them?*

All data in this repo is **synthetic**. No real employer or personal data is used.

![App screenshot](docs/screenshot.png)

## The problem

Data quality tools usually produce technical output (rule names, row counts, error codes). Business users still ask: *"So can I trust this report, and what do I need to fix?"* This prototype answers that question directly.

| | |
|---|---|
| **User** | HR/Finance data owner or analyst who receives a file and needs to judge if it is fit for use |
| **Job to be done** | "Tell me what is wrong with this data, how bad it is and what to do about it" |
| **Success measures** | Time to understand a file's issues, % of flagged issues that are real (precision), % of known issues found (recall), whether users act on the suggested fixes |

## Quick start

```bash
git clone https://github.com/monikavelhal-datapm/dq-explainer.git
cd dq-explainer
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python data/generate_sample.py        # create the synthetic HR sample (already included)
streamlit run app.py                  # web app
python -m dq.cli data/sample_hr_employees.csv      # or use the command line
pytest                                # run the tests
```

## What it checks

| Check | Example finding |
|---|---|
| Missing values | 18 employees have no email |
| Duplicate rows / duplicate keys | `employee_id` E0001 appears twice |
| Invalid email | `not-an-email` |
| Invalid, future and mixed-format dates | `31-31-2020`, hire date in 2031, `15/03/2019` next to `2019-03-15` |
| Date order | termination date before hire date |
| Numeric problems | negative salary, `TBC` in a number column, extreme outliers |
| Inconsistent categories and typos | `Payroll` / `payroll ` / `FINANCE`, `Fiannce` |

Each issue comes with severity, affected rows (spreadsheet row numbers), *why it matters* and a *suggested fix*.

## Where GenAI is used (and where it is not)

This is a deliberate design choice:

- **Detection is rule-based.** It is deterministic, free, fast and repeatable, which is what you want from a data quality gate.
- **GenAI is used for the optional executive summary** (`--ai` flag or sidebar checkbox). It turns the findings into a short prioritised summary for a business reader.
- **Privacy:** only aggregate findings (check name, column, counts, short description) are sent to the model. **Row values and example rows are never sent.** The `detail` text can include category labels (e.g. department spellings), so do not enable AI on data where even those are sensitive.
- **Why not let the model detect issues?** LLMs can miss problems or invent them, and give different answers each run. Using them for explanation, not detection, keeps results trustworthy.

To enable the AI summary:

```bash
export ANTHROPIC_API_KEY=your-key       # never commit this
export DQ_MODEL=claude-sonnet-5-6       # optional: override the model
```

## Project layout

```
app.py                     Streamlit web app
dq/checks.py               The data quality checks
dq/explain.py              Plain-English explanations, report builder, optional AI summary
dq/cli.py                  Command-line interface
data/generate_sample.py    Creates the synthetic dataset with planted errors
tests/test_checks.py       Unit tests
```

## Design decisions

- **Everything is read as text first.** Nothing is silently converted, so `"TBC"` in a salary column is caught rather than becoming NaN.
- **Blank end dates are treated as optional by default** (an active employee has no termination date). Without this the tool reported an 80% "missing" rate that was not a real problem. Users can override which columns may be blank.
- **Row numbers match a spreadsheet** (header = row 1) so a user can find the record.
- **Planted-error sample data** gives a repeatable test: the sample contains known issues and the tests check they are found.

## Limitations and roadmap

- Checks are generic heuristics, not a business-rule engine. Next: user-defined rules (e.g. YAML config) and reference-data lookups.
- Typo detection is a simple string-similarity check and will miss some cases and occasionally flag valid rare values.
- Large files: loaded fully into memory. Next: chunked reading.
- Next: track quality over time, compare two file versions and export issues for ticketing.
- Not evaluated on real-world data. A proper evaluation needs labelled examples and measured precision/recall.

## How this was built

Built with AI-assisted development (Claude) as a product prototype: I defined the problem, user, scope and design decisions, reviewed the generated code, and tested it against data with known errors.

## Licence

MIT
