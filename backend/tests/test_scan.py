"""Scan of a whole area. The network is replaced by a simple difference, so only our own steps are tested."""

import io
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.services import scan as scans
from app.services.scan import ScanError, align, scan

AREA = Path(__file__).parents[2] / "frontend" / "public" / "area-before.jpg"
WIDTH = 300  # metres
PIXELS = 620  # of the picture before, like the area map (0.48 metres each)


@pytest.fixture(scope="module")
def city() -> np.ndarray:
    return cv2.imread(str(AREA))[1200:2200, 1200:2200, ::-1].copy()


@pytest.fixture
def before(city):
    return city[200 : 200 + PIXELS, 200 : 200 + PIXELS]


@pytest.fixture
def after(city):
    """Another flight: a bit moved, turned and larger, and one place is destroyed."""
    ruin = city.copy()
    ruin[480:560, 600:680] = np.random.default_rng(1).integers(90, 200, (80, 80, 3))
    move = cv2.getRotationMatrix2D((510, 510), 3, 1.1)
    move[:, 2] += (12, -9)
    return cv2.warpAffine(ruin, move, (1000, 1000))[150:850, 150:850]


@pytest.fixture
def difference(monkeypatch):
    def ask(session, before, after, turns):
        middle = np.s_[:, 20:108, 20:108]
        return np.abs(before[middle] - after[middle]).mean(axis=(1, 2, 3)) / 60

    monkeypatch.setattr(scans, "ask_network", ask)


def test_second_picture_is_moved_onto_the_first(before, after):
    moved, mask = align(before, after)
    calm = np.s_[50:250, 50:350]
    assert mask[calm].all()
    error = np.abs(moved[calm].astype(int) - before[calm]).mean()
    unmoved = np.abs(after[:PIXELS, :PIXELS][calm].astype(int) - before[calm]).mean()
    assert error < unmoved / 2


def test_scan_finds_the_changed_place(before, after, difference):
    result = scan(before, after, WIDTH)
    worst = max(result["cells"], key=lambda cell: cell["probability"])
    # The ruin is at 600 to 680 and 480 to 560 of the city, the picture starts at 200
    assert worst["x"] == pytest.approx((640 - 200) / PIXELS, abs=0.05)
    assert worst["y"] == pytest.approx((520 - 200) / PIXELS, abs=0.05)
    others = [
        c for c in result["cells"] if abs(c["x"] - worst["x"]) + abs(c["y"] - worst["y"]) > 0.3
    ]
    assert len(others) > 50
    assert max(c["probability"] for c in others) < worst["probability"] / 2


def test_pictures_of_other_places_are_refused(before):
    other = cv2.imread(str(AREA))[200:900, 100:800, ::-1]
    with pytest.raises(ScanError, match="same place"):
        scan(before, other, WIDTH)
    with pytest.raises(ScanError, match="few details"):
        scan(before, np.full_like(before, 90), WIDTH)
    with pytest.raises(ScanError, match="at least"):
        scan(before[:80], before[:80], WIDTH)


def test_api(client, user, before, after, difference):
    def send(width) -> dict:
        files = {
            name: (io.BytesIO(cv2.imencode(".png", picture[..., ::-1])[1].tobytes()), "area.png")
            for name, picture in (("before", before), ("after", after))
        }
        return client.post(f"/api/v1/scan?width={width}", data=files, headers=user.headers)

    answer = send(WIDTH)
    assert answer.status_code == 200
    assert answer.json["before"].startswith("data:image/jpeg;base64,")
    assert len(answer.json["cells"]) > 50 and 0 < answer.json["cell"] < 0.2
    assert send(5000).status_code == 422
    assert client.post("/api/v1/scan?width=300").status_code == 401
