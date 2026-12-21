from uuid import UUID
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from app.core.database import get_conn
from app.core.dependencies import get_profile
from app.services import cart_service as svc

router = APIRouter(prefix="/api")


class AddItem(BaseModel):
    dish_id: str = Field(min_length=1, max_length=20)
    quantity: int = Field(default=1, ge=1, le=99)


class Qty(BaseModel):
    quantity: int = Field(ge=1, le=99)


@router.post("/cart/items")
def add(body: AddItem, profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.add_item(conn, profile, body.dish_id, body.quantity)


@router.get("/cart")
def get_cart(profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.view(conn, profile)


@router.patch("/cart/items/{item_id}")
def patch(item_id: UUID, body: Qty, profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.update_item(conn, profile, str(item_id), body.quantity)


@router.delete("/cart/items/{item_id}")
def delete_item(item_id: UUID, profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.remove_item(conn, profile, str(item_id))


@router.delete("/cart")
def clear_cart(profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.clear(conn, profile)