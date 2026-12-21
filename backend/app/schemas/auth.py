from typing import Literal
from pydantic import BaseModel, Field, field_validator
from app.services.guardrails import norm_allergens
from app.services.auth_service import norm_city

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

class EvalProfile(BaseModel):
    diet: Diet
    allergens: list[str] = []
    city: str = Field(min_length=2, max_length=60)
    budget: float = Field(default=500, ge=0, le=100000)

    @field_validator("allergens")
    @classmethod
    def _a(cls, v): return norm_allergens(v)

    @field_validator("city")
    @classmethod
    def _c(cls, v): return norm_city(v)
class SignupIn(EvalProfile):
    email: str
    password: str = Field(min_length=8)
    full_name: str | None = None
    delivery_address: str | None = None

class LoginIn(BaseModel):
    email: str
    password: str

class ProfileUpdate(BaseModel):
    full_name: str | None = None
    diet: Diet | None = None
    allergens: list[str] | None = None
    city: str | None = None
    default_budget: float | None = Field(default=None, ge=0, le=100000)
    delivery_address: str | None = None