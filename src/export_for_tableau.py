import os
from pathlib import Path
from google.cloud import bigquery
from google.oauth2 import service_account

PROJECT = os.getenv("GCP_PROJECT", "audit-analytics-516811")
KEY = os.getenv("BQ_KEYFILE", "keys/bq-key.json")
OUT = Path("data/tableau")
OUT.mkdir(parents=True, exist_ok=True)

creds = service_account.Credentials.from_service_account_file(KEY)
client = bigquery.Client(project=PROJECT, credentials=creds, location="asia-south1")

TABLES = ["dim_date", "dim_department", "dim_vendor", "fct_payments",
          "payment_flags", "rule_evaluation", "vendor_risk"]

for t in TABLES:
    df = client.query(f"select * from `{PROJECT}.analytics.{t}`").to_dataframe()
    df.to_csv(OUT / f"{t}.csv", index=False)
    print(t, len(df), "rows")
print("Done. Files are in data/tableau")