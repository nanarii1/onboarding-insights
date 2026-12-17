"""ETL and reporting for a synthetic employee onboarding dataset."""
from __future__ import annotations

import argparse
import csv
import html
import json
import sqlite3
from datetime import date
from pathlib import Path

FIELDS = ("employee_id", "department", "start_date", "completed_date")
SCHEMA = """
CREATE TABLE onboarding (
    employee_id TEXT PRIMARY KEY,
    department TEXT NOT NULL,
    start_date TEXT NOT NULL,
    completed_date TEXT
);
"""
STATUS_CTE = """
WITH statuses AS (
  SELECT *, CASE
      WHEN completed_date IS NOT NULL AND completed_date <= :as_of THEN 'completed'
      WHEN julianday(:as_of) - julianday(start_date) > :target THEN 'overdue'
      ELSE 'in_progress'
    END AS status,
    CASE WHEN completed_date <= :as_of
         THEN julianday(completed_date) - julianday(start_date) END AS completion_days
  FROM onboarding WHERE start_date <= :as_of
)
"""


def load_data(source: Path):
    """Validate and normalize rows before loading; reject malformed/duplicate records."""
    valid, errors, seen = [], [], set()
    with source.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != list(FIELDS):
            raise ValueError(f"CSV fields expected in this order: {', '.join(FIELDS)}")
        for line, row in enumerate(reader, start=2):
            try:
                if None in row or any(row[k] is None for k in FIELDS):
                    raise ValueError("incorrect field count")
                employee, department = (row[k].strip() for k in FIELDS[:2])
                if not employee or not department:
                    raise ValueError("employee_id and department are required")
                start = date.fromisoformat(row["start_date"].strip())
                completed = date.fromisoformat(row["completed_date"].strip()) if row["completed_date"].strip() else None
                if completed and completed < start:
                    raise ValueError("completion precedes start")
                if employee in seen:
                    raise ValueError("duplicate employee_id; first valid record retained")
                valid.append((employee, department, start.isoformat(), completed.isoformat() if completed else None))
                seen.add(employee)
            except ValueError as exc:
                errors.append({"line": line, "reason": str(exc)})
    return valid, errors


def build_db(conn: sqlite3.Connection, rows):
    """Rebuild only the onboarding table, making repeat runs deterministic."""
    with conn:
        conn.execute("DROP TABLE IF EXISTS onboarding")
        conn.execute(SCHEMA)
        conn.executemany("INSERT INTO onboarding VALUES (?, ?, ?, ?)", rows)


def summarize(conn: sqlite3.Connection, as_of: date, target: int = 14):
    if target < 0:
        raise ValueError("target_days must be nonnegative")
    conn.row_factory = sqlite3.Row
    params = {"as_of": as_of.isoformat(), "target": target}
    query = """
        COUNT(*) AS total,
        COUNT(CASE WHEN status = 'completed' THEN 1 END) AS completed,
        COUNT(CASE WHEN status = 'in_progress' THEN 1 END) AS in_progress,
        COUNT(CASE WHEN status = 'overdue' THEN 1 END) AS overdue,
        ROUND(AVG(completion_days), 1) AS avg_completion_days
    """
    overall = dict(conn.execute(STATUS_CTE + "SELECT " + query + " FROM statuses", params).fetchone())
    departments = [
        dict(r) for r in conn.execute(STATUS_CTE + "SELECT department, " + query + " FROM statuses GROUP BY department ORDER BY department", params)
    ]
    cohorts = [
        dict(r) for r in conn.execute(STATUS_CTE + "SELECT substr(start_date, 1, 7) AS cohort, " + query + " FROM statuses GROUP BY cohort ORDER BY cohort", params)
    ]
    for group in [overall, *departments, *cohorts]:
        group["completion_rate"] = round(100 * group["completed"] / group["total"], 1) if group["total"] else None
    return {"as_of": as_of.isoformat(), "target_days": target, "overall": overall, "departments": departments, "cohorts": cohorts}


