
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

files = ["restaurants.json", "dishes.json", "intents.json"]

for filename in files:
    path = DATA_DIR / filename

    print(f"\n{'=' * 55}")
    print(f"FILE: {filename}")
    print("=" * 55)

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        print("Total records:", len(data))
        if data:
            print("First record fields:", list(data[0].keys()))
            print("\nFirst record:")
            print(json.dumps(data[0], indent=2, ensure_ascii=False))

    elif isinstance(data, dict):
        print("Top-level keys:", list(data.keys()))
        for key, value in data.items():
            if isinstance(value, list):
                print(f"\n{key}: {len(value)} records")
                if value:
                    print("First record fields:", list(value[0].keys()))
                    print(json.dumps(value[0], indent=2, ensure_ascii=False))
            else:
                print(f"{key}: {type(value).__name__}")
