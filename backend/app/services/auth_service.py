import secrets, uuid, httpx
from sqlalchemy import text
from app.core.config import settings
from app.core.exceptions import AppError

CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]

def norm_city(c: str) -> str:
    return next((x for x in CITIES if x.lower() == c.strip().lower()), c.strip())

def _url(p): return f"{settings.SUPABASE_URL}/auth/v1{p}"

def _admin_headers():
    h = {"apikey": settings.SUPABASE_SECRET_KEY}
    if settings.SUPABASE_SECRET_KEY.startswith("eyJ"):      # legacy JWT-style key
        h["Authorization"] = f"Bearer {settings.SUPABASE_SECRET_KEY}"
    return h

def admin_create_user(email: str, password: str) -> str:
    r = httpx.post(_url("/admin/users"), headers=_admin_headers(), timeout=15,
                   json={"email": email, "password": password, "email_confirm": True})
    if r.status_code >= 400:
        raise AppError(502, "auth_provider_error", "Could not create user",
                       {"status": r.status_code, "body": r.text[:300]})
    return r.json()["id"]

def admin_delete_user(uid: str):
    httpx.delete(_url(f"/admin/users/{uid}"), headers=_admin_headers(), timeout=15)

def password_login(email: str, password: str) -> str:
    r = httpx.post(_url("/token?grant_type=password"), headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY},
                   timeout=15, json={"email": email, "password": password})
    if r.status_code != 200:
        raise AppError(401, "invalid_credentials", "Invalid email or password")
    return r.json()["access_token"]

def create_profile(conn, uid, *, diet, allergens, city, budget, full_name=None, address=None):
    conn.execute(text("""INSERT INTO profiles(user_id, full_name, diet, allergens, city, default_budget, delivery_address)
                         VALUES (:u,:n,:d,:a,:c,:b,:addr)"""),
                 {"u": uid, "n": full_name, "d": diet, "a": allergens, "c": city, "b": budget,
                  "addr": address or f"Home address, {city}"})

def create_eval_user(conn, body) -> str:
    email = f"eval-{uuid.uuid4().hex}@twiggy-eval.dev"
    password = secrets.token_urlsafe(24)
    uid = admin_create_user(email, password)
    try:
        create_profile(conn, uid, diet=body.diet, allergens=body.allergens, city=body.city, budget=body.budget)
        token = password_login(email, password)
    except Exception:
        admin_delete_user(uid)
        raise
    return token
def public_signup(email: str, password: str) -> str:
    r = httpx.post(_url("/signup"), headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY}, timeout=15,
                   json={"email": email, "password": password})
    if r.status_code >= 400:
        raise AppError(400, "signup_failed", "Signup failed (email already used or password too weak)")
    data = r.json()
    uid = (data.get("user") or data).get("id")
    if not uid:
        raise AppError(502, "auth_provider_error", "Unexpected signup response")
    return uid