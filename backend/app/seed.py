"""Demo data: two accounts, the buildings of Islahiye and estimates for real earthquakes.

Nothing is invented here: the recordings and the pictures are real, and the networks calculated
all results. The earthquakes are from the test years, so the network never saw them in training."""

import csv
from datetime import UTC, datetime, timedelta
from itertools import groupby
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Building, Estimate, User
from app.ml.magnitude import estimate
from app.services.recordings import describe, middle_magnitude

DATA = Path(__file__).parent / "data"


def load_buildings(db: Session) -> int:
    """Also used without demo data, because the damage map needs the buildings."""
    if db.scalar(select(Building.id).limit(1)):
        return 0
    with (DATA / "buildings.csv").open() as file:
        rows = [
            Building(
                id=int(row["id"]),
                longitude=float(row["longitude"]),
                latitude=float(row["latitude"]),
                probability=float(row["probability"]),
                marked_destroyed=row["destroyed"] == "1",
            )
            for row in csv.DictReader(file)
        ]
    db.add_all(rows)
    db.commit()
    return len(rows)


def example_estimates(user: User) -> list[Estimate]:
    with (DATA / "examples.csv").open() as file:
        rows = list(csv.DictReader(file))
    counts = np.load(DATA / "examples.npz")["counts"]
    result = []
    pairs = zip(rows, counts, strict=True)
    for number, (event, group) in enumerate(groupby(pairs, key=lambda pair: pair[0]["event"])):
        stations = []
        for row, recording in group:
            speed = recording / float(row["gain"])
            name = f"{row['network']}.{row['station']}"
            stations.append(describe(name, speed, estimate(speed)[0], float(row["distance"])))
        result.append(
            Estimate(
                user_id=user.id,
                name=f"Earthquake {event}",
                event=event,
                quake_time=datetime.fromisoformat(row["time"]).replace(tzinfo=UTC),
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                official=float(row["magnitude"]),
                magnitude=middle_magnitude(stations),
                stations=stations,
                created_at=datetime.now(UTC) - timedelta(days=number, hours=2),
            )
        )
    return result


def run(db: Session, password: str) -> list[str]:
    analyst = User(email="analyst@example.com", full_name="Asha Rao", role="analyst",
                   password_hash=hash_password(password))  # fmt: skip
    admin = User(email="admin@example.com", full_name="Dev Admin", role="admin",
                 password_hash=hash_password(password))  # fmt: skip
    db.add_all([analyst, admin])
    db.flush()
    db.add_all(example_estimates(analyst))
    db.commit()
    load_buildings(db)
    return [analyst.email, admin.email]
