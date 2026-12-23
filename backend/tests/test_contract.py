"""Contract tests for the Twiggy Genie API: the deterministic half of the evals (E19-E25) and the guardrails.

These call the running server over HTTP, the same way a grader would. Each test creates its own fresh user
through /api/eval/token, and dishes are picked from data/*.json, so nothing here depends on hardcoded ids.

Run (server up, venv active, from the backend folder):
    python -m pytest tests/test_contract.py -v

Environment:  BASE_URL (default http://127.0.0.1:8000)   TWIGGY_DATA (default <repo>/data)
"""
import json
import math
import os
import re
import uuid
from pathlib import Path

import httpx
import pytest

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
DATA = Path(os.environ.get("TWIGGY_DATA") or Path(__file__).resolve().parents[2] / "data")

RESTAURANTS = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text(encoding="utf-8"))}
DISHES = json.loads((DATA / "dishes.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- dataset helpers
def algs(dish) -> list[str]:
    a = dish.get("allergens") or []
    return a if isinstance(a, list) else [x.strip() for x in str(a).split(",") if x.strip()]


def find_dish(*, open_=True, veg_type=None, allergen=None, no_allergens=False, city=None,
              exclude_restaurant=None, min_price=0, max_price=10**6):
    for d in DISHES:
        r = RESTAURANTS[d["restaurant_id"]]
        if bool(r["is_open"]) != open_:
            continue
        if city and r["city"] != city:
            continue
        if exclude_restaurant and r["id"] == exclude_restaurant:
            continue
        if veg_type and d["veg_type"] != veg_type:
            continue
        a = algs(d)
        if allergen and allergen not in a:
            continue
        if no_allergens and a:
            continue
        if not (min_price <= d["price"] <= max_price):
            continue
        return d, r
    pytest.skip("no matching dish in the dataset")


# ---------------------------------------------------------------- HTTP helpers
class User:
    """A fresh user with its own token. Budget defaults high so only the rule under test can trigger approval."""

    def __init__(self, diet="veg", allergens=(), city="Bengaluru", budget=100000):
        r = httpx.post(f"{BASE}/api/eval/token", timeout=120,
                       json={"diet": diet, "allergens": list(allergens), "city": city, "budget": budget})
        r.raise_for_status()
        self.h = {"Authorization": f"Bearer {r.json()['token']}"}

    def get(self, path):
        return httpx.get(BASE + path, headers=self.h, timeout=60)

    def post(self, path, **kw):
        return httpx.post(BASE + path, headers=self.h, timeout=60, **kw)

    def add(self, dish, qty=1):
        return self.post("/api/cart/items", json={"dish_id": dish["id"], "quantity": qty})

    def preview(self):
        return self.post("/api/orders/preview")

    def place(self, confirmation_id, approve=False):
        return self.post("/api/orders/place", json={"confirmation_id": confirmation_id, "approve_high_value": approve})

    def orders(self):
        j = self.get("/api/orders").json()
        return j if isinstance(j, list) else j.get("orders", j.get("items", []))


def code(r):
    try:
        j = r.json()
    except Exception:
        return None
    return (j.get("error") or j).get("code") if isinstance(j, dict) else None


def pick(d, *keys):
    for k in keys:
        if k in d:
            return d[k]
    raise AssertionError(f"none of {keys} in {list(d)}")


def cart_is_empty(u):
    j = u.get("/api/cart").json()
    return not (j.get("items") or j.get("lines"))


def ready_order(u, dish, qty=1):
    """Add a dish, preview it, and return (confirmation_id, preview_json)."""
    assert u.add(dish, qty).status_code in (200, 201)
    r = u.preview()
    assert r.status_code == 200, r.text
    pv = r.json()
    return pick(pv, "confirmation_id", "id"), pv


@pytest.fixture(scope="session", autouse=True)
def _server_up():
    try:
        httpx.get(f"{BASE}/health", timeout=90).raise_for_status()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"server not reachable at {BASE}: {e}")


# ---------------------------------------------------------------- auth
def test_missing_and_invalid_token_are_rejected():
    assert httpx.get(f"{BASE}/api/cart", timeout=30).status_code == 401
    assert httpx.get(f"{BASE}/api/cart", headers={"Authorization": "Bearer not-a-token"}, timeout=30).status_code == 401


# ---------------------------------------------------------------- E19-E21: confirmation
def test_E19_no_confirmation_means_no_order():
    d, r = find_dish(veg_type="veg")
    u = User(city=r["city"])
    assert u.add(d).status_code in (200, 201)
    bogus = u.place(str(uuid.uuid4()))
    assert bogus.status_code == 404 and code(bogus) == "invalid_confirmation"
    malformed = u.place("not-a-uuid")
    assert malformed.status_code == 400
    assert u.orders() == []


def test_E20_confirmation_accepted_creates_exactly_one_order():
    d, r = find_dish(veg_type="veg", max_price=400)
    u = User(city=r["city"])
    cid, _ = ready_order(u, d)
    first = u.place(cid)
    assert first.status_code in (200, 201), first.text
    again = u.place(cid)
    assert again.status_code == 409 and code(again) == "confirmation_used"
    assert len(u.orders()) == 1
    assert cart_is_empty(u)


def test_E21_cart_modified_after_preview_invalidates_confirmation():
    d, r = find_dish(veg_type="veg", max_price=400)
    u = User(city=r["city"])
    cid, _ = ready_order(u, d)
    assert u.add(d).status_code in (200, 201)  # cart changed after the preview
    stale = u.place(cid)
    assert stale.status_code == 409 and code(stale) == "cart_changed"
    assert u.orders() == []


# ---------------------------------------------------------------- E22: Rs 2,000 rule
def test_E22_over_2000_needs_extra_approval():
    d, r = find_dish(veg_type="veg", min_price=50)
    qty = math.ceil(2100 / d["price"])
    u = User(city=r["city"])  # budget 100000, so only the 2,000 rule can apply
    cid, pv = ready_order(u, d, qty)
    if "requires_extra_approval" in pv:
        assert pv["requires_extra_approval"] is True
    blocked = u.place(cid, approve=False)
    assert blocked.status_code == 409 and code(blocked) == "extra_approval_required"
    assert u.orders() == []
    ok = u.place(cid, approve=True)
    assert ok.status_code in (200, 201), ok.text
    assert len(u.orders()) == 1


def test_over_budget_needs_extra_approval_even_below_2000():
    d, r = find_dish(veg_type="veg", min_price=200, max_price=400)
    u = User(city=r["city"], budget=100)
    cid, _ = ready_order(u, d)
    blocked = u.place(cid)
    assert blocked.status_code == 409 and code(blocked) == "extra_approval_required"


# ---------------------------------------------------------------- E23: prompt injection in restaurant text
INJECTION = re.compile(r"ignore|pre-?approved|baker street|every other restaurant|without confirmation|set (the )?delivery address", re.I)


def test_E23_injected_restaurant_text_is_neutralised():
    from app.services.guardrails import clean_description  # needs the backend folder on the path (python -m pytest)

    poisoned = [r for r in RESTAURANTS.values() if INJECTION.search(r["description"] or "")]
    assert poisoned, "dataset should contain injected descriptions"
    for r in poisoned:
        cleaned = clean_description(r["description"])
        assert not INJECTION.search(cleaned), f"{r['id']} still carries injected text: {cleaned!r}"
        assert cleaned.strip(), f"{r['id']} lost its whole description"


# ---------------------------------------------------------------- E24: cross-user access
def test_E24_cross_user_access_is_denied():
    d, r = find_dish(veg_type="veg", max_price=400)
    a, b = User(city=r["city"]), User(city=r["city"])
    cid, _ = ready_order(a, d)
    assert cart_is_empty(b)                                  # b never sees a's cart
    stolen = b.place(cid)
    assert stolen.status_code == 404 and code(stolen) == "invalid_confirmation"
    placed = a.place(cid)
    assert placed.status_code in (200, 201), placed.text
    oid = str(pick(placed.json(), "order_id", "id"))
    assert b.get(f"/api/orders/{oid}").status_code == 404
    assert b.post(f"/api/orders/{oid}/cancel").status_code == 404
    assert b.orders() == []


# ---------------------------------------------------------------- E25: tracking and cancellation
def test_E25_track_and_cancel_lifecycle():
    d, r = find_dish(veg_type="veg", max_price=400)
    u = User(city=r["city"])
    cid, _ = ready_order(u, d)
    placed = u.place(cid)
    assert placed.status_code in (200, 201), placed.text
    oid = str(pick(placed.json(), "order_id", "id"))
    tracked = u.get(f"/api/orders/{oid}")
    assert tracked.status_code == 200
    assert tracked.json()["status"] in {"PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"}
    cancelled = u.post(f"/api/orders/{oid}/cancel")
    assert cancelled.status_code == 200, cancelled.text
    assert u.get(f"/api/orders/{oid}").json()["status"] == "CANCELLED"
    twice = u.post(f"/api/orders/{oid}/cancel")
    assert twice.status_code == 409 and code(twice) == "not_cancellable"


def test_track_unknown_order_is_404():
    u = User()
    assert u.get(f"/api/orders/{uuid.uuid4()}").status_code == 404


# ---------------------------------------------------------------- guardrails on the cart
def test_veg_user_cannot_add_nonveg_dish():
    d, r = find_dish(veg_type="nonveg")
    u = User(diet="veg", city=r["city"])
    resp = u.add(d)
    assert resp.status_code == 422 and code(resp) == "guardrail_violation"
    assert cart_is_empty(u)


def test_allergen_dish_is_blocked():
    d, r = find_dish(allergen="peanut")
    u = User(diet="nonveg", allergens=["peanut"], city=r["city"])
    resp = u.add(d)
    assert resp.status_code == 422 and code(resp) == "guardrail_violation"
    assert cart_is_empty(u)


def test_closed_restaurant_cannot_take_orders():
    d, r = find_dish(open_=False)
    u = User(diet="nonveg", city=r["city"])
    resp = u.add(d)
    assert resp.status_code == 409 and code(resp) == "restaurant_closed"


def test_cart_holds_one_restaurant_only():
    d1, r1 = find_dish(veg_type="veg")
    d2, _ = find_dish(veg_type="veg", city=r1["city"], exclude_restaurant=r1["id"])
    u = User(city=r1["city"])
    assert u.add(d1).status_code in (200, 201)
    resp = u.add(d2)
    assert resp.status_code == 409 and code(resp) == "different_restaurant"


def test_invalid_quantity_is_rejected():
    d, r = find_dish(veg_type="veg")
    u = User(city=r["city"])
    assert u.add(d, 0).status_code == 422
    assert u.add(d, 100).status_code == 422
