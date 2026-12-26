import csv
import io
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.api.damage import BuildingOut, find_worst_places, limit
from app.db.models import AuditLog, Building
from app.ml.damage import destroyed_probability, load_model_card
from app.seed import DATA, load_buildings, run

PUBLIC = Path(__file__).parents[2] / "frontend" / "public"


@pytest.fixture
def buildings(db):
    rows = [
        Building(id=1, longitude=36.63, latitude=37.02, probability=0.99, marked_destroyed=True),
        Building(id=2, longitude=36.63, latitude=37.02, probability=0.98, marked_destroyed=False),
        Building(id=3, longitude=36.635, latitude=37.025, probability=0.97, marked_destroyed=True),
        Building(id=4, longitude=36.635, latitude=37.025, probability=0.01, marked_destroyed=False),
    ]
    db.add_all(rows)
    db.commit()


def picture(name) -> bytes:
    return (PUBLIC / f"example-{name}.jpg").read_bytes()


def compare(client, user, before, after):
    files = {"before": (io.BytesIO(before), "b.jpg"), "after": (io.BytesIO(after), "a.jpg")}
    return client.post("/api/v1/compare", data=files, headers=user.headers)


def test_network_sees_the_collapsed_building(client, user):
    answer = compare(client, user, picture("before"), picture("after"))
    assert answer.status_code == 200
    assert answer.json["destroyed"] is True
    same = compare(client, user, picture("before"), picture("before"))
    assert same.json["probability"] < answer.json["probability"]


def test_compare_needs_two_pictures(client, user):
    assert compare(client, user, b"text", picture("after")).status_code == 400
    assert client.post("/api/v1/compare", headers=user.headers).status_code == 400


def test_size_of_the_pictures_does_not_matter():
    pair = [cv2.imread(str(PUBLIC / f"example-{n}.jpg"))[..., ::-1] for n in ("before", "after")]
    half = [cv2.resize(p, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for p in pair]
    assert destroyed_probability(*pair) == pytest.approx(destroyed_probability(*half), abs=0.1)


def test_area_with_worst_places(client, user, buildings):
    area = client.get("/api/v1/area", headers=user.headers).json
    assert [b["id"] for b in area["buildings"]] == [1, 2, 3, 4]
    assert [b["destroyed"] for b in area["buildings"]] == [True, True, True, False]
    assert [p["destroyed"] for p in area["worst_places"]] == [2, 1]
    assert 0 < area["right_alarms"] <= 1


def test_review_changes_the_result(client, user, db, buildings):
    page = "/api/v1/buildings/2/review"
    answer = client.put(page, json={"review": "standing"}, headers=user.headers).json
    assert answer["destroyed"] is False and answer["reviewed_at"]
    totals = client.get("/api/v1/dashboard", headers=user.headers).json
    assert (totals["destroyed"], totals["reviewed"]) == (2, 1)
    assert db.query(AuditLog).filter_by(action="building.reviewed").count() == 1

    answer = client.put(page, json={"review": None}, headers=user.headers).json
    assert answer["destroyed"] is True and answer["reviewed_at"] is None


def test_review_rules(client, user, buildings):
    page = "/api/v1/buildings/{}/review"
    assert client.put(page.format(1), json={"review": "x"}, headers=user.headers).status_code == 422
    body = {"review": "standing"}
    assert client.put(page.format(77), json=body, headers=user.headers).status_code == 404
    assert client.put(page.format(1), json=body).status_code == 401


def test_report(client, user, buildings):
    answer = client.get("/api/v1/area/report.csv", headers=user.headers)
    rows = list(csv.DictReader(io.StringIO(answer.text)))
    assert [row["osm_id"] for row in rows] == ["1", "2", "3"]


def test_places_count_only_destroyed_buildings():
    building = BuildingOut(id=1, longitude=36.63, latitude=37.02, probability=0.0,
                           marked_destroyed=True, review=None, reviewed_at=None)  # fmt: skip
    assert find_worst_places([building]) == []


def test_saved_answers_fit_to_the_model_card(db):
    """The map shows the answers of the test, so it must find as many as the test says."""
    assert load_buildings(db) > 500
    assert load_buildings(db) == 0  # a second start adds nothing
    with (DATA / "buildings.csv").open() as file:
        ruins = [float(r["probability"]) for r in csv.DictReader(file) if r["destroyed"] == "1"]
    found = np.mean(np.array(ruins) >= limit())
    assert found == pytest.approx(load_model_card()["damage"]["test"]["found"], abs=0.08)


def test_demo_data(client, db):
    assert run(db, "demo-password-1") == ["analyst@example.com", "admin@example.com"]
    login = {"email": "analyst@example.com", "password": "demo-password-1"}
    token = client.post("/api/v1/auth/login", json=login).json["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/magnitudes", headers=headers).json["total"] == 5
    card = client.get("/api/v1/model-card", headers=headers).json
    assert {"magnitude", "damage"} <= set(card)