def write_dashboard(report, output: Path):
    """Render a portable and accessible static HTML report, with no external dependencies."""
    esc = lambda v: html.escape(str(v))
    o = report["overall"]
    def pct(v):
        return "—" if v is None else f"{v:.1f}%"
    def number(v):
        return "—" if v is None else f"{v:g}"
    def render_table(groups, key, heading):
        rows = []
        for g in groups:
            rate = g["completion_rate"] or 0
            rows.append(f'<tr><th scope="row">{esc(g[key])}</th><td>{g["total"]}</td><td>{g["completed"]}</td><td>{g["in_progress"]}</td><td>{g["overdue"]}</td><td><div class="bar"><span style="width:{rate}%"></span></div>{pct(g["completion_rate"])}</td><td>{number(g["avg_completion_days"])}</td></tr>')
        return f'<section><h2>{heading}</h2><div class="scroll"><table><thead><tr><th scope="col">{heading}</th><th scope="col">Total</th><th scope="col">Completed</th><th scope="col">In progress</th><th scope="col">Overdue</th><th scope="col">Completion rate</th><th scope="col">Avg. days</th></tr></thead><tbody>{"".join(rows) or "<tr><td colspan=7>No records</td></tr>"}</tbody></table></div></section>'
    cards = [("Employees", o["total"]), ("Completion rate", pct(o["completion_rate"])), ("Overdue", o["overdue"]), ("Avg. days to complete", number(o["avg_completion_days"]))]
    card_markup = "".join(f'<article><p>{esc(label)}</p><strong>{esc(value)}</strong></article>' for label, value in cards)
    output.write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Onboarding Insights</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f7fa;color:#17263d;font:15px system-ui,sans-serif}}main{{max-width:1080px;margin:auto;padding:32px 24px}}header{{margin-bottom:28px}}h1{{font-size:36px;letter-spacing:-1.5px;margin:0 0 8px}}p{{color:#4b5d70;line-height:1.5;margin:0}}.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}}article,section{{background:white;border:1px solid #dce4eb;border-radius:12px;padding:20px}}article strong{{display:block;font-size:32px;margin-top:12px;color:#106f6a;font-variant-numeric:tabular-nums}}section{{margin:18px 0}}h2{{font-size:19px;margin:0 0 14px}}.scroll{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;text-align:left;font-variant-numeric:tabular-nums}}th,td{{padding:12px;border-bottom:1px solid #e6ecf1;white-space:nowrap}}thead{{color:#465b6d;font-size:12px}}.bar{{width:100px;height:8px;background:#e2eaf0;border-radius:8px;overflow:hidden;display:inline-block;margin-right:8px}}.bar span{{display:block;height:100%;background:#218b83}}footer{{margin-top:24px;font-size:13px}}@media(max-width:600px){{main{{padding:20px 12px}}h1{{font-size:28px}}}}
</style></head><body><main><header><h1>Onboarding Insights</h1><p>As of {esc(report["as_of"])} · Target: {esc(report["target_days"])} calendar days · Synthetic dataset</p></header>
<div class="kpis">{card_markup}</div>
{render_table(report["departments"], "department", "Department")}
{render_table(report["cohorts"], "cohort", "Start cohort")}
<footer><p>Completion rate = completed / started employees. Overdue = incomplete after the target. Average duration includes completed employees only. Starts and completions after the reporting date are excluded from the corresponding counts.</p><p>Input quality: {esc(report["input_quality"]["accepted"])} accepted, {esc(report["input_quality"]["rejected"])} rejected.</p></footer></main></body></html>""", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/onboarding.csv"))
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 11, 30))
    parser.add_argument("--target-days", type=int, default=14)
    parser.add_argument("--output", type=Path, default=Path("output"))
    args = parser.parse_args()
    rows, errors = load_data(args.source)
    args.output.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(args.output / "onboarding.db") as conn:
        build_db(conn, rows)
        report = summarize(conn, args.as_of, args.target_days)
    report["input_quality"] = {"accepted": len(rows), "rejected": len(errors)}
    (args.output / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.output / "rejected.json").write_text(json.dumps(errors, indent=2, ensure_ascii=False), encoding="utf-8")
    write_dashboard(report, args.output / "dashboard.html")
    print(f"Accepted: {len(rows)} | Rejected: {len(errors)} | Report: {args.output / 'dashboard.html'}")


if __name__ == "__main__":
    main()
