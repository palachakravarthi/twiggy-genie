from fastapi import APIRouter, Depends, Query
from app.core.database import get_conn
from app.core.dependencies import get_profile
from app.services import restaurant_service

router = APIRouter(prefix="/api")

@router.get("/restaurants")
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = Query(None, ge=0, le=5),
    max_price_band: int | None = Query(None, ge=1, le=5),
    max_eta: int | None = Query(None, ge=1),
    sort: str = Query("rating", pattern="^(rating|eta|price)$"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    include_closed: bool = False,
    profile=Depends(get_profile),
    conn=Depends(get_conn),
):
    return restaurant_service.search(conn, profile, city=city, cuisine=cuisine, min_rating=min_rating,
                                     max_price_band=max_price_band, max_eta=max_eta, sort=sort,
                                     limit=limit, offset=offset, include_closed=include_closed)