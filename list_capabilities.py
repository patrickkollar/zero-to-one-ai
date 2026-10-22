import json
from pathlib import Path

profile_path = Path("career_intelligence/data/career_intelligence_synthesis.json")
profile = json.loads(profile_path.read_text(encoding="utf-8"))

for number, capability in enumerate(profile["capabilities"], start=1):
    category = capability.get("category", "Uncategorized")
    statement = capability.get("statement", "No statement")
    source = capability.get("source", "Unknown")

    print(f"{number}. [{category}] {statement} (source: {source})")