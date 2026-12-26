"""Turns recordings into magnitudes, for earthquakes of the catalog and for uploaded files."""

import io
from statistics import median

import numpy as np
import obspy
from obspy.signal.filter import highpass
from obspy.signal.trigger import classic_sta_lta

from app.core.errors import AppError
from app.ml.magnitude import BEFORE, LENGTH, RATE, SECONDS, estimate
from app.services import scedc

PLOT_POINTS = 300
FASTEST = 5  # metres per second, no earthquake shakes the ground faster


def make_plot(speed: np.ndarray) -> list[list[float]]:
    """Lowest and highest value of every tenth of a second, from -1 to 1, for the drawing."""
    speed = speed - speed.mean()
    parts = (speed / max(np.abs(speed).max(), 1e-12)).reshape(PLOT_POINTS, -1)
    return np.stack([parts.min(axis=1), parts.max(axis=1)], axis=1).round(3).tolist()


def describe(station: str, speed: np.ndarray, magnitude: float, distance: float | None) -> dict:
    return {
        "station": station,
        "distance": distance,
        "magnitude": round(float(magnitude), 2),
        "largest": float(np.abs(speed - speed.mean()).max()),
        "plot": make_plot(speed),
    }


def check_earthquake(event: dict) -> list[dict]:
    """Downloads up to five recordings of an earthquake and estimates a magnitude for each."""
    results = []
    for row, counts in scedc.read_event(event):
        gain = scedc.find_gain(row)
        if gain:
            speed = counts / gain
            name = f"{row['network']}.{row['station']}"
            results.append(describe(name, speed, estimate(speed)[0], row["distance"]))
    if not results:
        raise AppError(
            "There is no recording of this earthquake yet. They appear after some days, so try an older one."
        )
    return results


def find_first_wave(speed: np.ndarray) -> int | None:
    """STA/LTA: the moment when one second is much louder than the ten seconds before.

    The filter removes slow movements below 1 Hz, for example from the sea. They hide small waves.
    """
    fast = highpass(speed, 1, RATE)
    ratio = classic_sta_lta(fast, RATE, 10 * RATE)
    peak = int(ratio.argmax())  # the clearest jump, smaller ones can be steps or cars
    if ratio[peak] < 4:
        return None
    quiet = np.flatnonzero(ratio[:peak] < 4)
    return int(quiet[-1]) + 1 if len(quiet) else 0


def check_file(data: bytes, gain: float) -> list[dict]:
    """Every vertical channel in a miniSEED or SAC file."""
    try:
        stream = obspy.read(io.BytesIO(data))
    except Exception as error:
        raise AppError("Use a miniSEED or SAC file.") from error
    results = []
    for trace in stream.select(component="Z")[:5]:
        trace = trace.copy().detrend("constant")
        if trace.stats.sampling_rate < 40 or trace.stats.npts > 400 * 3600:
            continue
        if trace.stats.sampling_rate != RATE:
            trace.resample(RATE)
        speed = trace.data.astype(float) / gain
        wave = find_first_wave(speed) if len(speed) >= LENGTH else None
        if wave is None:
            continue
        start = max(wave - BEFORE * RATE, 0)
        part = speed[start : start + LENGTH]
        if np.abs(part).max() > FASTEST:
            raise AppError(
                "The values are too large for metres per second. Enter the sensitivity of the "
                "instrument (counts per metre per second)."
            )
        if len(part) == LENGTH:
            name = f"{trace.stats.network}.{trace.stats.station}".strip(".") or "Station"
            results.append(describe(name, part, estimate(part)[0], None))
    if not results:
        raise AppError(
            f"No earthquake found. The file needs a vertical channel, 10 quiet seconds before the "
            f"first wave and {SECONDS - BEFORE} seconds after it."
        )
    return results


def middle_magnitude(stations: list[dict]) -> float:
    return round(median(s["magnitude"] for s in stations), 2)
