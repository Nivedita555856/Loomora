import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Category, Product, ProductReview, ProductVariant

PAGE_SIZE = 24
SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL", "2-3Y", "4-5Y", "6-7Y", "8-9Y", "UK4", "UK5", "UK6", "UK7", "UK8", "UK9", "UK10", "UK11", "Free"]
SORTS = {
    "popular": "Popularity",
    "newest": "Newest",
    "price_asc": "Price: Low to High",
    "price_desc": "Price: High to Low",
    "discount": "Biggest discount",
    "rating": "Customer rating",
}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:170] or "item"


def to_decimal(value: str | None) -> Decimal | None:
    try:
        return Decimal(value) if value not in (None, "") else None
    except InvalidOperation:
        return None


@dataclass
class Filters:
    q: str = ""
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    sizes: list[str] = field(default_factory=list)
    colors: list[str] = field(default_factory=list)
    category: str = ""
    sort: str = "popular"
    page: int = 1

    @property
    def active(self) -> bool:
        return bool(self.min_price is not None or self.max_price is not None or self.sizes or self.colors or self.category)


def card_options():
    return (selectinload(Product.images), selectinload(Product.variants))


def active_categories(db: Session, kind: str | None = None) -> list[Category]:
    stmt = select(Category).where(Category.is_active.is_(True)).order_by(Category.position, Category.name)
    if kind:
        stmt = stmt.where(Category.kind == kind)
    return list(db.scalars(stmt))


def search_clause(q: str):
    terms = [t for t in re.split(r"\s+", q.strip()) if t][:6]
    clauses = []
    for term in terms:
        like = f"%{term}%"
        cat_ids = select(Category.id).where(Category.name.ilike(like))
        clauses.append(
            or_(
                Product.name.ilike(like),
                Product.brand.ilike(like),
                Product.tags.ilike(like),
                Product.garment.ilike(like),
                Product.description.ilike(like),
                Product.category_id.in_(cat_ids),
                Product.style_id.in_(cat_ids),
            )
        )
    return and_(*clauses) if clauses else None


def list_products(db: Session, base_clause, filters: Filters):
    where = [Product.is_active.is_(True)]
    if base_clause is not None:
        where.append(base_clause)
    if filters.q:
        clause = search_clause(filters.q)
        if clause is not None:
            where.append(clause)
    facet_where = list(where)
    if filters.category:
        cat_ids = select(Category.id).where(Category.slug == filters.category)
        where.append(or_(Product.category_id.in_(cat_ids), Product.style_id.in_(cat_ids)))
    if filters.min_price is not None:
        where.append(Product.price >= filters.min_price)
    if filters.max_price is not None:
        where.append(Product.price <= filters.max_price)
    if filters.sizes:
        where.append(Product.variants.any(ProductVariant.size.in_(filters.sizes)))
    if filters.colors:
        where.append(Product.variants.any(ProductVariant.color.in_(filters.colors)))
    total = db.scalar(select(func.count(Product.id)).where(*where)) or 0
    order = {
        "newest": [Product.created_at.desc(), Product.id.desc()],
        "price_asc": [Product.price.asc(), Product.id],
        "price_desc": [Product.price.desc(), Product.id],
        "discount": [((Product.mrp - Product.price) / Product.mrp).desc(), Product.id],
        "rating": [Product.rating_avg.desc(), Product.rating_count.desc(), Product.id],
    }.get(filters.sort, [(Product.sold_count * 5 + Product.view_count).desc(), Product.id])
    page = max(1, filters.page)
    stmt = select(Product).options(*card_options()).where(*where).order_by(*order).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    products = list(db.scalars(stmt))
    facet_ids = select(Product.id).where(*facet_where)
    sizes = set(db.scalars(select(ProductVariant.size).distinct().where(ProductVariant.product_id.in_(facet_ids))))
    colors = list(db.execute(select(ProductVariant.color, func.min(ProductVariant.color_hex)).where(ProductVariant.product_id.in_(facet_ids)).group_by(ProductVariant.color).order_by(ProductVariant.color)))
    facet_cats = list(db.scalars(select(Category).where(or_(Category.id.in_(select(Product.category_id).where(*facet_where)), Category.id.in_(select(Product.style_id).where(*facet_where)))).order_by(Category.kind, Category.position)))
    ordered_sizes = [s for s in SIZE_ORDER if s in sizes] + sorted(s for s in sizes if s not in SIZE_ORDER)
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    return {"products": products, "total": total, "page": page, "pages": pages, "sizes": ordered_sizes, "colors": colors, "facet_categories": facet_cats}


def product_rail(db: Session, clause, order, limit: int = 8) -> list[Product]:
    stmt = select(Product).options(*card_options()).where(Product.is_active.is_(True))
    if clause is not None:
        stmt = stmt.where(clause)
    return list(db.scalars(stmt.order_by(*order).limit(limit)))


def get_by_slug(db: Session, slug: str) -> Product | None:
    stmt = select(Product).options(
        selectinload(Product.images),
        selectinload(Product.variants),
        selectinload(Product.reviews),
        selectinload(Product.category),
        selectinload(Product.style),
    ).where(Product.slug == slug, Product.is_active.is_(True))
    return db.scalar(stmt)


def related(db: Session, product: Product, limit: int = 8) -> list[Product]:
    return product_rail(db, and_(Product.category_id == product.category_id, Product.id != product.id), [(Product.sold_count * 5 + Product.view_count).desc()], limit)


def suggestions(db: Session, q: str, limit: int = 6) -> list[Product]:
    clause = search_clause(q)
    if clause is None:
        return []
    return product_rail(db, clause, [(Product.sold_count * 5 + Product.view_count).desc()], limit)


def refresh_rating(db: Session, product: Product) -> None:
    avg, count = db.execute(select(func.avg(ProductReview.rating), func.count(ProductReview.id)).where(ProductReview.product_id == product.id)).one()
    product.rating_avg = Decimal(str(round(float(avg or 0), 2)))
    product.rating_count = int(count or 0)


def size_sorted(variants: list[ProductVariant]) -> list[str]:
    sizes = {v.size for v in variants}
    return [s for s in SIZE_ORDER if s in sizes] + sorted(s for s in sizes if s not in SIZE_ORDER)
