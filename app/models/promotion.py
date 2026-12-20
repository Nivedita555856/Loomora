from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin

promotion_products = Table(
    "promotion_products",
    Base.metadata,
    Column("promotion_id", ForeignKey("promotions.id", ondelete="CASCADE"), primary_key=True),
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
)


class Promotion(TimestampMixin, Base):
    __tablename__ = "promotions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    headline: Mapped[str] = mapped_column(String(160), default="")
    description: Mapped[str] = mapped_column(String(255), default="")
    offer_type: Mapped[str] = mapped_column(String(20), default="collection")
    discount_percent: Mapped[int | None] = mapped_column(Integer)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True)
    tag: Mapped[str | None] = mapped_column(String(40))
    min_discount: Mapped[int | None] = mapped_column(Integer)
    max_price: Mapped[int | None] = mapped_column(Integer)
    coupon_code: Mapped[str | None] = mapped_column(String(40))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    show_countdown: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    category = relationship("Category")
    products = relationship("Product", secondary=promotion_products)
    banners = relationship("PromotionalBanner", back_populates="promotion")


class PromotionalBanner(TimestampMixin, Base):
    __tablename__ = "promotional_banners"

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign: Mapped[str] = mapped_column(String(60), index=True)
    placement: Mapped[str] = mapped_column(String(20), default="hero", index=True)
    eyebrow: Mapped[str] = mapped_column(String(60), default="")
    title: Mapped[str] = mapped_column(String(120))
    subtitle: Mapped[str] = mapped_column(String(200), default="")
    cta_label: Mapped[str] = mapped_column(String(40), default="Shop now")
    promotion_id: Mapped[int | None] = mapped_column(ForeignKey("promotions.id", ondelete="SET NULL"), index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="SET NULL"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), index=True)
    link_url: Mapped[str | None] = mapped_column(String(300))
    bg_color: Mapped[str] = mapped_column(String(7), default="#f5efe6")
    accent_color: Mapped[str] = mapped_column(String(7), default="#b4235a")
    text_color: Mapped[str] = mapped_column(String(7), default="#111111")
    art: Mapped[str] = mapped_column(String(120), default="")
    image_url: Mapped[str | None] = mapped_column(String(500))
    position: Mapped[int] = mapped_column(Integer, default=0)
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)

    promotion = relationship("Promotion", back_populates="banners")
    category = relationship("Category")
    product = relationship("Product")

    @property
    def target_url(self) -> str:
        if self.promotion is not None:
            return f"/deals/{self.promotion.slug}"
        if self.category is not None:
            return f"/c/{self.category.slug}"
        if self.product is not None:
            return f"/p/{self.product.slug}"
        return self.link_url or "/shop"

    @property
    def art_items(self) -> list[tuple[str, str]]:
        out = []
        for chunk in self.art.split(","):
            if ":" in chunk:
                g, c = chunk.split(":", 1)
                out.append((g.strip(), c.strip().lstrip("#")))
        return out

    @property
    def ctr(self) -> float:
        return round(self.clicks * 100 / self.impressions, 2) if self.impressions else 0.0
