"""Generate reproducible, completely fictional onboarding records."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(42)
with Path(__file__).with_name("onboarding.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["employee_id", "department", "start_date", "completed_date"])
    for i in range(1, 121):
        start = date(2026, 9, 1) + timedelta(days=rng.randrange(95))
        dept = rng.choice(["Engineering", "Finance", "People", "Sales"])
        finish = start + timedelta(days=rng.randint(3, 25)) if rng.random() < {"Engineering": .92, "Finance": .84, "People": .88, "Sales": .72}[dept] else None
        writer.writerow([f"EMP-{i:03}", dept, start.isoformat(), finish.isoformat() if finish else ""])
