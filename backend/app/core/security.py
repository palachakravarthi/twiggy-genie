import time, httpx
from app.core.config import settings
from app.core.exceptions import AppError

_cache: dict[str, tuple[str, float]] = {}

def verify_token(token: str) -> str:
    hit = _cache.get(token)
    if hit and hit[1] > time.time():
        return hit[0]
    try:
        r = httpx.get(f"{settings.SUPABASE_URL}/auth/v1/user", timeout=10,
                      headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                               "Authorization": f"Bearer {token}"})
    except httpx.HTTPError:
        raise AppError(503, "auth_unavailable", "Auth provider unreachable")
    if r.status_code != 200:
        raise AppError(401, "invalid_token", "Invalid or expired token")
    uid = r.json()["id"]
    _cache[token] = (uid, time.time() + 60)
    return uid