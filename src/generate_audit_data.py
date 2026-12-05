"""
Synthetic public-expenditure dataset for the "Public Expenditure Audit Analytics" project.
Fully fictional: no real department, vendor or payment.

Creates 5 CSV files in ./data :
  departments.csv, vendors.csv, purchase_orders.csv, payments.csv, answer_key.csv
The answer_key lists every red flag that was planted on purpose,
so you can later measure how many your SQL tests catch.

Run:  python generate_audit_data.py
"""
import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)          # fixed seed = same data every run
OUT = Path("data"); OUT.mkdir(exist_ok=True)

N_VENDORS = 1200
N_PAYMENTS = 200_000
FY_START, FY_END = pd.Timestamp("2025-04-01"), pd.Timestamp("2026-03-31")
APPROVAL_LIMIT = 500_000                 # payments above ₹5 lakh need senior approval

# ---------- 1. Departments ----------
dept_names = ["Public Works", "Health & Family Welfare", "School Education", "Rural Development",
              "Water Resources", "Agriculture", "Transport", "Urban Development",
              "Social Welfare", "Energy", "Home", "Revenue"]
dept_weight = np.array([18, 14, 13, 11, 9, 7, 7, 6, 5, 4, 3, 3], float); dept_weight /= dept_weight.sum()
departments = pd.DataFrame({
    "dept_id": [f"D{i+1:02d}" for i in range(len(dept_names))],
    "dept_name": dept_names,
    "budget_cr": (dept_weight * 4800).round(0),
})

# ---------- 2. Vendors ----------
prefixes = ["Sri", "Shree", "New", "Om", "Jai", "Bharat", "Lakshmi", "Ganesh", "Sai", "Royal",
            "Vijay", "Kaveri", "Annapurna", "Surya", "Ganga", "National", "Modern", "United"]
cores = ["Constructions", "Enterprises", "Traders", "Infra Projects", "Medical Agencies",
         "Suppliers", "Engineering Works", "Services", "Associates", "Pharma Distributors",
         "Stationers", "Electricals", "Builders", "Transport Co", "Agro Solutions"]
suffix = ["Pvt Ltd", "LLP", "", "& Sons", "Co"]
cities = ["Chennai", "Madurai", "Coimbatore", "Tiruchirappalli", "Salem", "Tirunelveli", "Vellore", "Erode"]
names = set()
while len(names) < N_VENDORS:
    names.add(" ".join(x for x in [rng.choice(prefixes), rng.choice(cores), rng.choice(suffix)] if x))
vendors = pd.DataFrame({
    "vendor_id": [f"V{i+1:05d}" for i in range(N_VENDORS)],
    "vendor_name": sorted(names),
    "city": rng.choice(cities, N_VENDORS),
    "bank_account": [f"{rng.integers(10**11, 10**12)}" for _ in range(N_VENDORS)],
    "address": [f"{rng.integers(1, 400)}, {rng.choice(['Main Rd','Cross St','Nagar','Salai','Layout'])}" for _ in range(N_VENDORS)],
    "registered_on": pd.to_datetime("2012-01-01") + pd.to_timedelta(rng.integers(0, 4800, N_VENDORS), "D"),
})
answer = []

# RED FLAG A: groups of vendors sharing one bank account (possible shell vendors)
shell_ids = rng.choice(vendors.index, 36, replace=False)
for grp in np.array_split(shell_ids, 12):
    acct = vendors.loc[grp[0], "bank_account"]
    vendors.loc[grp, "bank_account"] = acct
    for i in grp:
        answer.append(("vendor", vendors.loc[i, "vendor_id"], "Shared bank account"))

# Vendor activity is skewed: a few big vendors get most payments (realistic)
vendor_w = rng.pareto(1.3, N_VENDORS) + 0.05; vendor_w /= vendor_w.sum()
vendor_dept = rng.choice(departments.dept_id, N_VENDORS, p=dept_weight)  # each vendor mainly serves one dept

# ---------- 3. Payments ----------
days = (FY_END - FY_START).days + 1
day_idx = np.arange(days)
dates_all = FY_START + pd.to_timedelta(day_idx, "D")
w = np.ones(days)
w[dates_all.month == 3] *= 2.6           # March year-end rush ("spend before it lapses")
w[dates_all.weekday >= 5] *= 0.04        # government rarely pays on weekends
w /= w.sum()

v_idx = rng.choice(N_VENDORS, N_PAYMENTS, p=vendor_w)
amount = np.round(np.exp(rng.normal(11.2, 1.25, N_PAYMENTS)), 2)   # lognormal ~ ₹70k median
amount = np.clip(amount, 1_500, 4.5e7)
pay = pd.DataFrame({
    "payment_id": [f"P{i+1:07d}" for i in range(N_PAYMENTS)],
    "vendor_id": vendors.vendor_id.values[v_idx],
    "dept_id": np.where(rng.random(N_PAYMENTS) < 0.85, vendor_dept[v_idx],
                        rng.choice(departments.dept_id, N_PAYMENTS, p=dept_weight)),
    "payment_date": dates_all[rng.choice(days, N_PAYMENTS, p=w)],
    "amount": amount,
    "approver_id": [f"E{x:04d}" for x in rng.integers(1, 260, N_PAYMENTS)],
    "invoice_no": [f"INV/{x}" for x in rng.integers(10**6, 10**7, N_PAYMENTS)],
})
pay["po_id"] = [f"PO{x:06d}" for x in range(len(pay))]
pay["po_date"] = pay.payment_date - pd.to_timedelta(rng.integers(7, 90, len(pay)), "D")

