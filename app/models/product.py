from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (Index("ix_products_active_price", "is_active", "price"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    slug: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    brand: Mapped[str] = mapped_column(String(80), default="Loomora")
    description: Mapped[str] = mapped_column(Text, default="")
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    style_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), index=True)
    garment: Mapped[str] = mapped_column(String(40), default="tshirt")
    pattern: Mapped[str] = mapped_column(String(20), default="plain")
    material: Mapped[str | None] = mapped_column(String(80))
    tags: Mapped[str] = mapped_column(String(200), default="")
    mrp: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_new: Mapped[bool] = mapped_column(Boolean, default=False)
    is_trending: Mapped[bool] = mapped_column(Boolean, default=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0)
    sold_count: Mapped[int] = mapped_column(Integer, default=0)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("0"))
    rating_count: Mapped[int] = mapped_column(Integer, default=0)

    category = relationship("Category", foreign_keys=[category_id])
    style = relationship("Category", foreign_keys=[style_id])
    images = relationship("ProductImage", back_populates="product", order_by="ProductImage.position", cascade="all, delete-orphan")
    variants = relationship("ProductVariant", back_populates="product", order_by="ProductVariant.id", cascade="all, delete-orphan")
    reviews = relationship("ProductReview", back_populates="product", order_by="desc(ProductReview.created_at)", cascade="all, delete-orphan")

    @property
    def discount_percent(self) -> int:
        if not self.mrp or self.mrp <= self.price:
            return 0
        return int((self.mrp - self.price) * 100 / self.mrp)

    @property
    def tag_list(self) -> list[str]:
        return [t.strip() for t in self.tags.split(",") if t.strip()]

    @property
    def colors(self) -> list[tuple[str, str]]:
        seen: dict[str, str] = {}
        for v in self.variants:
            seen.setdefault(v.color, v.color_hex)
        return list(seen.items())

    @property
    def sizes(self) -> list[str]:
        out: list[str] = []
        for v in self.variants:
            if v.size not in out:
                out.append(v.size)
        return out

    @property
    def total_stock(self) -> int:
        return sum(v.stock for v in self.variants)

    def images_for(self, color: str | None) -> list["ProductImage"]:
        default = self.colors[0][0] if self.colors else None
        target = color or default
        matched = [i for i in self.images if i.color == target]
        generic = [i for i in self.images if i.color is None]
        if matched:
            pool = matched + generic if target == default else matched
            return sorted(pool, key=lambda i: i.position)
        return generic or list(self.images)

    def image_for(self, color: str | None = None) -> str:
        imgs = self.images_for(color)
        return imgs[0].url if imgs else "/static/img/placeholder.svg"


class ProductImage(TimestampMixin, Base):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(500))
    alt: Mapped[str] = mapped_column(String(200), default="")
    color: Mapped[str | None] = mapped_column(String(40))
    position: Mapped[int] = mapped_column(Integer, default=0)

    product = relationship("Product", back_populates="images")


class ProductVariant(TimestampMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (UniqueConstraint("product_id", "size", "color", name="uq_variant_product_size_color"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    size: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(40))
    color_hex: Mapped[str] = mapped_column(String(7), default="#111827")
    sku: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    stock: Mapped[int] = mapped_column(Integer, default=0)

    product = relationship("Product", back_populates="variants")
