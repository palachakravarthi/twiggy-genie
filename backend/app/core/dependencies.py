from fastapi import Depends, Header
from sqlalchemy import text
from app.core.database import get_conn
from app.core.exceptions import AppError
from app.core.security import verify_token

def get_user_id(authorization: str | None = Header(None)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "missing_token", "Authorization: Bearer <token> required")
    return verify_token(authorization[7:].strip())

def load_profile(conn, user_id: str) -> dict:
    row = conn.execute(text("SELECT * FROM profiles WHERE user_id=:u"), {"u": user_id}).mappings().first()
    if not row:
        raise AppError(403, "no_profile", "No profile for this user")
    p = dict(row)
    p["user_id"] = str(p["user_id"])
    return p


def get_profile(user_id: str = Depends(get_user_id), conn=Depends(get_conn)) -> dict:
    return load_profile(conn, user_id)