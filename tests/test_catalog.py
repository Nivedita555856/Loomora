from decimal import Decimal

from sqlalchemy import select

from app.models import Product
from app.services.product_service import Filters, list_products


def test_search_finds_matching_products(client):
    r = client.get("/search?q=kurta")
    assert r.status_code == 200
    assert "Anaya Paisley Cotton Kurta" in r.text and "Stride Everyday Sneakers" not in r.text


def test_search_with_no_results_shows_empty_state(client):
    r = client.get("/search?q=spacesuit")
    assert "No products match" in r.text


def test_filters_by_price_size_and_colour(db):
    result = list_products(db, None, Filters(min_price=Decimal(1000), max_price=Decimal(3000), sizes=["M"], colors=["Navy"]))
    assert result["products"]
    for p in result["products"]:
        assert Decimal(1000) <= p.price <= Decimal(3000)
        assert any(v.size == "M" for v in p.variants) and any(v.color == "Navy" for v in p.variants)


def test_category_filter_includes_department_and_style(client, db):
    r = client.get("/c/ethnic-wear")
    assert "Saanvi Banarasi Silk Saree" in r.text and "Rani Embroidered Juttis" in r.text
    assert "Breton Stripe Tee" not in r.text


def test_sort_by_price(db):
    asc = list_products(db, None, Filters(sort="price_asc"))["products"]
    prices = [p.price for p in asc]
    assert prices == sorted(prices)
    desc = list_products(db, None, Filters(sort="price_desc"))["products"]
    assert [p.price for p in desc] == sorted([p.price for p in desc], reverse=True)


def test_product_page_shows_images_for_selected_colour(client, db):
    product = db.scalar(select(Product).where(Product.name == "Anaya Paisley Cotton Kurta"))
    r = client.get(f"/p/{product.slug}?color=Teal")
    assert r.status_code == 200
    teal = [i.url for i in product.images if i.color == "Teal"]
    assert teal[0] in r.text
    assert client.get("/p/not-a-product").status_code == 404


def test_every_product_image_matches_its_colour(db):
    for product in db.scalars(select(Product)):
        for color, hex_color in product.colors:
            images = product.images_for(color)
            assert images, product.name
            for image in images:
                if image.url.startswith("/art/"):
                    assert hex_color.lstrip("#").lower() in image.url
                    assert f"/art/{product.garment}/" in image.url
