import time
from auditor_engine import bq_client, gemini_client, ask, explain, MODEL

bq = bq_client()
gem = gemini_client()
q = "Which vendors in Salem look riskiest?"

t = time.time()
r = gem.interactions.create(model=MODEL, input="Say hi")
print("Plain Gemini call:", round(time.time() - t, 1), "seconds")

t = time.time()
sql, df = ask(q, bq, gem)
print("ask (SQL + BigQuery):", round(time.time() - t, 1), "seconds")

t = time.time()
explain(q, df, gem)
print("explain:", round(time.time() - t, 1), "seconds")