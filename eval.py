import json, sys, time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from ask import generate_sql, run_sql, MODEL


def normalize(rows):
    """Make results comparable: round decimals, ignore row order."""
    clean = [tuple(round(v, 2) if isinstance(v, float) else v for v in row) for row in rows]
    return sorted(clean, key=repr)


# Choose which tests to run: dev, test, or all
SPLIT = sys.argv[1] if len(sys.argv) > 1 else "dev"
tests = [t for t in json.loads(Path("tests.json").read_text(encoding="utf-8"))
         if SPLIT == "all" or t["split"] == SPLIT]
print(f"Running {len(tests)} tests from split: {SPLIT}\n")

results = []
for t in tests:
    expected = normalize(run_sql(t["sql"]))
    pred_sql, correct, error = None, False, None
    try:
        pred_sql = generate_sql(t["question"])
        correct = normalize(run_sql(pred_sql)) == expected
    except Exception as e:
        error = str(e)

    # PASS = right answer, FAIL = wrong SQL, ERROR = no answer from the API
    status = "PASS" if correct else ("ERROR" if pred_sql is None else "FAIL")
    print(f"[{status}] #{t['id']} ({t['difficulty']}) {t['question']}")
    results.append({**t, "predicted_sql": pred_sql, "correct": correct, "error": error})
    time.sleep(5)  # stay under the free-tier limit of 15 requests per minute

# Score overall and per difficulty
total = sum(r["correct"] for r in results)
print(f"\nModel: {MODEL}")
print(f"Split: {SPLIT}")
print(f"Overall: {total}/{len(results)} = {total