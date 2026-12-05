import os
from google.cloud import bigquery

# Project ID: from the environment if set, otherwise your project
PROJECT = os.environ.get("GCP_PROJECT", "audit-analytics-516811")
KEY_FILE = os.environ.get("BQ_KEYFILE", "keys/bq-key.json")
DATASET = "raw"
TABLES = ["departments", "vendors", "purchase_orders", "payments", "answer_key"]

client = bigquery.Client.from_service_account_json(KEY_FILE, project=PROJECT)

# Make the dataset if it is missing
dataset = bigquery.Dataset(f"{PROJECT}.{DATASET}")
dataset.location = "asia-south1"
client.create_dataset(dataset, exists_ok=True)

for name in TABLES:
    path = f"data/{name}.csv"
    table_id = f"{PROJECT}.{DATASET}.{name}"
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.CSV,
        skip_leading_rows=1,
        autodetect=True,
        # WRITE_TRUNCATE = replace the table each time (safe to re-run)
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    with open(path, "rb") as f:
        job = client.load_table_from_file(f, table_id, job_config=job_config)
    job.result()  # wait until done
    rows = client.get_table(table_id).num_rows
    print(f"Loaded {name}: {rows} rows")

print("All done.")