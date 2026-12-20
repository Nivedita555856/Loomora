from sqlalchemy import select

from app.models import Cart, CartItem, User
from tests.conftest import add_to_cart, variant_for


def cart_items(db):
    db.expire_all()
    return list(db.scalars(select(CartItem)))


def test_guest_can_add_to_cart_without_login(client, db):
    v, r = add_to_cart(client, db, "Mira Wrap Midi Dress", quantity=2)
    assert r.status_code == 200
    items = cart_items(db)
    assert len(items) == 1 and items[0].variant_id == v.id and items[0].quantity == 2
    page = client.get("/cart").text
    assert f"Size <b>{v.size}</b>" in page and f"Colour <b>{v.color}</b>" in page


def test_add_requires_size_and_colour(client, db):
    v = variant_for(db, "Mira Wrap Midi Dress")
    r = client.post("/cart/add", data={"product_id": v.product_id, "color": v.color}, headers={"HX-Request": "true"})
    assert "Please select a size" in r.headers["HX-Trigger"]
    assert cart_items(db) == []


def test_out_of_stock_variant_is_rejected(client, db):
    v = variant_for(db, "Everyday Crew Tee")
    v.stock = 0
    db.commit()
    client.post("/cart/add", data={"product_id": v.product_id, "size": v.size, "color": v.color, "quantity": 1})
    assert cart_items(db) == []


def test_quantity_is_clamped_to_stock(client, db):
    v = variant_for(db, "Everyday Crew Tee")
    v.stock = 3
    db.commit()
    client.post("/cart/add", data={"product_id": v.product_id, "size": v.size, "color": v.color, "quantity": 9})
    assert cart_items(db)[0].quantity == 3


def test_update_quantity_and_remove(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1, min_stock=5)
    item = cart_items(db)[0]
    client.post(f"/cart/items/{item.id}/quantity", data={"quantity": 4}, headers={"HX-Request": "true"})
    assert cart_items(db)[0].quantity == 4
    r = client.post(f"/cart/items/{item.id}/remove", data={}, headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Your bag is empty" in r.text
    assert cart_items(db) == []


def test_same_variant_merges_into_one_line(client, db):
    v, _ = add_to_cart(client, db, "Haven Structured Tote", quantity=1, min_stock=5)
    client.post("/cart/add", data={"product_id": v.product_id, "size": v.size, "color": v.color, "quantity": 2})
    items = cart_items(db)
    assert len(items) == 1 and items[0].quantity == 3


def test_guest_cart_and_wishlist_merge_on_login(client, db):
    v, _ = add_to_cart(client, db, "Rani Embroidered Juttis", quantity=1)
    client.post(f"/wishlist/toggle/{v.product_id}")
    client.post("/register", data={"name": "Ravi Kumar", "email": "ravi@example.com", "password": "Secret123"})
    db.expire_all()
    user = db.scalar(select(User).where(User.email == "ravi@example.com"))
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    assert cart is not None and [i.variant_id for i in cart.items] == [v.id]
    assert "Rani Embroidered Juttis" in client.get("/wishlist").text


def test_wishlist_toggle(client, db):
    v = variant_for(db, "Coast Square Sunglasses")
    r = client.post(f"/wishlist/toggle/{v.product_id}", headers={"HX-Request": "true"})
    assert 'class="saved"' in r.text
    assert "Coast Square Sunglasses" in client.get("/wishlist").text
    r = client.post(f"/wishlist/toggle/{v.product_id}", headers={"HX-Request": "true"})
    assert 'class="saved"' not in r.text
