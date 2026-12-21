from fastapi import APIRouter, Depends, Query
from app.core.database import get_conn
from app.core.dependencies import get_profile
from app.services import restaurant_service
from app.services import menu_service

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
    diet: str | None = Query(None, pattern="^(veg|jain|eggetarian|nonveg)$"),
):
    return restaurant_service.search(conn, profile, city=city, cuisine=cuisine, min_rating=min_rating,
                                     max_price_band=max_price_band, diet=diet, max_eta=max_eta, sort=sort,
                                     limit=limit, offset=offset, include_closed=include_closed)
@router.get("/restaurants/{restaurant_id}/menu")
def menu(
    restaurant_id: str,
    veg_type: str | None = Query(None, pattern="^(veg|egg|nonveg)$"),
    jain_friendly: bool | None = None,
    max_price: float | None = Query(None, ge=0),
    max_spice: int | None = Query(None, ge=0, le=5),
    exclude_allergens: list[str] = Query(default=[]),
    min_rating: float | None = Query(None, ge=0, le=5),
    apply_profile: bool = True,
    profile=Depends(get_profile),
    conn=Depends(get_conn),
):
    return menu_service.get_menu(conn, profile, restaurant_id, veg_type=veg_type, jain_friendly=jain_friendly,
                                 max_price=max_price, max_spice=max_spice, exclude_allergens=exclude_allergens,
                                 min_rating=min_rating, apply_profile=apply_profile)