from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.core.database import get_conn
from app.core.dependencies import get_profile
from app.services import order_service as svc

router = APIRouter(prefix="/api")


class PlaceIn(BaseModel):
    confirmation_id: str
    approve_high_value: bool = False


@router.post("/orders/preview")
def preview(profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.preview(conn, profile)


@router.post("/orders/place")
def place(body: PlaceIn, profile=Depends(get_profile), conn=Depends(get_conn)):
    return svc.place(conn, profile, body.confirmation_id, body.approve_high_value)