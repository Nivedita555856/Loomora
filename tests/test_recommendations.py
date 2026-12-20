import json
import re

from app.services import recommender


def server_events(html: str) -> list[dict]:
    match = re.search(r'<script id="zl-events" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(match.group(1)) if match else []


def test_complete_the_look_shows_other_garments(client):
    html = client.get("/p/anaya-paisley-cotton-kurta").text
    assert "Complete the look" in html
    section = html.split('data-reco="complete_the_look"')[1].split("</section>")[0]
    assert section.count('class="card"') >= 2
    events = [e for e in server_events(html) if e["name"] == "recommendation_viewed"]
    assert events and events[0]["props"]["widget"] == "complete_the_look"


def test_complete_the_look_never_repeats_the_same_garment(db):
    from app.services import product_service
    product = product_service.get_by_slug(db, "anaya-paisley-cotton-kurta")
    look = recommender.complete_the_look(db, product)
    garments = [p.garment for p in look]
    assert product.garment not in garments and len(garments) == len(set(garments))


def test_vibe_picks_match_the_occasion(db):
    festive = recommender.vibe_picks(db, "festive")
    assert festive and any("festive" in p.tags or "wedding" in p.tags for p in festive[:3])
    assert recommender.vibe_picks(db, "unknown") == []


def test_vibe_endpoint_tracks_style_choice(client):
    r = client.get("/vibe/office", headers={"HX-Request": "true"})
    assert r.status_code == 200 and 'class="card"' in r.text
    event = json.loads(r.headers["HX-Trigger"])["zlens"][0]
    assert event["name"] == "style_selected" and event["props"]["style"] == "Office"
    auto = client.get("/vibe/office?auto=1", headers={"HX-Request": "true"})
    assert "zlens" not in json.loads(auto.headers["HX-Trigger"])
    assert client.get("/vibe/nothing").status_code == 404


def test_home_shows_shop_by_vibe(client):
    html = client.get("/").text
    assert "Shop by vibe" in html and 'hx-get="/vibe/festive' in html