def flag(ids, name):
    answer.extend(("payment", i, name) for i in ids)

# RED FLAG B: duplicate invoices (same vendor, invoice no, amount paid twice within 30 days)
src = pay.sample(700, random_state=1)
dup = src.copy()
dup["payment_date"] = dup.payment_date + pd.to_timedelta(rng.integers(1, 30, len(dup)), "D")
dup["payment_date"] = dup.payment_date.clip(upper=FY_END)
dup["payment_id"] = [f"P{N_PAYMENTS + i + 1:07d}" for i in range(len(dup))]
dup["po_id"] = src.po_id.values
flag(dup.payment_id, "Duplicate invoice")

# RED FLAG C: split purchases (one job broken into 3-4 payments just under the ₹5 lakh limit)
rows, k = [], len(pay) + len(dup)
for _ in range(420):
    base = pay.sample(1, random_state=int(rng.integers(1e9))).iloc[0]
    for j in range(rng.integers(3, 5)):
        r = base.copy(); k += 1
        r["payment_id"] = f"P{k:07d}"
        r["amount"] = round(float(rng.uniform(0.90, 0.995) * APPROVAL_LIMIT), 2)
        r["payment_date"] = min(base.payment_date + pd.Timedelta(days=int(rng.integers(0, 6))), FY_END)
        r["invoice_no"] = f"INV/{rng.integers(10**6, 10**7)}"
        rows.append(r)
split = pd.DataFrame(rows)
flag(split.payment_id, "Split below approval limit")
pay = pd.concat([pay, dup, split], ignore_index=True)

# RED FLAG D: round-sum payments (exact multiples of ₹1 lakh, often estimates not invoices)
rs = pay.sample(900, random_state=3).index
pay.loc[rs, "amount"] = rng.integers(1, 40, len(rs)) * 100_000.0
flag(pay.loc[rs, "payment_id"], "Round-sum amount")

# RED FLAG E: payment released before the purchase order existed
pb = pay.sample(650, random_state=4).index
pay.loc[pb, "po_date"] = pay.loc[pb, "payment_date"] + pd.to_timedelta(rng.integers(3, 40, len(pb)), "D")
flag(pay.loc[pb, "payment_id"], "Payment before PO")

# RED FLAG F: weekend/holiday payments beyond normal (planted extra)
wk = pay.sample(500, random_state=5).index
sat = pay.loc[wk, "payment_date"] + pd.to_timedelta((5 - pay.loc[wk, "payment_date"].dt.weekday) % 7, "D")
pay.loc[wk, "payment_date"] = sat.clip(upper=FY_END)
flag(pay.loc[wk, "payment_id"], "Weekend payment")

# RED FLAG G: a few vendors whose amounts are invented (break Benford's Law: too many 6-9 first digits)
fake_vendors = rng.choice(vendors.vendor_id, 15, replace=False)
fv = pay.vendor_id.isin(fake_vendors)
lead = rng.choice([6, 7, 8, 9], fv.sum())
mag = 10 ** rng.integers(4, 6, fv.sum())
pay.loc[fv, "amount"] = np.round(lead * mag + rng.uniform(0, mag * 0.99, fv.sum()), 2)
answer.extend(("vendor", v, "Benford anomaly") for v in fake_vendors)

# ---------- 4. Real-world messiness (to practise cleaning) ----------
pay.loc[pay.sample(1800, random_state=6).index, "approver_id"] = None                 # missing values
vend_msg = vendors.sample(140, random_state=7).index
vendors.loc[vend_msg, "vendor_name"] = vendors.loc[vend_msg, "vendor_name"].str.upper() + " "  # inconsistent text

pay = pay.sort_values("payment_date").reset_index(drop=True)
po = pay[["po_id", "dept_id", "vendor_id", "po_date"]].drop_duplicates("po_id")
pay = pay.drop(columns=["po_date"])

departments.to_csv(OUT / "departments.csv", index=False)
vendors.to_csv(OUT / "vendors.csv", index=False)
po.to_csv(OUT / "purchase_orders.csv", index=False)
pay.to_csv(OUT / "payments.csv", index=False)
pd.DataFrame(answer, columns=["level", "id", "red_flag"]).to_csv(OUT / "answer_key.csv", index=False)
print(f"payments: {len(pay):,} rows | vendors: {len(vendors):,} | POs: {len(po):,} | planted flags: {len(answer):,}")
