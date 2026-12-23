from fastapi import APIRouter, Depends
from sqlalchemy import text
from app.core.database import get_conn
from app.core.dependencies import get_profile
from app.schemas.auth import EvalProfile, SignupIn, LoginIn, ProfileUpdate
from app.services import auth_service as svc
from app.services.guardrails import norm_allergens

router = APIRouter(prefix="/api")

@router.post("/eval/token")
def eval_token(body: EvalProfile, conn=Depends(get_conn)):
    return {"token": svc.create_eval_user(conn, body)}

@router.post("/auth/signup", status_code=201)
def signup(body: SignupIn, conn=Depends(get_conn)):
    uid = svc.public_signup(body.email, body.password)
    svc.create_profile(conn, uid, diet=body.diet, allergens=body.allergens, city=body.city,
                       budget=body.budget, full_name=body.full_name, address=body.delivery_address)
    return {"token": svc.password_login(body.email, body.password), "user_id": uid}

@router.post("/auth/login")
def login(body: LoginIn):
    return {"token": svc.password_login(body.email, body.password)}

@router.get("/auth/me")
def me(profile=Depends(get_profile)):
    return profile

@router.put("/auth/profile")
def update_profile(body: ProfileUpdate, profile=Depends(get_profile), conn=Depends(get_conn)):
    data = body.model_dump(exclude_none=True)
    if "allergens" in data:
        data["allergens"] = norm_allergens(data["allergens"])
    if "city" in data:
        data["city"] = svc.norm_city(data["city"])
    if "city" in data and "delivery_address" not in data \
            and profile.get("delivery_address") == f"Home address, {profile['city']}":
        data["delivery_address"] = f"Home address, {data['city']}"
    if data:
        sets = ", ".join(f"{k}=:{k}" for k in data)   # keys come from the Pydantic model, never from the client
        conn.execute(text(f"UPDATE profiles SET {sets}, updated_at=now() WHERE user_id=:uid"),
                     {**data, "uid": profile["user_id"]})
    row = conn.execute(text("SELECT * FROM profiles WHERE user_id=:u"), {"u": profile["user_id"]}).mappings().one()
    return {**row, "user_id": str(row["user_id"])}