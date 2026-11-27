import json
from pathlib import Path

latest = max(Path("results").glob("run_*.json"), key=lambda p: p.stat().st_mtime)
data = json.loads(latest.read_text(encoding="utf-8"))
print(f"File: {latest}\n")

for r in data["results"]:
    if not r["correct"]:
        print(f"#{r['id']} {r['question']}")
        print(f"   predicted: {r['predicted_sql']}")
        print(f"   error:     {r['error']}\n")