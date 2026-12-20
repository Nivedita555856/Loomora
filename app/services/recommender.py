import math
import re
from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OrderItem, Product
from app.services.product_service import card_options

VIBES = {
    "festive": ("Festive", "Celebrations and festivals", "festive wedding embroidered silk zari paisley lehenga sherwani saree gold mirror jacquard"),
    "office": ("Office", "Sharp for the workweek", "office shirt blouse oxford linen crisp tailored striped skirt button"),
    "weekend": ("Weekend", "Easy, relaxed fits", "weekend denim jeans hoodie tee casual relaxed jogger sneakers basics"),
    "party": ("Party", "Evenings out", "party evening satin dress fitted fluid heels sequin"),
    "summer": ("Summer", "Light and breezy", "summer cotton linen breezy floral sundress breathable polka"),
    "winter": ("Winter", "Warm layers", "winter jacket hoodie fleece flannel bomber cosy brushed"),
}

TOKEN = re.compile(r"[a-z]+")


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if len(t) > 2]


def document(p: Product) -> str:
    colors = " ".join(c for c, _ in p.colors) if p.variants else ""
    parts = [p.name, p.description or "", p.tags.replace(",", " "), p.material or "", p.garment, p.pattern,
             p.category.name if p.category else "", p.style.name if p.style else "", colors]
    return " ".join(parts)


class TfIdf:
    def __init__(self, docs: dict[int, str]):
        self.tf = {k: Counter(tokens(v)) for k, v in docs.items()}
        df = Counter(t for c in self.tf.values() for t in c)
        n = max(1, len(docs))
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
        self.vectors = {k: self.vector(c) for k, c in self.tf.items()}

    def vector(self, counts: Counter) -> dict[str, float]:
        v = {t: (1 + math.log(c)) * self.idf.get(t, 0) for t, c in counts.items() if t in self.idf}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        return {t: x / norm for t, x in v.items()}

    def query(self, text: str) -> dict[str, float]:
        return self.vector(Counter(tokens(text)))

    @staticmethod
    def cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(x * b.get(t, 0) for t, x in a.items())


def catalogue(db: Session) -> list[Product]:
    return list(db.scalars(select(Product).options(*card_options()).where(Product.is_active.is_(True))))


def bought_together(db: Session, product_id: int) -> Counter:
    orders = select(OrderItem.order_id).where(OrderItem.product_id == product_id)
    rows = db.execute(select(OrderItem.order_id, OrderItem.product_id).where(OrderItem.order_id.in_(orders), OrderItem.product_id != product_id)).all()
    seen = defaultdict(set)
    for order_id, pid in rows:
        if pid:
            seen[pid].add(order_id)
    return Counter({pid: len(o) for pid, o in seen.items()})


def complete_the_look(db: Session, product: Product, limit: int = 4) -> list[Product]:
    items = catalogue(db)
    others = [p for p in items if p.id != product.id and p.garment != product.garment]
    if not others:
        return []
    model = TfIdf({p.id: document(p) for p in items})
    base = model.vectors.get(product.id) or model.query(document(product))
    together = bought_together(db, product.id)
    top_pair = max(together.values(), default=0) or 1
    audience = {product.category_id}

    def score(p: Product) -> float:
        content = TfIdf.cosine(base, model.vectors[p.id])
        social = together.get(p.id, 0) / top_pair
        same_shopper = 0.15 if p.category_id in audience or (p.category and p.category.slug == "accessories") else 0
        popular = math.log1p(p.sold_count * 5 + p.view_count) / 40
        return 0.55 * content + 0.3 * social + same_shopper + popular

    ranked = sorted(others, key=score, reverse=True)
    picked, garments = [], set()
    for p in ranked:
        if p.garment in garments:
            continue
        picked.append(p)
        garments.add(p.garment)
        if len(picked) == limit:
            break
    return picked


def vibe_picks(db: Session, vibe: str, limit: int = 8) -> list[Product]:
    if vibe not in VIBES:
        return []
    items = catalogue(db)
    model = TfIdf({p.id: document(p) for p in items})
    q = model.query(VIBES[vibe][2])
    scored = [(TfIdf.cosine(q, model.vectors[p.id]) + math.log1p(p.sold_count * 5 + p.view_count) / 60, p) for p in items]
    return [p for s, p in sorted(scored, key=lambda x: x[0], reverse=True) if s > 0.05][:limit]
