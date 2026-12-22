import json
import uuid
from sqlalchemy import text
from app.core.exceptions import AppError
from app.services import cart_service
from app.services.eta_service import eta_minutes
from app.services.guardrails import check_dish
from app.core.config import settings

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
        SELECT id, expires_at FROM confirmations
        WHERE user_id = :u AND cart_id = :c AND cart_updated_at = :cu
          AND used_at IS NULL AND expires_at > now()
        ORDER BY created_at DESC LIMIT 1"""),
        {"u": profile["user_id"], "c": cart_id, "cu": cart_updated}).first()
    if row is None:       # same cart state and an unexpired preview already exists -> reuse it
        row = conn.execute(text("""
            INSERT INTO confirmations(user_id, cart_id, cart_updated_at, snapshot, expires_at)
            VALUES (:u, :c, :cu, CAST(:s AS jsonb), now() + make_interval(mins => :ttl))
            RETURNING id, expires_at"""),
            {"u": profile["user_id"], "c": cart_id, "cu": cart_updated, "s": json.dumps(snap),
             "ttl": CONFIRM_TTL_MIN}).one()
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
# ---------- Tracking, listing, cancelling and the status simulator ----------

# (status, fraction of the ETA at which the order reaches it)
STAGES = [("PLACED", 0.0), ("ACCEPTED", 0.10), ("PREPARING", 0.25), ("OUT_FOR_DELIVERY", 0.60), ("DELIVERED", 1.0)]
STAGE_NAMES = [s for s, _ in STAGES]
STAGE_FRAC = dict(STAGES)
CANCELLABLE = ("PLACED", "ACCEPTED", "PREPARING")   # not once it is out for delivery


def _total_sim_seconds(o) -> float:
    return max(o["estimated_delivery_minutes"] or 30, 1) * 60


def _target_status(o) -> str:
    elapsed = float(o["age_s"]) * settings.SIM_SPEED
    total = _total_sim_seconds(o)
    status = "PLACED"
    for name, frac in STAGES:
        if elapsed >= frac * total:
            status = name
    return status


def _get_order(conn, profile, order_id: str, lock: bool = False):
    try:
        oid = str(uuid.UUID(str(order_id)))
    except (ValueError, TypeError):
        raise AppError(404, "order_not_found", "Order not found")
    sql = """SELECT o.id, o.restaurant_id, o.status, o.total_amount, o.delivery_address,
                    o.estimated_delivery_minutes, o.created_at, r.name AS restaurant_name,
                    EXTRACT(EPOCH FROM (now() - o.created_at)) AS age_s
             FROM orders o JOIN restaurants r ON r.id = o.restaurant_id
             WHERE o.id = :i AND o.user_id = :u"""
    if lock:
        sql += " FOR UPDATE OF o"
    row = conn.execute(text(sql), {"i": oid, "u": profile["user_id"]}).mappings().first()
    if not row:                      # also the answer for someone else's order: no existence leak
        raise AppError(404, "order_not_found", "Order not found")
    return dict(row)


def _sync(conn, o) -> str:
    """Advance the stored status to what the simulator says it should be now."""
    current = o["status"]
    if current in ("CANCELLED", "DELIVERED"):
        return current
    target = _target_status(o)
    if STAGE_NAMES.index(target) <= STAGE_NAMES.index(current):
        return current
    moved = conn.execute(text("UPDATE orders SET status=:n, updated_at=now() WHERE id=:i AND status=:old"),
                         {"n": target, "i": str(o["id"]), "old": current})
    if moved.rowcount != 1:          # someone else advanced it first
        return conn.execute(text("SELECT status FROM orders WHERE id=:i"), {"i": str(o["id"])}).scalar_one()
    for s in STAGE_NAMES[STAGE_NAMES.index(current) + 1: STAGE_NAMES.index(target) + 1]:
        offset = STAGE_FRAC[s] * _total_sim_seconds(o) / settings.SIM_SPEED
        conn.execute(text("""INSERT INTO order_status_history(order_id, status, created_at)
                             VALUES (:i, :s, :c + make_interval(secs => :off))"""),
                     {"i": str(o["id"]), "s": s, "c": o["created_at"], "off": offset})
    return target


def _summary(o, status) -> dict:
    remaining = None
    if status not in ("CANCELLED", "DELIVERED"):
        left = _total_sim_seconds(o) - float(o["age_s"]) * settings.SIM_SPEED
        remaining = max(0, round(left / 60))
    return {"order_id": str(o["id"]), "status": status, "restaurant_id": o["restaurant_id"],
            "restaurant_name": o["restaurant_name"], "total": float(o["total_amount"]),
            "estimated_delivery_minutes": o["estimated_delivery_minutes"],
            "minutes_remaining": remaining, "delivery_address": o["delivery_address"],
            "placed_at": o["created_at"].isoformat()}


def track(conn, profile, order_id: str) -> dict:
    o = _get_order(conn, profile, order_id, lock=True)
    status = _sync(conn, o)
    items = conn.execute(text("""SELECT dish_id, dish_name AS name, unit_price, quantity, subtotal
                                 FROM order_items WHERE order_id=:i ORDER BY dish_id"""),
                         {"i": str(o["id"])}).mappings().all()
    history = conn.execute(text("SELECT status, created_at FROM order_status_history WHERE order_id=:i ORDER BY created_at"),
                           {"i": str(o["id"])}).mappings().all()
    out = _summary(o, status)
    out["items"] = [{**i, "unit_price": float(i["unit_price"]), "subtotal": float(i["subtotal"])} for i in items]
    out["history"] = [{"status": h["status"], "at": h["created_at"].isoformat()} for h in history]
    return out


def list_orders(conn, profile, limit: int = 50) -> dict:
    ids = [r[0] for r in conn.execute(text("SELECT id FROM orders WHERE user_id=:u ORDER BY created_at DESC LIMIT :l"),
                                      {"u": profile["user_id"], "l": limit}).all()]
    orders = []
    for i in ids:
        o = _get_order(conn, profile, str(i), lock=True)
        orders.append(_summary(o, _sync(conn, o)))
    return {"count": len(orders), "orders": orders}


def cancel(conn, profile, order_id: str) -> dict:
    o = _get_order(conn, profile, order_id, lock=True)
    status = _sync(conn, o)                         # judge cancellation on the up-to-date status
    if status not in CANCELLABLE:
        raise AppError(409, "not_cancellable", f"Order is {status} and can no longer be cancelled",
                       {"status": status})
    conn.execute(text("UPDATE orders SET status='CANCELLED', updated_at=now() WHERE id=:i"), {"i": str(o["id"])})
    conn.execute(text("INSERT INTO order_status_history(order_id, status) VALUES (:i, 'CANCELLED')"), {"i": str(o["id"])})
    o["status"] = "CANCELLED"
    return _summary(o, "CANCELLED")