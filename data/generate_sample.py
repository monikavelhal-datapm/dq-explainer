"""Generate a synthetic HR dataset with deliberate data quality problems.

All data is fictional. Run:  python data/generate_sample.py
"""
import random
from pathlib import Path

import pandas as pd

random.seed(42)
N = 300
DEPTS = ["Finance", "Payroll", "Rewards", "Talent", "HR Operations"]
COUNTRIES = ["UK", "India", "USA", "Switzerland", "Singapore"]
FIRST = ["Aarav", "Maya", "Liam", "Sofia", "Noah", "Priya", "Oliver", "Chen", "Zara", "Ethan"]
LAST = ["Shah", "Patel", "Smith", "Jones", "Keller", "Tan", "Brown", "Rao", "Evans", "Meier"]

rows = []
for i in range(1, N + 1):
    first, last = random.choice(FIRST), random.choice(LAST)
    hire = pd.Timestamp("2015-01-01") + pd.Timedelta(days=random.randint(0, 3400))
    left = hire + pd.Timedelta(days=random.randint(200, 2500)) if random.random() < 0.2 else None
    rows.append({
        "employee_id": f"E{i:04d}",
        "full_name": f"{first} {last}",
        "email": f"{first}.{last}{i}@example.com".lower(),
        "department": random.choice(DEPTS),
        "country": random.choice(COUNTRIES),
        "hire_date": hire.strftime("%Y-%m-%d"),
        "termination_date": left.strftime("%Y-%m-%d") if left is not None else "",
        "salary": random.randint(32, 140) * 1000,
    })
df = pd.DataFrame(rows)
df["salary"] = df["salary"].astype(str)  # allow bad text values to be injected

# ---- inject problems ----
df.loc[random.sample(range(N), 18), "email"] = ""                                 # missing
df.loc[random.sample(range(N), 7), "email"] = "not-an-email"                      # invalid
df.loc[random.sample(range(N), 12), "department"] = "payroll "                    # case/space variants
df.loc[random.sample(range(N), 9), "department"] = "FINANCE"
df.loc[[40], "department"] = "Fiannce"                                            # typo
df.loc[random.sample(range(N), 5), "salary"] = "-45000"                             # negative
df.loc[[10, 77], "salary"] = "9900000"                                            # outliers
df.loc[[120], "salary"] = "TBC"                                                   # text in number
df.loc[[15, 16, 17], "hire_date"] = ["15/03/2019", "03/11/2020", "2021-07-09"]    # mixed formats
df.loc[[60], "hire_date"] = "2031-01-15"                                          # future
df.loc[[90], "hire_date"] = "31-31-2020"                                          # invalid
df.loc[[200, 201], "termination_date"] = ["2012-05-01", "2010-01-01"]             # before hire
df.loc[[250, 251], "hire_date"] = ["2018-06-01", "2018-06-01"]
df = pd.concat([df, df.iloc[[5, 6, 7]]], ignore_index=True)                       # exact duplicates
df.loc[len(df) - 1, "employee_id"] = "E0001"                                      # duplicate key

out = Path(__file__).parent / "sample_hr_employees.csv"
df.to_csv(out, index=False)
print(f"Wrote {len(df)} rows to {out}")
