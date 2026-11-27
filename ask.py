import os, re, sqlite3
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(timeout=60_000))
MODEL = os.getenv("MODEL_NAME", "gemini-3.8-flash")
DB_PATH = "data/subscriptions.db"

SYSTEM = """You are an expert SQLite analyst.
Write ONE SQLite SELECT query that answers the user's question using the schema.
Return ONLY the SQL, with no explanation and no markdown."""


def get_schema():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table'").fetchall()
    conn.close()
    return "\n\n".join(r[0] for r in rows)


def generate_sql(question):
    prompt = f"<schema>\n{get_schema()}\n</schema>\n\nQuestion: {question}"
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0),
    )
    sql = response.text.strip()
    sql = re.sub(r"^```(?:sql)?\s*|\s*```$", "", sql)  # remove ```sql fences if added
    return sql.strip()


def run_sql(sql):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)  # read-only
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


if __name__ == "__main__":
    while True:
        question = input("\nAsk a question (or 'exit'): ").strip()
        if question.lower() == "exit":
            break
        sql = generate_sql(question)
        print("SQL:", sql)
        try:
            print("Result:", run_sql(sql))
        except Exception as e:
            print("SQL error:", e)