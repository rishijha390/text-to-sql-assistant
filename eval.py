import json, sys, time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from ask import answer, run_sql, MODEL, USE_DATE, USE_GLOSSARY, MAX_FIXES


def normalize(rows):
    """Make results comparable: round decimals, ignore row order."""
    clean = [tuple(round(v, 2) if isinstance(v, float) else v for v in row) for row in rows]
    return sorted(clean, key=repr)


SPLIT = sys.argv[1] if len(sys.argv) > 1 else "dev"
tests = [t for t in json.loads(Path("tests.json").read_text(encoding="utf-8"))
         if SPLIT == "all" or t["split"] == SPLIT]
config = {"USE_DATE": USE_DATE, "USE_GLOSSARY": USE_GLOSSARY, "MAX_FIXES": MAX_FIXES}
print(f"Running {len(tests)} tests from split: {SPLIT}")
print(f"Config: {config}\n")

results = []
for t in tests:
    expect = t.get("expect", "rows")       # "rows" = normal test, "cannot_answer" = must refuse
    expected = normalize(run_sql(t["sql"])) if expect == "rows" else None
    res, correct, api_error = None, False, None
    try:
        res = answer(t["question"])
        if expect == "cannot_answer":
            correct = res["status"] in ("cannot_answer", "blocked")
        else:
            correct = res["status"] == "ok" and normalize(res["rows"]) == expected
    except Exception as e:
        api_error = str(e)

    if api_error:
        label = "ERROR"
    else:
        label = "PASS" if correct else f"FAIL ({res['status']})"
    print(f"[{label}] #{t['id']} ({t['difficulty']}) {t['question']}")

    results.append({**t, "status": res["status"] if res else None,
                    "predicted_sql": res["sql"] if res else None,
                    "message": res["message"] if res else api_error,
                    "correct": correct})
    time.sleep(5)  # stay under the free-tier limit of 15 requests per minute

total = sum(r["correct"] for r in results)
print(f"\nModel: {MODEL}")
print(f"Split: {SPLIT}")
print(f"Config: {config}")
print(f"Overall: {total}/{len(results)} = {total / len(results):.0%}")

api_errors = sum(1 for r in results if r["status"] is None)
if api_errors:
    print(f"WARNING: {api_errors} tests got no answer (API errors). Score is not reliable, rerun.")

by_level = defaultdict(lambda: [0, 0])
for r in results:
    by_level[r["difficulty"]][0] += r["correct"]
    by_level[r["difficulty"]][1] += 1
for level, (c, n) in by_level.items():
    print(f"  {level}: {c}/{n}")

Path("results").mkdir(exist_ok=True)
out = Path("results") / f"run_{SPLIT}_{datetime.now():%Y%m%d_%H%M%S}.json"
out.write_text(json.dumps({"model": MODEL, "split": SPLIT, "config": config,
                           "score": total / len(results), "results": results},
                          indent=2), encoding="utf-8")
print(f"Saved to {out}")