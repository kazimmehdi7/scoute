"""Request bodies. Limits here are the first line of validation for everything users send."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, field_validator

Mode = Literal["dropship", "resell", "affiliate"]
Number = Annotated[float, Field(ge=0, le=1_000_000, allow_inf_nan=False)]
Overrides = dict[str, Number | str | None]


def _fits_bcrypt(password: str) -> str:
    if len(password.encode()) > 72:
        raise ValueError("Use a password of at most 72 characters")
    return password


Email = Annotated[EmailStr, AfterValidator(str.lower)]
NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_fits_bcrypt)]


class Register(BaseModel):
    email: Email
    password: NewPassword
    name: str = Field("", max_length=120)


class Login(BaseModel):
    email: str
    password: str


class ForgotPasswordIn(BaseModel):
    email: Email


class ResetPasswordIn(BaseModel):
    token: str
    password: NewPassword


class VerifyEmailIn(BaseModel):
    token: str


class DeleteAccountIn(BaseModel):
    password: str


class SettingsIn(BaseModel):
    ad_cost_pct: float | None = Field(None, ge=0, le=0.8)
    target_profit_pct: float | None = Field(None, ge=0, le=0.8)
    buffer_pct: float | None = Field(None, ge=0, le=0.3)
    us_warehouse_premium: float | None = Field(None, ge=0, le=2)
    alert_email: bool | None = None
    name: str | None = Field(None, max_length=120)


class Brief(BaseModel):
    mode: Mode = "dropship"
    market: Literal["US", "EU"] = "US"
    channel: Literal["shopify", "amazon", "tiktok_shop", "ebay"] = "shopify"
    sourcing: Literal["china", "us_warehouse"] = "china"
    categories: list[str] = []
    price_min: Number = 10
    price_max: Number = 60
    budget: Number = 500
    min_margin: Number = 0.15
    min_profit: Number = 3


class WorkspaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    client_name: str = Field("", max_length=120)
    logo_url: str = Field("", max_length=500)

    @field_validator("logo_url")
    @classmethod
    def _https_only(cls, url: str) -> str:
        if url and not url.startswith("https://"):
            raise ValueError("The logo link must start with https://")
        return url


class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    mode: Mode = "dropship"


class RecalcIn(BaseModel):
    overrides: Overrides = {}


class CalculateIn(BaseModel):
    title: str = Field("", max_length=200)   # picks the duty rate
    sell: float = Field(gt=0, le=100_000, allow_inf_nan=False)
    supplier: float = Field(ge=0, le=100_000, allow_inf_nan=False)
    ship: float = Field(0, ge=0, le=100_000, allow_inf_nan=False)
    ad_pct: float = Field(0.2, ge=0, le=0.8)
    market: Literal["US", "EU"] = "US"
    channel: Literal["shopify", "amazon", "tiktok_shop", "ebay"] = "shopify"
    sourcing: Literal["china", "us_warehouse"] = "china"


class WatchIn(BaseModel):
    opportunity_id: str
    workspace_id: str | None = None
    overrides: Overrides = {}


class SentinelIn(WatchIn):
    sku: str = Field("", max_length=50)
    reported_cpa: Number | None = None


class CpaIn(BaseModel):
    reported_cpa: Number | None


class CheckoutIn(BaseModel):
    plan: Literal["pro", "business"]
