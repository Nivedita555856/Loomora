from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError, field_validator, model_validator

from app.utils.web import IST

T = TypeVar("T", bound=BaseModel)

PHONE = r"^[6-9]\d{9}$"
PINCODE = r"^[1-9]\d{5}$"
FRIENDLY = {
    "missing": "This field is required.",
    "string_type": "This field is required.",
    "string_too_short": "Please enter a little more detail.",
    "string_pattern_mismatch": "Please enter a valid value.",
    "value_error": "Please enter a valid value.",
}


class FormModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def blanks_to_none(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if not (isinstance(v, str) and v.strip() == "")}
        return data


def parse_form(model: type[T], data: dict[str, Any]) -> tuple[T | None, dict[str, str]]:
    try:
        return model.model_validate(data), {}
    except ValidationError as exc:
        errors: dict[str, str] = {}
        for err in exc.errors():
            field = str(err["loc"][0]) if err["loc"] else "form"
            message = err.get("ctx", {}).get("error") if err["type"] == "value_error" else None
            errors.setdefault(field, str(message) if message else FRIENDLY.get(err["type"], err["msg"]))
        return None, errors


def ist_to_utc(value: Any) -> Any:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=IST).astimezone(UTC).replace(tzinfo=None)
    return value


class RegisterForm(FormModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, pattern=PHONE)


class LoginForm(FormModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileForm(FormModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str | None = Field(default=None, pattern=PHONE)
    address_line: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    pincode: str | None = Field(default=None, pattern=PINCODE)


class CheckoutForm(FormModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(pattern=PHONE)
    address_line: str = Field(min_length=5, max_length=255)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    pincode: str = Field(pattern=PINCODE)
    payment_method: Literal["cod", "upi", "card"] = "cod"


class ReviewForm(FormModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field(min_length=2, max_length=120)
    body: str = Field(min_length=3, max_length=2000)


class CategoryForm(FormModel):
    name: str = Field(min_length=2, max_length=80)
    kind: Literal["department", "style"] = "department"
    tagline: str | None = Field(default=None, max_length=160)
    art: str = Field(default="tshirt", max_length=40)
    art_color: str = Field(default="#1f2937", pattern=r"^#[0-9a-fA-F]{6}$")
    position: int = 0
    is_active: bool = False


class ProductForm(FormModel):
    name: str = Field(min_length=2, max_length=160)
    brand: str = Field(default="Loomora", max_length=80)
    description: str = Field(default="", max_length=4000)
    category_id: int
    style_id: int | None = None
    garment: str = Field(max_length=40)
    pattern: str = Field(default="plain", max_length=20)
    material: str | None = Field(default=None, max_length=80)
    tags: str = Field(default="", max_length=200)
    mrp: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    is_active: bool = False
    is_new: bool = False
    is_trending: bool = False

    @field_validator("tags", mode="before")
    @classmethod
    def clean_tags(cls, value: Any) -> str:
        return ",".join(t.strip().lower() for t in str(value or "").split(",") if t.strip())

    @model_validator(mode="after")
    def price_not_above_mrp(self) -> "ProductForm":
        if self.price > self.mrp:
            raise ValueError("Selling price cannot be higher than MRP.")
        return self


class VariantForm(FormModel):
    size: str = Field(min_length=1, max_length=20)
    color: str = Field(min_length=1, max_length=40)
    color_hex: str = Field(default="#111827", pattern=r"^#[0-9a-fA-F]{6}$")
    stock: int = Field(default=0, ge=0, le=100000)


class CouponForm(FormModel):
    code: str = Field(pattern=r"^[A-Za-z0-9]{3,20}$")
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=255)
    discount_type: Literal["percent", "flat"] = "percent"
    discount_value: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    max_discount: Decimal | None = Field(default=None, gt=0)
    min_cart_value: Decimal = Field(default=Decimal("0"), ge=0)
    first_order_only: bool = False
    category_id: int | None = None
    valid_from: datetime
    valid_until: datetime
    usage_limit: int | None = Field(default=None, gt=0)
    is_active: bool = False
    is_public: bool = False
    product_ids: list[int] = []

    _utc = field_validator("valid_from", "valid_until", mode="before")(ist_to_utc)

    @model_validator(mode="after")
    def check(self) -> "CouponForm":
        self.code = self.code.upper()
        if self.valid_until <= self.valid_from:
            raise ValueError("End date must be after start date.")
        if self.discount_type == "percent" and self.discount_value > 90:
            raise ValueError("Percentage discount cannot exceed 90%.")
        return self


class PromotionForm(FormModel):
    name: str = Field(min_length=2, max_length=120)
    headline: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=255)
    offer_type: Literal["collection", "percent_off", "bogo"] = "collection"
    discount_percent: int | None = Field(default=None, ge=1, le=90)
    category_id: int | None = None
    tag: str | None = Field(default=None, max_length=40)
    min_discount: int | None = Field(default=None, ge=1, le=95)
    max_price: int | None = Field(default=None, gt=0)
    coupon_code: str | None = Field(default=None, max_length=40)
    starts_at: datetime
    ends_at: datetime
    show_countdown: bool = False
    is_active: bool = False
    product_ids: list[int] = []

    _utc = field_validator("starts_at", "ends_at", mode="before")(ist_to_utc)

    @model_validator(mode="after")
    def check(self) -> "PromotionForm":
        if self.ends_at <= self.starts_at:
            raise ValueError("End date must be after start date.")
        if self.offer_type == "percent_off" and not self.discount_percent:
            raise ValueError("Enter the extra discount percentage for a percent-off offer.")
        if not (self.product_ids or self.category_id or self.tag or self.min_discount or self.max_price):
            raise ValueError("Choose products or at least one rule (category, tag, minimum discount or maximum price).")
        if self.tag:
            self.tag = self.tag.strip().lower()
        if self.coupon_code:
            self.coupon_code = self.coupon_code.upper()
        return self


class BannerForm(FormModel):
    campaign: str = Field(pattern=r"^[a-z0-9_]{2,60}$")
    placement: Literal["hero", "strip", "seasonal", "category"] = "hero"
    eyebrow: str = Field(default="", max_length=60)
    title: str = Field(min_length=2, max_length=120)
    subtitle: str = Field(default="", max_length=200)
    cta_label: str = Field(default="Shop now", max_length=40)
    promotion_id: int | None = None
    category_id: int | None = None
    product_id: int | None = None
    link_url: str | None = Field(default=None, pattern=r"^/[A-Za-z0-9/_\-?=&%.]*$")
    bg_color: str = Field(default="#f5efe6", pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str = Field(default="#b4235a", pattern=r"^#[0-9a-fA-F]{6}$")
    text_color: str = Field(default="#111111", pattern=r"^#[0-9a-fA-F]{6}$")
    art: str = Field(default="", max_length=120)
    position: int = 0
    starts_at: datetime
    ends_at: datetime
    is_active: bool = False

    _utc = field_validator("starts_at", "ends_at", mode="before")(ist_to_utc)

    @model_validator(mode="after")
    def check(self) -> "BannerForm":
        if self.ends_at <= self.starts_at:
            raise ValueError("End date must be after start date.")
        if not (self.promotion_id or self.category_id or self.product_id or self.link_url):
            raise ValueError("Choose where the banner should link to.")
        return self
