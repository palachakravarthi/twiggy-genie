from sqlalchemy import text
from app.core.exceptions import AppError
from app.services.guardrails import check_dish

HIGH_VALUE = 2000


def _cart_id(conn, uid) -> str:
    q = text("SELECT id FROM carts WHERE user_id=:u AND status='ACTIVE'")
    row = conn.execute(q, {"u": uid}).first()
    if row:
        return str(row[0])
    conn.execute(text("INSERT INTO carts(user_id) VALUES (:u) ON CONFLICT (user_id) WHERE status='ACTIVE' DO NOTHING"),
                 {"u": uid})
    return str(conn.execute(q, {"u": uid}).scalar_one())


def _touch(conn, cart_id):
    """Bump updated_at on every change. Order confirmations compare against this, so edits invalidate them."""
    conn.execute(text("UPDATE carts SET updated_at=clock_timestamp() WHERE id=:c"), {"c": cart_id})


def view(conn, profile) -> dict:
    cid = _cart_id(conn, profile["user_id"])
    rows = conn.execute(text("""
        SELECT ci.id AS item_id, ci.dish_id, d.name, d.price AS unit_price, ci.quantity,
               d.price * ci.quantity AS subtotal, d.restaurant_id, r.name AS restaurant_name
        FROM cart_items ci
        JOIN dishes d ON d.id = ci.dish_id
        JOIN restaurants r ON r.id = d.restaurant_id
        WHERE ci.cart_id = :c ORDER BY ci.created_at"""), {"c": cid}).mappings().all()
    items = [{"item_id": str(r["item_id"]), "dish_id": r["dish_id"], "name": r["name"],
              "unit_price": float(r["unit_price"]), "quantity": r["quantity"],
              "subtotal": float(r["subtotal"])} for r in rows]
    total = round(sum(i["subtotal"] for i in items), 2)
    budget = float(profile["default_budget"])
    return {
        "cart_id": cid,
        "restaurant_id": rows[0]["restaurant_id"] if rows else None,
        "restaurant_name": rows[0]["restaurant_name"] if rows else None,
        "items": items,
        "total": total,
        "budget": budget,
        "over_budget": total > budget,
        "requires_extra_approval": total > HIGH_VALUE,
    }


def add_item(conn, profile, dish_id: str, quantity: int) -> dict:
    if not 1 <= quantity <= 99:
        raise AppError(422, "invalid_quantity", "Quantity must be between 1 and 99")
    dish = conn.execute(text("""
        SELECT d.id, d.restaurant_id, d.name, d.veg_type, d.jain_friendly, d.allergens, r.is_open
        FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id WHERE d.id = :d"""),
        {"d": dish_id}).mappings().first()
    if not dish:
        raise AppError(404, "dish_not_found", f"Dish {dish_id} not found")
    if not dish["is_open"]:
        raise AppError(409, "restaurant_closed", "This restaurant is closed and cannot take orders")
    reasons = check_dish(profile, dict(dish))
    if reasons:
        raise AppError(422, "guardrail_violation", "This dish is not allowed for your profile", {"reasons": reasons})

    cid = _cart_id(conn, profile["user_id"])
    other = conn.execute(text("""
        SELECT 1 FROM cart_items ci JOIN dishes d ON d.id = ci.dish_id
        WHERE ci.cart_id = :c AND d.restaurant_id <> :r LIMIT 1"""),
        {"c": cid, "r": dish["restaurant_id"]}).first()
    if other:
        raise AppError(409, "different_restaurant",
                       "Cart already has items from another restaurant. Clear the cart first.")

    conn.execute(text("""
        INSERT INTO cart_items(cart_id, dish_id, quantity) VALUES (:c, :d, :q)
        ON CONFLICT (cart_id, dish_id) DO UPDATE
        SET quantity = LEAST(99, cart_items.quantity + EXCLUDED.quantity)"""),
        {"c": cid, "d": dish_id, "q": quantity})
    _touch(conn, cid)
    return view(conn, profile)


def update_item(conn, profile, item_id: str, quantity: int) -> dict:
    if not 1 <= quantity <= 99:
        raise AppError(422, "invalid_quantity", "Quantity must be between 1 and 99")
    row = conn.execute(text("""
        UPDATE cart_items ci SET quantity = :q FROM carts c
        WHERE ci.id = :i AND ci.cart_id = c.id AND c.user_id = :u AND c.status = 'ACTIVE'
        RETURNING c.id"""), {"q": quantity, "i": item_id, "u": profile["user_id"]}).first()
    if not row:
        raise AppError(404, "item_not_found", "Cart item not found")
    _touch(conn, str(row[0]))
    return view(conn, profile)


def remove_item(conn, profile, item_id: str) -> dict:
    row = conn.execute(text("""
        DELETE FROM cart_items ci USING carts c
        WHERE ci.id = :i AND ci.cart_id = c.id AND c.user_id = :u AND c.status = 'ACTIVE'
        RETURNING c.id"""), {"i": item_id, "u": profile["user_id"]}).first()
    if not row:
        raise AppError(404, "item_not_found", "Cart item not found")
    _touch(conn, str(row[0]))
    return view(conn, profile)


def clear(conn, profile) -> dict:
    cid = _cart_id(conn, profile["user_id"])
    conn.execute(text("DELETE FROM cart_items WHERE cart_id = :c"), {"c": cid})
    _touch(conn, cid)
    return view(conn, profile)
def set_dish_quantity(conn, profile, dish_id: str, quantity: int) -> dict:
    """Set an absolute quantity for a dish. 0 removes it."""
    if not 0 <= quantity <= 99:
        raise AppError(422, "invalid_quantity", "Quantity must be between 0 and 99")
    cid = _cart_id(conn, profile["user_id"])
    row = conn.execute(text("SELECT id FROM cart_items WHERE cart_id=:c AND dish_id=:d"),
                       {"c": cid, "d": dish_id}).first()
    if quantity == 0:
        return remove_item(conn, profile, str(row[0])) if row else view(conn, profile)
    if row:
        return update_item(conn, profile, str(row[0]), quantity)
    return add_item(conn, profile, dish_id, quantity)