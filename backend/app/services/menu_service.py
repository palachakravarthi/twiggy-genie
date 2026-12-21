from sqlalchemy import text
from app.core.exceptions import AppError
from app.services.guardrails import check_dish, norm_allergens, clean_description

def get_menu(conn, profile, restaurant_id, *, veg_type=None, jain_friendly=None, max_price=None,
             max_spice=None, exclude_allergens=None, min_rating=None, apply_profile=True):
    r = conn.execute(text("SELECT id, name, is_open, description FROM restaurants WHERE id=:i"),
                     {"i": restaurant_id}).mappings().first()
    if not r:
        raise AppError(404, "restaurant_not_found", f"Restaurant {restaurant_id} not found")

    where, p = ["restaurant_id=:rid"], {"rid": restaurant_id}
    if veg_type:
        where.append("veg_type=:vt"); p["vt"] = veg_type
    if jain_friendly is not None:
        where.append("jain_friendly=:jf"); p["jf"] = jain_friendly
    if max_price is not None:
        where.append("price<=:mp"); p["mp"] = max_price
    if max_spice is not None:
        where.append("spice_level<=:ms"); p["ms"] = max_spice
    if min_rating is not None:
        where.append("rating>=:mr"); p["mr"] = min_rating

    rows = conn.execute(text(f"""
        SELECT id, restaurant_id, name, veg_type, jain_friendly, spice_level, allergens,
               price, prep_minutes, rating
        FROM dishes WHERE {' AND '.join(where)} ORDER BY id"""), p).mappings().all()

    ex = set(norm_allergens(exclude_allergens)) if exclude_allergens else set()
    dishes = []
    for d in rows:
        d = dict(d)
        contains = set(d["allergens"]) | ({"egg"} if d["veg_type"] == "egg" else set())
        if ex & contains:
            continue
        if apply_profile and check_dish(profile, d):
            continue
        d["price"] = float(d["price"])
        d["rating"] = float(d["rating"] or 0)
        dishes.append(d)

    return {
        "restaurant": {"id": r["id"], "name": r["name"], "is_open": r["is_open"], "orderable": r["is_open"],
                       "description": clean_description(r["description"])},
        "count": len(dishes),
        "dishes": dishes,
    }