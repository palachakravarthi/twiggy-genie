import json
import uuid
from sqlalchemy import text
from app.core.exceptions import AppError
from app.services import cart_service
from app.services.eta_service import eta_minutes
from app.services.guardrails import check_dish

CONFIRM_TTL_MIN = 5
HIGH_VALUE = cart_service.HIGH_VALUE   # 2000


def _lines(conn, cart_id):
    return conn.execute(text("""
        SELECT ci.dish_id, ci.quantity, d.name, d.price, d.veg_type, d.jain_friendly, d.allergens,
               d.prep_minutes, d.restaurant_id, r.name AS restaurant_name, r.is_open, r.lat, r.lng
        FROM cart_items ci
        JOIN dishes d ON d.id = ci.dish_id
        JOIN restaurants r ON r.id = d.restaurant_id
        WHERE ci.cart_id = :c ORDER BY ci.dish_id"""), {"c": cart_id}).mappings().all()


def _validate(profile, lines):
    """Re-run every rule against the CURRENT database state. Used by both preview and place."""
    if not lines:
        raise AppError(409, "empty_cart", "Your cart is empty")
    if len({l["restaurant_id"] for l in lines}) > 1:
        raise AppError(409, "mixed_restaurants", "Cart has items from more than one restaurant")
    if not lines[0]["is_open"]:
        raise AppError(409, "restaurant_closed", "This restaurant is closed and cannot take orders")
    for l in lines:
        reasons = check_dish(profile, dict(l))
        if reasons:
            raise AppError(422, "guardrail_violation",
                           f"{l['name']} ({l['dish_id']}) is not allowed for your profile",
                           {"dish_id": l["dish_id"], "reasons": reasons})
    total = float(sum(l["price"] * l["quantity"] for l in lines))
    budget = float(profile["default_budget"])
    reasons = []
    if total > HIGH_VALUE:
        reasons.append(f"total exceeds Rs {HIGH_VALUE}")
    if total > budget:
        reasons.append(f"total exceeds your budget of Rs {budget:.0f}")
    return total, reasons


def _snapshot(lines, total):
    return {
        "restaurant_id": lines[0]["restaurant_id"],
        "total": total,
        "items": [{"dish_id": l["dish_id"], "name": l["name"], "unit_price": float(l["price"]),
                   "quantity": l["quantity"]} for l in lines],
    }


def _eta(profile, lines):
    l = lines[0]
    return eta_minutes(max(x["prep_minutes"] for x in lines), profile["city"], l["lat"], l["lng"])


def preview(conn, profile) -> dict:
    cart_id = cart_service._cart_id(conn, profile["user_id"])
    lines = _lines(conn, cart_id)
    total, reasons = _validate(profile, lines)
    cart_updated = conn.execute(text("SELECT updated_at FROM carts WHERE id=:c"), {"c": cart_id}).scalar_one()
    snap = _snapshot(lines, total)
    eta = _eta(profile, lines)
    row = conn.execute(text("""
        INSERT INTO confirmations(user_id, cart_id, cart_updated_at, snapshot, expires_at)
        VALUES (:u, :c, :cu, CAST(:s AS jsonb), now() + make_interval(mins => :ttl))
        RETURNING id, expires_at"""),
        {"u": profile["user_id"], "c": cart_id, "cu": cart_updated, "s": json.dumps(snap), "ttl": CONFIRM_TTL_MIN}).one()
    return {
        "confirmation_id": str(row[0]),
        "expires_at": row[1].isoformat(),
        "restaurant": {"id": lines[0]["restaurant_id"], "name": lines[0]["restaurant_name"]},
        "items": [{"dish_id": i["dish_id"], "name": i["name"], "quantity": i["quantity"],
                   "unit_price": i["unit_price"], "subtotal": round(i["unit_price"] * i["quantity"], 2)}
                  for i in snap["items"]],
        "total": total,
        "estimated_delivery_minutes": eta,
        "delivery_address": profile["delivery_address"],
        "requires_extra_approval": bool(reasons),
        "approval_reasons": reasons,
    }


