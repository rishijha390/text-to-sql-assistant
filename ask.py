import os, re, sqlite3, time
from datetime import date
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(timeout=60_000))
MODEL = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
DB_PATH = "data/subscriptions.db"

# ---- Phase 4 switches: turn on one at a time and rerun eval.py dev ----
USE_DATE = True       # add today's date to the prompt
USE_GLOSSARY = True   # add business definitions to the prompt
MAX_FIXES = 2          # self-correction attempts on SQL errors (0 = off, try 2)

BASE_RULES = """You are an expert SQLite analyst.
Write ONE SQLite SELECT query that answers the user's question using the schema.
Return ONLY the SQL, with no explanation and no markdown."""

# Built from DEV failures only (never from test failures)
GLOSSARY = """Business definitions (follow these exactly):
- Churn rate: the percentage of subscriptions whose status is CLOSED.
- A churned customer has at least one CLOSED subscription and no ACTIVE subscriptions."""


def build_system_prompt():
    parts = [BASE_RULES]
    if USE_DATE:
        parts.append(f"Today's date is {date.today().isoformat()}. "
                     "Use it for relative dates like 'this month' or 'last year'.")
    if USE_GLOSSARY:
        parts.append(GLOSSARY)
    return "\n\n".join(parts)


def get_schema():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table'").fetchall()
    conn.close()
    return "\n\n".join(r[0] for r in rows)


def call_llm(system, prompt, retries=4):
    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(system_instruction=system, temperature=0),
            )
            return response.text
        except Exception as e:
            wait = 30 if "429" in str(e) else 2 ** attempt  # rate limit -> wait longer
            print(f"  LLM call failed ({e.__class__.__name__}), retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError("LLM unavailable after retries, please try again later.")


def clean_sql(text):
    sql = text.strip()
    sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql)  # remove ```sql fences
    return sql.strip()


def generate_sql(question, previous_sql=None, error=None):
    prompt = f"<schema>\n{get_schema()}\n</schema>\n\nQuestion: {question}"
    if previous_sql:
        prompt += (f"\n\nYour previous SQL was:\n{previous_sql}\n"
                   f"It failed with this error:\n{error}\n"
                   "Write a corrected SQL query.")
    return clean_sql(call_llm(build_system_prompt(), prompt))


def run_sql(sql):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)  # read-only
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def answer(question):
    """Generate SQL, run it, and self-correct on errors up to MAX_FIXES times."""
    sql = generate_sql(question)
    for attempt in range(MAX_FIXES + 1):
        try:
            rows = run_sql(sql)
            return {"sql": sql, "rows": rows, "error": None, "attempts": attempt + 1}
        except sqlite3.Error as e:
            if attempt == MAX_FIXES:
                return {"sql": sql, "rows": None, "error": str(e), "attempts": attempt + 1}
            sql = generate_sql(question, previous_sql=sql, error=str(e))


if __name__ == "__main__":
    while True:
        question = input("\nAsk a question (or 'exit'): ").strip()
        if question.lower() == "exit":
            break
        try:
            res = answer(question)
        except RuntimeError as e:
            print(e)
            continue
        print("SQL:", res["sql"])
        if res["error"]:
            print("SQL error:", res["error"])
        else:
            print("Result:", res["rows"])
        if res["attempts"] > 1:
            print(f"(self-corrected after {res['attempts']} attempts)")