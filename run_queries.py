"""Builds the clean table, runs the 12 queries, saves the answers and the dashboard data."""
import re, duckdb, pandas as pd

con = duckdb.connect()
con.execute(open("sql/01_clean.sql").read())
answers = []
for block in re.split(r"(?m)^(?=-- Q\d+ )", open("sql/02_questions.sql").read()):
    if not block.strip():
        continue
    title, sql = block.strip().split("\n", 1)
    result = con.execute(sql).df()
    print(title); print(result.to_string(index=False))
    answers.append({"question": title[3:], "answer": result.to_csv(index=False).strip(), "query": sql.strip()})
pd.DataFrame(answers).to_csv("outputs/answer_table.csv", index=False)
con.execute("COPY orders_clean TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute("COPY store_nights TO 'data/store_nights.parquet' (FORMAT parquet)")
