
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

# Load backend/.env
load_dotenv(Path(__file__).resolve().parent / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from backend/.env")

# Dataset location: twiggy-genie/data/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def load_json(filename):
    file_path = DATA_DIR / filename

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def validate_dataset(restaurants, dishes):
    restaurant_ids = [r["id"] for r in restaurants]
    dish_ids = [d["id"] for d in dishes]

    if len(restaurant_ids) != len(set(restaurant_ids)):
        raise ValueError("Duplicate restaurant IDs found.")

    if len(dish_ids) != len(set(dish_ids)):
        raise ValueError("Duplicate dish IDs found.")

    valid_restaurant_ids = set(restaurant_ids)

    for dish in dishes:
        if dish["restaurant_id"] not in valid_restaurant_ids:
            raise ValueError(
                f"Dish {dish['id']} references missing restaurant "
                f"{dish['restaurant_id']}"
            )

        if dish["veg_type"] not in {"veg", "egg", "nonveg"}:
            raise ValueError(
                f"Invalid veg_type for dish {dish['id']}: {dish['veg_type']}"
            )

    print("Dataset validation passed.")


def import_dataset():
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    print(f"Restaurants found: {len(restaurants)}")
    print(f"Dishes found: {len(dishes)}")

    validate_dataset(restaurants, dishes)

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10}
    )

    restaurant_sql = text("""
        INSERT INTO public.restaurants (
            id, name, city, cuisine, description,
            lat, lng, rating, open_hours, is_open, price_band
        )
        VALUES (
            :id, :name, :city, :cuisine, :description,
            :lat, :lng, :rating, :open_hours, :is_open, :price_band
        )
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            city = EXCLUDED.city,
            cuisine = EXCLUDED.cuisine,
            description = EXCLUDED.description,
            lat = EXCLUDED.lat,
            lng = EXCLUDED.lng,
            rating = EXCLUDED.rating,
            open_hours = EXCLUDED.open_hours,
            is_open = EXCLUDED.is_open,
            price_band = EXCLUDED.price_band
    """)

    dish_sql = text("""
        INSERT INTO public.dishes (
            id, restaurant_id, name, veg_type, jain_friendly,
            spice_level, allergens, price, prep_minutes, rating
        )
        VALUES (
            :id, :restaurant_id, :name, :veg_type, :jain_friendly,
            :spice_level, :allergens, :price, :prep_minutes, :rating
        )
        ON CONFLICT (id) DO UPDATE SET
            restaurant_id = EXCLUDED.restaurant_id,
            name = EXCLUDED.name,
            veg_type = EXCLUDED.veg_type,
            jain_friendly = EXCLUDED.jain_friendly,
            spice_level = EXCLUDED.spice_level,
            allergens = EXCLUDED.allergens,
            price = EXCLUDED.price,
            prep_minutes = EXCLUDED.prep_minutes,
            rating = EXCLUDED.rating
    """)

    try:
        # Both imports succeed together or roll back together.
        with engine.begin() as connection:
            connection.execute(restaurant_sql, restaurants)
            print("Restaurants imported successfully.")

            connection.execute(dish_sql, dishes)
            print("Dishes imported successfully.")

            restaurant_count = connection.execute(
                text("SELECT COUNT(*) FROM public.restaurants")
            ).scalar_one()

            dish_count = connection.execute(
                text("SELECT COUNT(*) FROM public.dishes")
            ).scalar_one()

            missing_links = connection.execute(text("""
                SELECT COUNT(*)
                FROM public.dishes d
                LEFT JOIN public.restaurants r
                    ON d.restaurant_id = r.id
                WHERE r.id IS NULL
            """)).scalar_one()

        print("\nDATABASE VERIFICATION")
        print("---------------------")
        print(f"Restaurants in database: {restaurant_count}")
        print(f"Dishes in database: {dish_count}")
        print(f"Dishes with missing restaurants: {missing_links}")

        if restaurant_count != len(restaurants):
            raise RuntimeError("Restaurant count does not match dataset.")

        if dish_count != len(dishes):
            raise RuntimeError("Dish count does not match dataset.")

        if missing_links != 0:
            raise RuntimeError("Some dishes have missing restaurant links.")

        print("\nSUCCESS: Dataset imported and verified!")

    finally:
        engine.dispose()


if __name__ == "__main__":
    import_dataset()
