import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from pipeline import load_data, build_db, summarize, write_dashboard


class PipelineTests(unittest.TestCase):
    def test_data_quality(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.csv"
            p.write_text("employee_id,department,start_date,completed_date\n"
                         "1,Data,2026-01-01,2026-01-03\n"
                         "1,Data,2026-01-01,2026-01-03\n"
                         "2,Data,2026-01-10,2026-01-09\n"
                         "3,,2026-01-01,\n"
                         "4,Data,wrong,\n"
                         "5,Data,2026-01-01,\n", encoding="utf-8")
            rows, errors = load_data(p)
            self.assertEqual(len(rows), 2)
            self.assertEqual(len(errors), 4)
            self.assertIsNone(rows[1][3])

    def test_metrics_and_cutoff(self):
        with sqlite3.connect(":memory:") as conn:
            build_db(conn, [
                ("1","Data","2026-01-01","2026-01-06"),
                ("2","Data","2026-01-01",None),
                ("3","People","2026-01-06","2026-01-21"),
                ("4","People","2026-01-21",None),
            ])
            r = summarize(conn, date(2026,1,20), 14)
            self.assertEqual(r["overall"], {"total":3,"completed":1,"in_progress":1,"overdue":1,"avg_completion_days":5.0,"completion_rate":33.3})
            self.assertEqual(r["departments"][1]["total"], 1)

    def test_department_breakdown_and_no_completion(self):
        with sqlite3.connect(":memory:") as conn:
            build_db(conn, [("1","Data","2026-01-01","2026-01-05"),
                ("2","Data","2026-01-01",None),("3","People","2026-01-01",None)])
            report = summarize(conn, date(2026,1,20))
            groups = {g["department"]: g for g in report["departments"]}
            self.assertEqual(groups["Data"]["completion_rate"], 50)
            self.assertEqual(groups["Data"]["avg_completion_days"], 4)
            self.assertEqual(groups["People"]["completion_rate"], 0)
            self.assertIsNone(groups["People"]["avg_completion_days"])
            report["input_quality"] = {"accepted":3,"rejected":0}
            with tempfile.TemporaryDirectory() as tmp:
                page = Path(tmp) / "report.html"
                write_dashboard(report, page)
                self.assertIn("Avg. days", page.read_text())
                self.assertIn("50.0%", page.read_text())

    def test_empty_population(self):
        with sqlite3.connect(":memory:") as conn:
            build_db(conn, [])
            o = summarize(conn, date(2026,1,20))["overall"]
            self.assertEqual(o["total"], 0)
            self.assertIsNone(o["completion_rate"])
            self.assertIsNone(o["avg_completion_days"])

    def test_repeatable_build_and_html_escape(self):
        with sqlite3.connect(":memory:") as conn:
            rows = [("1","<script>","2026-01-01",None)]
            build_db(conn, rows)
            build_db(conn, rows)
            report = summarize(conn, date(2026,1,20))
            report["input_quality"] = {"accepted":1,"rejected":0}
            self.assertEqual(report["overall"]["total"], 1)
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "report.html"
                write_dashboard(report, p)
                self.assertIn("&lt;script&gt;", p.read_text())
                self.assertNotIn("<script>", p.read_text())

    def test_invalid_target(self):
        with sqlite3.connect(":memory:") as conn:
            build_db(conn, [])
            with self.assertRaises(ValueError):
                summarize(conn, date(2026,1,20), -1)


if __name__ == "__main__":
    unittest.main()
