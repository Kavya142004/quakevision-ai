import uuid
from datetime import UTC, datetime, timedelta

import httpx
from flask import Blueprint, g, jsonify, request
from pydantic import BaseModel
from pydantic import Field as Limits
from sqlalchemy import select

from app.api.deps import login_required, paginate, read_body, read_query
from app.api.schemas import ApiModel
from app.core import cache as memory
from app.core.errors import AppError, NotFound
from app.db.models import Estimate
from app.db.session import get_db
from app.ml.damage import load_model_card
from app.services import recordings, scedc

bp = Blueprint("magnitudes", __name__)


class QuakeFilter(BaseModel):
    days: int = Limits(default=30, ge=1, le=365)
    smallest: float = Limits(default=2.5, ge=1.5, le=8)


class QuakeIn(BaseModel):
    event: str = Limits(pattern=r"^\d{1,20}$")


class FileIn(BaseModel):
    name: str = Limits(default="My recording", min_length=1, max_length=120)
    gain: float = Limits(default=1, gt=0, le=1e13)  # counts per metre per second


class EstimateOut(ApiModel):
    id: uuid.UUID
    name: str
    event: str | None
    quake_time: datetime | None
    latitude: float | None
    longitude: float | None
    official: float | None
    magnitude: float
    created_at: datetime


class EstimateDetail(EstimateOut):
    stations: list[dict]


def load_quakes() -> list[dict]:
    """Earthquakes of this and the last year. The list is loaded again every hour."""
    quakes = memory.cache.get("quakes")
    if quakes is None:
        year = datetime.now(UTC).year
        try:
            quakes = scedc.read_catalog(year - 1) + scedc.read_catalog(year)
        except httpx.HTTPError as error:
            raise AppError("The earthquake catalog cannot be reached. Try again later.") from error
        quakes = sorted(
            (q for q in quakes if q["magnitude"] >= 1.5), key=lambda q: q["time"], reverse=True
        )
        memory.cache.set("quakes", quakes, 3600)
    return quakes


@bp.get("/earthquakes")
@login_required
def list_quakes():
    filters = read_query(QuakeFilter)
    since = (datetime.now(UTC) - timedelta(days=filters.days)).strftime("%Y-%m-%dT%H:%M:%S")
    return [q for q in load_quakes() if q["time"] >= since and q["magnitude"] >= filters.smallest][
        :500
    ]


def save_estimate(**values):
    stations = values["stations"]
    estimate = Estimate(
        user_id=g.user.id, magnitude=recordings.middle_magnitude(stations), **values
    )
    get_db().add(estimate)
    get_db().commit()
    return jsonify(EstimateDetail.model_validate(estimate)), 201


@bp.post("/magnitudes")
@login_required
def estimate_quake():
    """The network sees only the recordings. The official magnitude is shown next to its answer."""
    memory.check_rate_limit(f"quake:{g.user.id}", 40, 3600)
    number = read_body(QuakeIn).event
    event = next((q for q in load_quakes() if q["event"] == number), None)
    if event is None:
        raise NotFound("This earthquake is not in the list.")
    return save_estimate(
        stations=recordings.check_earthquake(event),
        name=f"Earthquake {number}",
        event=number,
        quake_time=datetime.fromisoformat(event["time"]).replace(tzinfo=UTC),
        latitude=event["latitude"],
        longitude=event["longitude"],
        official=event["magnitude"],
    )


@bp.post("/magnitudes/file")
@login_required
def estimate_file():
    memory.check_rate_limit(f"file:{g.user.id}", 60, 3600)
    form = FileIn.model_validate(request.form.to_dict())
    file = request.files.get("file")
    if file is None:
        raise AppError("Choose a file.")
    return save_estimate(stations=recordings.check_file(file.read(), form.gain), name=form.name)


def get_estimate(estimate_id: uuid.UUID) -> Estimate:
    estimate = get_db().get(Estimate, estimate_id)
    if estimate is None or estimate.user_id != g.user.id:
        raise NotFound("Estimate not found.")
    return estimate


@bp.get("/magnitudes")
@login_required
def list_estimates():
    query = select(Estimate).where(Estimate.user_id == g.user.id)
    return paginate(query.order_by(Estimate.created_at.desc()), EstimateOut)


@bp.get("/magnitudes/<uuid:estimate_id>")
@login_required
def read_estimate(estimate_id: uuid.UUID):
    return jsonify(EstimateDetail.model_validate(get_estimate(estimate_id)))


@bp.delete("/magnitudes/<uuid:estimate_id>")
@login_required
def delete_estimate(estimate_id: uuid.UUID):
    get_db().delete(get_estimate(estimate_id))
    get_db().commit()
    return "", 204


@bp.get("/model-card")
@login_required
def read_model_card():
    return load_model_card()
