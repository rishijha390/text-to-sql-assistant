import json
from pathlib import Path

latest = max(Path("results").glob("run_*.json"), key=lambda p: p.stat().st_mtime)
data = json.loads(latest.read_text(encoding="utf-8"))
print(f"File: {latest}\n")

for r in data["results"]:
    if not r["correct"]:
        print(f"#{r['id']} {r['question']}")
        print(f"   status:    {r.get('status')}")
        print(f"   predicted: {r.get('predicted_sql')}")
        print(f"   expected:  {r.get('sql')}")
        print(f"   message:   {r.get('message')}\n")