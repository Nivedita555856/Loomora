import json
import re

from app.config import BASE_DIR
from app.utils.privacy import clean_search_term
from tests.conftest import CHECKOUT, add_to_cart

PII = ["asha@example.com", "9876543210", "Asha Rao", "MG Road", "560038", "Secret123"]


def server_events(html: str) -> list[dict]:
    match = re.search(r'<script id="zl-events" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(match.group(1)) if match else []


def test_tracking_config_comes_from_environment(client, zlens_on):
    html = client.get("/").text
    assert 'data-site-id="fashion-site-123"' in html and 'data-script-url="https://zlens.example.com/z.js"' in html


def test_no_script_config_when_not_set(client):
    assert 'data-site-id=""' in client.get("/").text


def test_product_view_and_search_events(client):
    html = client.get("/p/anaya-paisley-cotton-kurta").text
    names = [e["name"] for e in server_events(html)]
    assert "product_view" in names
    events = server_events(client.get("/search?q=kurta").text)
    search = [e for e in events if e["name"] == "search_performed"][0]
    assert search["props"]["search_term"] == "kurta" and search["props"]["results_count"] > 0


def test_cart_events_are_semantic(client, db):
    _, r = add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    r = client.post("/cart/add", data={"product_id": 1, "size": "XXL", "color": "Nope", "quantity": 1}, headers={"HX-Request": "true"})
    v, r = add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    r = client.post("/cart/add", data={"product_id": v.product_id, "size": v.size, "color": v.color, "quantity": 1}, headers={"HX-Request": "true"})
    trigger = json.loads(r.headers["HX-Trigger"])
    event = trigger["zlens"][0]
    assert event["name"] == "add_to_cart" and event["props"]["size"] == v.size and event["props"]["color"] == v.color
    r = client.post("/cart/coupon", data={"code": "BAD@MAIL.COM"}, headers={"HX-Request": "true"})
    failed = json.loads(r.headers["HX-Trigger"])["zlens"][0]
    assert failed["name"] == "coupon_failed" and failed["props"] == {"coupon_code": "[invalid_format]", "reason": "invalid"}
    r = client.post("/cart/coupon", data={"code": "WELCOME10"}, headers={"HX-Request": "true"})
    applied = json.loads(r.headers["HX-Trigger"])["zlens"][0]
    assert applied["name"] == "coupon_applied" and applied["props"]["coupon_code"] == "WELCOME10" and applied["props"]["discount_type"] == "percent"


def test_purchase_event_has_no_personal_data(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    checkout = client.get("/checkout").text
    assert "checkout_started" in [e["name"] for e in server_events(checkout)]
    r = client.post("/checkout", data=CHECKOUT)
    events = server_events(r.text)
    purchase = [e for e in events if e["name"] == "purchase_completed"]
    assert len(purchase) == 1 and purchase[0]["props"]["value"] > 0
    blob = json.dumps(events)
    for value in PII:
        assert value not in blob
    again = client.get(r.url.path).text
    assert "purchase_completed" not in [e["name"] for e in server_events(again)]


def test_search_terms_are_redacted():
    assert clean_search_term("  Red   KURTA ") == "red kurta"
    assert clean_search_term("asha@example.com") == "[redacted]"
    assert clean_search_term("call 9876543210") == "[redacted]"


def test_tracker_script_respects_consent_and_scrubs_pii():
    js = (BASE_DIR / "app" / "static" / "js" / "zlens.js").read_text()
    assert "loomora_analytics_consent" in js and 'state === "denied"' in js
    assert "BLOCKED_KEYS" in js and "[redacted]" in js
    for name in ["banner_viewed", "banner_clicked", "promotion_clicked", "coupon_viewed", "product_image_view", "filter_applied", "sort_applied", "session_start", "session_end", "page_view"]:
        assert name in js or name in (BASE_DIR / "app" / "static" / "js" / "app.js").read_text()
