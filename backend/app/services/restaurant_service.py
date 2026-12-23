from sqlalchemy import text
from app.services.eta_service import eta_minutes
from app.services.guardrails import check_dish, clean_description

def search(conn, profile, *, city=None, cuisine=None, diet=None, min_rating=None, max_price_band=None,
           max_eta=None, sort="rating", limit=20, offset=0, query=None, dish=None, max_dish_price=None, include_closed=False):
    where, p = ["lower(r.city)=lower(:city)"], {"city": city or profile["city"]}
    if cuisine:
        where.append("lower(r.cuisine)=lower(:cuisine)"); p["cuisine"] = cuisine
    if query:
        where.append("r.name ILIKE :q"); p["q"] = f"%{query.strip()}%"
    if min_rating is not None:
        where.append("r.rating>=:minr"); p["minr"] = min_rating
    if max_price_band is not None:
        where.append("r.price_band<=:band"); p["band"] = max_price_band
    if not include_closed:
        where.append("r.is_open")

    rows = conn.execute(text(f"""
        SELECT r.id, r.name, r.city, r.cuisine, r.description, r.lat, r.lng, r.rating, r.is_open, r.price_band,
               (SELECT AVG(prep_minutes) FROM dishes d WHERE d.restaurant_id = r.id) AS avg_prep
        FROM restaurants r WHERE {' AND '.join(where)}"""), p).mappings().all()

    ids = [r["id"] for r in rows]
    dishes = conn.execute(
        text("SELECT id, restaurant_id, name, price, veg_type, jain_friendly, allergens FROM dishes WHERE restaurant_id = ANY(:ids)"),
        {"ids": ids}).mappings().all() if ids else []
    view_profile = {**profile, "diet": diet} if diet else profile   # only changes which restaurants are listed
    needle = dish.strip().lower() if dish else None
    filtered = bool(needle) or max_dish_price is not None
    suitable: dict[str, int] = {}          # dishes that are safe for THIS user (and match the filters), per restaurant
    matches: dict[str, list] = {}
    for d in dishes:
        if needle and needle not in d["name"].lower():
            continue
        if max_dish_price is not None and float(d["price"]) > max_dish_price:
            continue
        if not check_dish(view_profile, dict(d)):
            rid = d["restaurant_id"]
            suitable[rid] = suitable.get(rid, 0) + 1
            if len(matches.setdefault(rid, [])) < 3:
                matches[rid].append({"dish_id": d["id"], "name": d["name"], "price": float(d["price"])})
    out = []
    for r in rows:
        eta = eta_minutes(float(r["avg_prep"] or 20), profile["city"], r["lat"], r["lng"])
        if max_eta is not None and eta > max_eta:
            continue
        if suitable.get(r["id"], 0) == 0:
            continue                       # nothing safe for this user here
        out.append({
            "id": r["id"], "name": r["name"], "city": r["city"], "cuisine": r["cuisine"],
            "rating": float(r["rating"]), "is_open": r["is_open"], "orderable": r["is_open"],
            "price_band": r["price_band"], "eta_minutes": eta, "suitable_dishes": suitable[r["id"]],
            **({"matching_dishes": matches[r["id"]]} if filtered else {}),
            "description": clean_description(r["description"]),
        })

    keys = {"rating": lambda x: -x["rating"], "eta": lambda x: x["eta_minutes"], "price": lambda x: x["price_band"]}
    out.sort(key=keys.get(sort, keys["rating"]))
    return {"total": len(out), "restaurants": out[offset: offset + limit]}