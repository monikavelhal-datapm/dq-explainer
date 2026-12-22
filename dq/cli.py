"""Command line use:  python -m dq.cli data/sample_hr_employees.csv [--ai] [--out report.md]"""
import argparse

from .checks import load_csv, run_all
from .explain import ai_summary, build_report


def main() -> None:
    p = argparse.ArgumentParser(description="Flag and explain data quality issues in a CSV.")
    p.add_argument("csv")
    p.add_argument("--key", nargs="*", help="Column(s) that should be unique (default: auto-detect)")
    p.add_argument("--optional", nargs="*", help="Column(s) allowed to be blank (default: end-date columns)")
    p.add_argument("--ai", action="store_true", help="Add an AI-written summary (needs ANTHROPIC_API_KEY)")
    p.add_argument("--out", help="Write the report to this Markdown file")
    args = p.parse_args()

    df = load_csv(args.csv)
    issues = run_all(df, args.key, args.optional)
    report = build_report(issues, len(df), args.csv)
    if args.ai:
        summary = ai_summary(issues, len(df))
        report = (f"## AI summary\n{summary}\n\n" if summary else "") + report
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"Report written to {args.out}")
    else:
        print(report)


if __name__ == "__main__":
    main()