def place(conn, profile, confirmation_id: str, approve_high_value: bool = False) -> dict:
    # 1. The id must be a UUID. An LLM-invented string dies here.
    try:
        conf_id = str(uuid.UUID(str(confirmation_id)))
    except (ValueError, TypeError):
        raise AppError(400, "invalid_confirmation", "confirmation_id is not valid. Call preview_order first.")

    # 2. Lock the row. Filtering by user_id means another user's id looks exactly like a nonexistent one.
    conf = conn.execute(text("""
        SELECT id, cart_id, cart_updated_at, snapshot, used_at, (expires_at < now()) AS expired
        FROM confirmations WHERE id = :c AND user_id = :u FOR UPDATE"""),
        {"c": conf_id, "u": profile["user_id"]}).mappings().first()
    if not conf:
        raise AppError(404, "invalid_confirmation", "Unknown confirmation_id. Call preview_order first.")
    if conf["used_at"] is not None:
        raise AppError(409, "confirmation_used", "This confirmation was already used")
    if conf["expired"]:
        raise AppError(410, "confirmation_expired", "Confirmation expired. Call preview_order again.")

    # 3. The cart must be exactly as it was at preview time.
    cart = conn.execute(text("SELECT status, updated_at FROM carts WHERE id=:c AND user_id=:u FOR UPDATE"),
                        {"c": conf["cart_id"], "u": profile["user_id"]}).mappings().first()
    if not cart or cart["status"] != "ACTIVE" or cart["updated_at"] != conf["cart_updated_at"]:
        raise AppError(409, "cart_changed", "Your cart changed after the preview. Call preview_order again.")

    # 4. Re-validate everything against live data, and compare with the stored snapshot.
    lines = _lines(conn, conf["cart_id"])
    total, reasons = _validate(profile, lines)
    snap = conf["snapshot"]
    now_snap = _snapshot(lines, total)
    if snap["items"] != now_snap["items"] or snap["total"] != total:
        raise AppError(409, "cart_changed", "Prices or items changed after the preview. Call preview_order again.")
    if reasons and not approve_high_value:
        raise AppError(409, "extra_approval_required",
                       "This order needs explicit approval from the user before it can be placed",
                       {"total": total, "reasons": reasons})

    # 5. Create the order, then consume the confirmation. All in one transaction.
    eta = _eta(profile, lines)
    oid = str(conn.execute(text("""
        INSERT INTO orders(user_id, restaurant_id, status, total_amount, delivery_address, estimated_delivery_minutes)
        VALUES (:u, :r, 'PLACED', :t, :a, :e) RETURNING id"""),
        {"u": profile["user_id"], "r": lines[0]["restaurant_id"], "t": total,
         "a": profile["delivery_address"], "e": eta}).scalar_one())
    for l in lines:
        conn.execute(text("""
            INSERT INTO order_items(order_id, dish_id, dish_name, unit_price, quantity, subtotal)
            VALUES (:o, :d, :n, :p, :q, :s)"""),
            {"o": oid, "d": l["dish_id"], "n": l["name"], "p": l["price"], "q": l["quantity"],
             "s": l["price"] * l["quantity"]})
    conn.execute(text("INSERT INTO order_status_history(order_id, status) VALUES (:o, 'PLACED')"), {"o": oid})
    used = conn.execute(text("UPDATE confirmations SET used_at = clock_timestamp() WHERE id=:c AND used_at IS NULL"),
                        {"c": conf_id})
    if used.rowcount != 1:
        raise AppError(409, "confirmation_used", "This confirmation was already used")
    conn.execute(text("UPDATE carts SET status='CHECKED_OUT', updated_at=clock_timestamp() WHERE id=:c"),
                 {"c": conf["cart_id"]})

    return {"order_id": oid, "status": "PLACED", "restaurant_id": lines[0]["restaurant_id"],
            "restaurant_name": lines[0]["restaurant_name"], "total": total,
            "estimated_delivery_minutes": eta, "delivery_address": profile["delivery_address"],
            "items": [{"dish_id": l["dish_id"], "name": l["name"], "quantity": l["quantity"],
                       "unit_price": float(l["price"])} for l in lines]}