import csv
import io
import json
from collections import Counter
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Literal

import numpy as np
from flask import Blueprint, Response, g, jsonify, request
from pydantic import BaseModel, Field, computed_field
from sqlalchemy import func, select

from app.api.deps import login_required, read_body, read_query
from app.api.schemas import ApiModel
from app.core.cache import check_rate_limit
from app.core.errors import AppError, NotFound
from app.db.models import REVIEWS, Building, Estimate
from app.db.session import get_db
from app.ml.damage import destroyed_probability, load_model_card
from app.services.audit import add_audit_log
from app.services.photos import MAX_AREA_SIDE, PhotoError, read_photo, to_data_url
from app.services.scan import MAX_WIDTH, MIN_WIDTH, ScanError, scan

bp = Blueprint("damage", __name__)
AREA = Path(__file__).parent.parent / "data" / "area.json"
CELL = 0.001  # degrees, a square of about 110 x 90 metres


class BuildingOut(ApiModel):
    id: int
    longitude: float
    latitude: float
    probability: float
    marked_destroyed: bool
    review: str | None
    reviewed_at: datetime | None

    @computed_field
    @property
    def destroyed(self) -> bool:
        """What we believe now: the review of a person counts more than the network."""
        if self.review:
            return self.review == "destroyed"
        return self.probability >= limit()


class ReviewIn(BaseModel):
    review: Literal[REVIEWS] | None


class ScanQuery(BaseModel):
    width: float = Field(ge=MIN_WIDTH, le=MAX_WIDTH)  # metres


@cache
def load_area() -> dict:
    return json.loads(AREA.read_text())


def limit() -> float:
    return load_model_card()["damage"]["limit"]


def load_buildings() -> list[BuildingOut]:
    query = select(Building).order_by(Building.probability.desc())
    return [BuildingOut.model_validate(b) for b in get_db().scalars(query)]


def find_worst_places(buildings: list[BuildingOut], count: int = 8) -> list[dict]:
    """Squares with the most destroyed buildings: rescue teams should go there first."""
    squares = Counter(
        (round(b.longitude / CELL), round(b.latitude / CELL)) for b in buildings if b.destroyed
    )
    return [
        {"longitude": round(x * CELL, 5), "latitude": round(y * CELL, 5), "destroyed": number}
        for (x, y), number in squares.most_common(count)
    ]


@bp.get("/area")
@login_required
def read_area():
    buildings = load_buildings()
    return {
        **load_area(),
        "limit": limit(),
        "right_alarms": load_model_card()["damage"]["test"]["right_alarms"],
        "buildings": [b.model_dump(mode="json") for b in buildings],
        "worst_places": find_worst_places(buildings),
    }


@bp.put("/buildings/<int:building_id>/review")
@login_required
def review_building(building_id: int):
    """A person looks at both pictures and decides. All analysts see the same map."""
    db = get_db()
    building = db.get(Building, building_id)
    if building is None:
        raise NotFound("Building not found.")
    building.review = read_body(ReviewIn).review
    building.reviewer_id = g.user.id if building.review else None
    building.reviewed_at = datetime.now(UTC) if building.review else None
    add_audit_log(db, g.user, "building.reviewed", str(building_id), review=building.review)
    db.commit()
    return jsonify(BuildingOut.model_validate(building))


@bp.get("/area/report.csv")
@login_required
def download_report():
    """The list for the teams in the field, most likely destroyed buildings first."""
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(["osm_id", "latitude", "longitude", "probability", "review", "destroyed"])
    for b in load_buildings():
        if b.destroyed or b.review:
            writer.writerow(
                [b.id, b.latitude, b.longitude, b.probability, b.review or "", b.destroyed]
            )
    return Response(file.getvalue(), mimetype="text/csv")


def read_pair(**options) -> list[np.ndarray]:
    """The two uploaded pictures in RGB."""
    pictures = []
    for name in ("before", "after"):
        file = request.files.get(name)
        if file is None:
            raise AppError("Choose a picture from before and one from after the earthquake.")
        try:
            pictures.append(read_photo(file.read(), **options)[..., ::-1].copy())
        except PhotoError as error:
            raise AppError(str(error)) from error
    return pictures


@bp.post("/compare")
@login_required
def compare_pictures():
    """Two own pictures of the same building. They are not saved."""
    check_rate_limit(f"compare:{g.user.id}", 60, 3600)
    pictures = read_pair()
    probability = round(destroyed_probability(*pictures), 4)
    return {"probability": probability, "destroyed": probability >= limit(), "limit": limit()}


@bp.post("/scan")
@login_required
def scan_area():
    """Two own pictures of a whole area. They are not saved."""
    check_rate_limit(f"scan:{g.user.id}", 30, 3600)
    try:
        result = scan(*read_pair(max_side=MAX_AREA_SIDE), read_query(ScanQuery).width)
    except ScanError as error:
        raise AppError(str(error)) from error
    pictures = {name: to_data_url(result[name]) for name in ("before", "after")}
    return result | pictures | {"limit": limit()}


@bp.get("/dashboard")
@login_required
def dashboard():
    db = get_db()
    buildings = load_buildings()
    estimates, error = db.execute(
        select(func.count(), func.avg(func.abs(Estimate.magnitude - Estimate.official))).where(
            Estimate.user_id == g.user.id
        )
    ).one()
    return {
        "buildings": len(buildings),
        "destroyed": sum(b.destroyed for b in buildings),
        "reviewed": sum(b.review is not None for b in buildings),
        "worst_places": find_worst_places(buildings, 5),
        "estimates": estimates,
        "average_error": round(error, 2) if error is not None else None,
    }
