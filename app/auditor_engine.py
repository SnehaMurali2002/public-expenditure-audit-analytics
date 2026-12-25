import os
import re
from dotenv import load_dotenv
from google import genai
from google.cloud import bigquery
from google.oauth2 import service_account

load_dotenv()

PROJECT = os.getenv("GCP_PROJECT", "audit-analytics-516811")
KEYFILE = os.getenv("BQ_KEYFILE", "keys/bq-key.json")
DATASET = "analytics"
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
TABLES = ["fct_payments", "payment_flags", "dim_vendor", "dim_department",
          "dim_date", "vendor_risk", "rule_evaluation"]
MAX_BYTES = 200_000_000  # one question may read at most 200 MB

RULES = """
You write ONE Google BigQuery SQL query (standard SQL) for an audit analytics project.
Always write full table names like `__PROJECT__.__DATASET__.fct_payments`.
Use only these tables and columns:
__SCHEMA__

Business meaning:
- fct_payments: one row per payment. amount is in rupees (1 crore = 10,000,000).
- payment_flags: one row per payment per red-flag rule broken (payment_id, red_flag).
  A payment can have more than one flag. Count flagged payments with COUNT(DISTINCT payment_id).
- vendor_risk: one row per vendor with risk_score (0 to 100), risk_band (Low, Medium, High, Critical),
  ml_anomaly, city, total_spend.
- rule_evaluation: one row per red-flag rule with planted, flagged, caught, precision_pct, recall_pct.
- dim_vendor, dim_department, dim_date are descriptive tables. Join on vendor_id, dept_id,
  and fct_payments.payment_date = dim_date.date_day.
Return only the SQL, nothing else. Only SELECT. Add LIMIT 50 unless the result is a short summary.


IMPORTANT about payment_flags: it has one row per red flag, so the same payment_id can appear more than once. Never join fct_payments to payment_flags and then SUM(amount), because that counts a payment twice. For value at risk, first take unique flagged payments, for example: JOIN (SELECT DISTINCT payment_id FROM `__PROJECT__.__DATASET__.payment_flags`) f ON p.payment_id = f.payment_id. Value at risk = the SUM of amount over unique flagged payments, shown in crore (divide by 10000000). To count flagged payments, use COUNT(DISTINCT payment_id).
"""

BLOCKED = ["insert", "update", "delete", "drop", "create", "alter", "merge", "truncate",
           "grant", "revoke", "call", "execute", "export", "load", "declare", "begin"]

_schema_cache = {}


def bq_client():
    creds = service_account.Credentials.from_service_account_file(KEYFILE)
    return bigquery.Client(project=PROJECT, credentials=creds, location="asia-south1")


def gemini_client():
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def get_schema_text(bq):
    if "text" not in _schema_cache:
        names = ",".join("'" + t + "'" for t in TABLES)
        sql = f"""
        select table_name, column_name, data_type
        from `{PROJECT}.{DATASET}.INFORMATION_SCHEMA.COLUMNS`
        where table_name in ({names})
        order by table_name, ordinal_position
        """
        tables = {}
        for r in bq.query(sql).result():
            tables.setdefault(r.table_name, []).append(f"{r.column_name} ({r.data_type})")
        _schema_cache["text"] = "\n".join(f"{t}: " + ", ".join(c) for t, c in tables.items())
    return _schema_cache["text"]


def clean_sql(text):
    text = text.strip()
    text = re.sub(r"^```(?:sql)?\s*|\s*```$", "", text, flags=re.I).strip()
    return text.rstrip(";").strip()


def check_sql(sql):
    low = sql.lower()
    if not (low.startswith("select") or low.startswith("with")):
        raise ValueError("Only SELECT queries are allowed.")
    if ";" in sql:
        raise ValueError("Only one statement is allowed.")
    for word in BLOCKED:
        if re.search(rf"\b{word}\b", low):
            raise ValueError(f"The word '{word}' is not allowed.")
    if re.search(r"\braw\.", low) or "information_schema" in low:
        raise ValueError("Only the analytics tables can be used.")
    return sql


def run_query(bq, sql):
    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES)
    return bq.query(sql, job_config=cfg).result().to_dataframe(create_bqstorage_client=False)


def ask(question, bq=None, gem=None):
    bq = bq or bq_client()
    gem = gem or gemini_client()
    rules = (RULES.replace("__PROJECT__", PROJECT)
                  .replace("__DATASET__", DATASET)
                  .replace("__SCHEMA__", get_schema_text(bq)))
    out = gem.interactions.create(model=MODEL, input=rules + "\nQuestion: " + question).output_text
    sql = check_sql(clean_sql(out))
    return sql, run_query(bq, sql)


def explain(question, df, gem=None):
    gem = gem or gemini_client()
    prompt = (f"You help a government auditor. Question: {question}\n"
              f"Result table (first 20 rows):\n{df.head(20).to_string(index=False)}\n\n"
              "Answer in 2 or 3 simple sentences. Use only numbers from the table. "
              "Amounts are in rupees; say crore (1 crore = 10,000,000) for big amounts.")
    return gem.interactions.create(model=MODEL, input=prompt).output_text


if __name__ == "__main__":
    q = "Which 5 vendors have the highest risk score, and in which city are they?"
    sql, df = ask(q)
    print(sql)
    print(df)
    print(explain(q, df))