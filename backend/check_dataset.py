
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

def load_json(filename):
    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")
intents = load_json("intents.json")

print("Dataset verification")
print("--------------------")
print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))
print("Intents:", len(intents))

assert len(restaurants) == 120
assert len(dishes) == 3000
assert len(intents) == 40

restaurant_ids = {r["id"] for r in restaurants}
dish_ids = {d["id"] for d in dishes}

assert len(restaurant_ids) == 120
assert len(dish_ids) == 3000

for dish in dishes:
    assert dish["restaurant_id"] in restaurant_ids, (
        f"Invalid restaurant ID: {dish['restaurant_id']}"
    )

print("\nAll dataset checks passed!")
