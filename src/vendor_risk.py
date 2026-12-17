import os
import numpy as np
import pandas as pd
from google.cloud import bigquery
from sklearn.ensemble import IsolationForest

PROJECT = os.environ.get("GCP_PROJECT", "audit-analytics-516811")
KEY_FILE = os.environ.get("BQ_KEYFILE", "keys/bq-key.json")
client = bigquery.Client.from_service_account_json(KEY_FILE, project=PROJECT)
A = f"{PROJECT}.analytics"

# Points given to each red flag (bigger = more serious)
WEIGHTS = {
    "Duplicate invoice": 25,
    "Split below approval limit": 20,
    "Payment before PO": 15,
    "Round-sum amount": 8,
    "Weekend payment": 5,
}
NAMES = {
    "Duplicate invoice": "duplicate_invoice",
    "Split below approval limit": "split_below_limit",
    "Payment before PO": "payment_before_po",
    "Round-sum amount": "round_sum",
    "Weekend payment": "weekend",
}

# ---------- 1. Read the tables dbt made ----------
pay = client.query(f"""
    select vendor_id,
           count(*) as n_payments,
           sum(amount) as total_spend,
           avg(amount) as avg_amount,
           max(amount) as max_amount
    from `{A}.fct_payments`
    group by vendor_id
""").to_dataframe()

flag_counts = client.query(f"""
    select p.vendor_id, f.red_flag, count(distinct f.payment_id) as n
    from `{A}.payment_flags` f
    join `{A}.fct_payments` p on f.payment_id = p.payment_id
    group by p.vendor_id, f.red_flag
""").to_dataframe()

vendors = client.query(f"""
    select vendor_id, vendor_name, city, vendors_on_account
    from `{A}.dim_vendor`
""").to_dataframe()

benford = client.query(f"""
    select vendor_id, benford_mad as mad
    from `{A}.vendor_benford`
""").to_dataframe()

# ---------- 2. One row per vendor ----------
counts = (flag_counts
          .pivot_table(index="vendor_id", columns="red_flag", values="n",
                       aggfunc="sum", fill_value=0)
          .reindex(columns=list(WEIGHTS), fill_value=0))

v = (pay.set_index("vendor_id")
        .join(counts).fillna(0)
        .join(vendors.set_index("vendor_id"))
        .join(benford.set_index("vendor_id")))
v["mad"] = v["mad"].fillna(0)
for c in v.columns:
    if c not in ("vendor_name", "city"):
        v[c] = v[c].astype(float)

# ---------- 3. Rule-based risk score (0-100) ----------
raw = 0
for rule, w in WEIGHTS.items():
    rate = v[rule] / v["n_payments"]              # share of this vendor's payments
    raw = raw + w * np.minimum(rate * 20, 1)      # 5% or more = full points
raw = raw + 30 * (v["vendors_on_account"] > 1)    # shares a bank account
raw = raw + 25 * (v["mad"] > 0.12)                # Benford anomaly
v["risk_score"] = (raw / raw.max() * 100).round(0)
v["risk_band"] = pd.cut(v["risk_score"], [-1, 25, 50, 75, 100],
                        labels=["Low", "Medium", "High", "Critical"]).astype(str)

# ---------- 4. Machine learning second opinion ----------
features = ["n_payments", "avg_amount", "max_amount", "mad", "vendors_on_account"] + list(WEIGHTS)
X = v[features].copy()
for rule in WEIGHTS:
    X[rule] = X[rule] / v["n_payments"]
model = IsolationForest(n_estimators=300, contamination=0.05, random_state=42)
model.fit(X)
v["ml_anomaly"] = model.predict(X) == -1          # True = looks unusual
v["ml_score"] = (-model.score_samples(X)).round(3)

# ---------- 5. Save to BigQuery ----------
out = v.rename(columns=NAMES).rename(columns={"mad": "benford_mad"}).reset_index()
for c in list(NAMES.values()) + ["n_payments", "vendors_on_account", "risk_score"]:
    out[c] = out[c].astype(int)

job = client.load_table_from_dataframe(
    out, f"{A}.vendor_risk",
    job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE"),
)
job.result()
print(f"Saved {len(out)} vendors to {A}.vendor_risk\n")

print(out["risk_band"].value_counts(), "\n")
print(pd.crosstab(out["risk_band"], out["ml_anomaly"]), "\n")
print(out.sort_values("risk_score", ascending=False)
         [["vendor_name", "risk_score", "ml_anomaly"]].head(8).to_string(index=False))