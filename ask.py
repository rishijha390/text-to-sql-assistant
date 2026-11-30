import os, re, sqlite3, time
from datetime import date
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(timeout=60_000))
MODEL = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
DB_PATH = "data/subscriptions.db"

# ---- Phase 4 switches ----
USE_DATE = True
USE_GLOSSARY = True
MAX_FIXES = 2

# ---- Phase 5 safety limits ----
MAX_ROWS = 200          # never return more rows than this
QUERY_TIMEOUT_S = 5     # abort queries running longer than this

BASE_RULES = """You are an expert SQLite analyst.
Write ONE SQLite SELECT query that answers the user's question using the schema.
Return ONLY the SQL, with no explanation and no markdown.
If the question cannot be answered from this schema, or asks to change or delete data,
reply exactly: CANNOT_ANSWER: <short reason>"""

GLOSSARY = """Business definitions (follow these exactly):
- Churn rate: the percentage of subscriptions whose status is CLOSED.
- A churned customer has at least one CLOSED subscription and no ACTIVE subscriptions."""

FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|TRUNCATE)\b",
    re.IGNORECASE,
)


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
            wait = 30 if "429" in str(e) else 2 ** attempt
            print(f"  LLM call failed ({e.__class__.__name__}), retrying in {wait}s...")
            time.sleep(wait)
    raise RuntimeError("LLM unavailable after retries, please try again later.")


def clean_sql(text):
    sql = text.strip()
    sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql)
    return sql.strip()


def generate_sql(question, previous_sql=None, error=None):
    prompt = f"<schema>\n{get_schema()}\n</schema>\n\nQuestion: {question}"
    if previous_sql:
        prompt += (f"\n\nYour previous SQL was:\n{previous_sql}\n"
                   f"It failed with this error:\n{error}\n"
                   "Write a corrected SQL query.")
    return clean_sql(call_llm(build_system_prompt(), prompt))


def validate_sql(sql):
    """Allow only a single read-only SELECT (or WITH ... SELECT) statement."""
    s = sql.strip().rstrip(";").strip()
    if not s:
        return False, "Empty query."
   # Blank out text inside  quotes, so values like 'CREATE' or 'a;b' aren't mistaken for SQL
    code_only = re.sub(r"'(?:[^']|'')*'", "''", s)
    if ";" in code_only:
        return False, "Only a single SQL statement is allowed."
    if not re.match(r"^(SELECT|WITH)\b", code_only, re.IGNORECASE):
        return False, "Only SELECT queries are allowed."
    if FORBIDDEN.search(code_only):
        return False, "Query contains a forbidden keyword."
    return True, s


def run_sql(sql, max_rows=None):
    """Run on a read-only connection with a timeout. max_rows=None returns all rows."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    deadline = time.monotonic() + QUERY_TIMEOUT_S
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    try:
        cur = conn.execute(sql)
        return cur.fetchall() if max_rows is None else cur.fetchmany(max_rows)
    finally:
        conn.close()

def run_sql_with_columns(sql, max_rows):
    """Like run_sql, but also returns column names (for displaying tables)."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    deadline = time.monotonic() + QUERY_TIMEOUT_S
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    try:
        cur = conn.execute(sql)
        columns = [d[0] for d in cur.description]
        return columns, cur.fetchmany(max_rows)
    finally:
        conn.close()


def answer(question):
    """Generate SQL, check it, run it safely, and self-correct on errors."""
    sql = generate_sql(question)
    for attempt in range(MAX_FIXES + 1):
        if sql.upper().startswith("CANNOT_ANSWER"):
            reason = sql.split(":", 1)[1].strip() if ":" in sql else "Not answerable from this data."
            return {"status": "cannot_answer", "sql": None, "rows": None,
                    "message": reason, "attempts": attempt + 1}

        ok, result = validate_sql(sql)
        if not ok:
            return {"status": "blocked", "sql": sql, "rows": None,
                    "message": result, "attempts": attempt + 1}
        sql = result

        try:
            columns, rows = run_sql_with_columns(sql, MAX_ROWS + 1)
            return {"status": "ok", "sql": sql, "columns": columns, "rows": rows[:MAX_ROWS],
                    "truncated": len(rows) > MAX_ROWS, "message": None, "attempts": attempt + 1}
        except sqlite3.Error as e:
            if attempt == MAX_FIXES:
                return {"status": "error", "sql": sql, "rows": None,
                        "message": str(e), "attempts": attempt + 1}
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

        if res["status"] == "ok":
            print("SQL:", res["sql"])
            print("Result:", res["rows"])
            if res["truncated"]:
                print(f"(showing first {MAX_ROWS} rows only)")
        elif res["status"] == "cannot_answer":
            print("Can't answer that from this data:", res["message"])
        elif res["status"] == "blocked":
            print("Blocked for safety:", res["message"])
        else:
            print("SQL error:", res["message"])