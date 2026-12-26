import io
from pathlib import Path

import numpy as np
import obspy
import pytest

from app.core.errors import AppError
from app.ml.magnitude import FEATURES, LENGTH, RATE, estimate, prepare
from app.seed import example_estimates
from app.services import recordings, scedc

PAGE = "/api/v1/magnitudes"
QUAKE = {"event": "123", "time": "2025-01-02T03:04:05", "magnitude": 3.9, "latitude": 34.0,
         "longitude": -117.0, "depth": 9.0}  # fmt: skip


def shaking(size=1e-4, seconds=60, start=20):
    """A quiet recording with a wave that gets smaller."""
    rng = np.random.default_rng(1)
    time = np.arange(seconds * RATE) / RATE
    wave = np.where(time >= start, np.exp(-(time - start) / 6) * np.sin(time * 40), 0)
    return size * wave + rng.normal(0, size / 500, len(time))


def make_file(data, rate=RATE, channel="HHZ") -> io.BytesIO:
    trace = obspy.Trace(data.astype(np.float32))
    trace.stats.update({"network": "CI", "station": "ABC", "channel": channel})
    trace.stats.sampling_rate = rate
    file = io.BytesIO()
    trace.write(file, format="MSEED")
    file.seek(0)
    return file


@pytest.fixture
def catalog(monkeypatch):
    monkeypatch.setattr(scedc, "read_catalog", lambda year: [QUAKE] if year == 2025 else [])


def test_input_of_the_network_is_scaled():
    waves, features = prepare(shaking()[:LENGTH])
    assert waves.shape == (1, LENGTH, 1) and features.shape == (1, len(FEATURES))
    assert np.abs(waves).max() == pytest.approx(1)


def test_stronger_shaking_gives_a_larger_magnitude():
    speed = shaking(1)[1500 : 1500 + LENGTH]
    small, large = estimate(np.stack([speed * 1e-6, speed * 1e-3]))
    assert large > small + 0.8


def test_network_is_close_on_real_earthquakes(user):
    examples = example_estimates(user)
    assert len(examples) == 5
    assert np.mean([abs(e.magnitude - e.official) for e in examples]) < 0.4


def test_first_wave_is_found():
    assert recordings.find_first_wave(shaking()) == pytest.approx(20 * RATE, abs=30)
    assert recordings.find_first_wave(np.random.default_rng(0).normal(0, 1, 6000)) is None


@pytest.mark.parametrize("rate", [100, 200])
def test_upload_of_a_recording(client, user, rate):
    data = np.repeat(shaking(), rate // RATE)
    form = {"file": (make_file(data, rate), "a.mseed"), "name": "Mine", "gain": "1"}
    answer = client.post(f"{PAGE}/file", data=form, headers=user.headers)
    assert answer.status_code == 201, answer.json
    assert answer.json["official"] is None
    assert answer.json["stations"][0]["station"] == "CI.ABC"
    assert len(answer.json["stations"][0]["plot"]) == 300


@pytest.mark.parametrize(
    "file", [io.BytesIO(b"no recording"), make_file(shaking(seconds=20, start=12)),
             make_file(shaking(), channel="HHE")]
)  # fmt: skip
def test_upload_of_a_wrong_file(client, user, file):
    answer = client.post(f"{PAGE}/file", data={"file": (file, "a")}, headers=user.headers)
    assert answer.status_code == 400


def test_upload_without_the_sensitivity(client, user):
    file = make_file(shaking(1e5))
    answer = client.post(f"{PAGE}/file", data={"file": (file, "a")}, headers=user.headers)
    assert answer.status_code == 400 and "sensitivity" in answer.json["error"]["message"]


def test_example_file(client, user):
    path = Path(__file__).parents[2] / "frontend" / "public" / "example.mseed"
    form = {"file": (io.BytesIO(path.read_bytes()), "a"), "gain": "314800731.4413684"}
    answer = client.post(f"{PAGE}/file", data=form, headers=user.headers)
    assert answer.json["magnitude"] == pytest.approx(5.2, abs=0.4)


def test_slow_movements_do_not_hide_the_first_wave():
    time = np.arange(6000) / RATE
    assert recordings.find_first_wave(shaking() + 2e-4 * np.sin(time)) == pytest.approx(
        2000, abs=30
    )


def test_list_of_earthquakes(client, user, monkeypatch):
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    new = QUAKE | {"time": now.strftime("%Y-%m-%dT%H:%M:%S")}
    monkeypatch.setattr(
        scedc, "read_catalog", lambda year: [QUAKE, new] if year == now.year else []
    )
    assert client.get("/api/v1/earthquakes?days=7", headers=user.headers).json == [new]
    assert client.get("/api/v1/earthquakes?smallest=5", headers=user.headers).json == []
    assert client.get("/api/v1/earthquakes?days=0", headers=user.headers).status_code == 422
    assert client.get("/api/v1/earthquakes").status_code == 401


def test_estimate_for_an_earthquake(client, user, make_account, monkeypatch):
    monkeypatch.setattr("app.api.magnitudes.load_quakes", lambda: [QUAKE])
    station = {"network": "CI", "station": "ABC", "location": "--", "distance": 12.0}
    counts = shaking(1e5)[1500 : 1500 + LENGTH]
    monkeypatch.setattr(scedc, "read_event", lambda event: [(event | station, counts)])
    monkeypatch.setattr(scedc, "find_gain", lambda row: 1e9)
    answer = client.post(PAGE, json={"event": "123"}, headers=user.headers)
    assert answer.status_code == 201
    assert answer.json["official"] == 3.9
    assert answer.json["magnitude"] == answer.json["stations"][0]["magnitude"]

    page = f"{PAGE}/{answer.json['id']}"
    other = make_account("other@example.com")
    assert client.get(page, headers=other.headers).status_code == 404
    assert client.get(PAGE, headers=user.headers).json["total"] == 1
    assert client.get("/api/v1/dashboard", headers=user.headers).json["average_error"] is not None
    assert client.delete(page, headers=user.headers).status_code == 204
    assert client.get(page, headers=user.headers).status_code == 404


def test_unknown_earthquake(client, user, monkeypatch):
    monkeypatch.setattr("app.api.magnitudes.load_quakes", lambda: [QUAKE])
    assert client.post(PAGE, json={"event": "9"}, headers=user.headers).status_code == 404
    assert client.post(PAGE, json={"event": "../x"}, headers=user.headers).status_code == 422


def test_earthquake_without_recordings(monkeypatch):
    monkeypatch.setattr(scedc, "read_event", lambda event: [])
    with pytest.raises(AppError):
        recordings.check_earthquake(QUAKE)


def test_right_instrument_for_the_time(monkeypatch):
    old = {"location": "--", "from": "2000", "until": "2020-01-01T00:00:00", "gain": 1.0}
    new = {"location": "--", "from": "2020-01-01T00:00:00", "until": "2099", "gain": 2.0}
    monkeypatch.setattr(scedc, "read_gains", lambda station: [old, new])
    row = {"network": "CI", "station": "ABC", "location": "--", "time": "2025-01-02T03:04:05"}
    assert scedc.find_gain(row) == 2
    assert scedc.find_gain(row | {"location": "10"}) is None
