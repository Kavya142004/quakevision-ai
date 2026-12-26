"""Estimates the magnitude of an earthquake from the recording of one station.

A recording is 30 seconds of vertical ground speed in metres per second, 100 values per second. It
starts 5 seconds before the first wave.
"""

from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime

RATE, BEFORE, SECONDS = 100, 5, 30
LENGTH = RATE * SECONDS
FEATURES = [
    "largest_movement", "first_3_seconds", "noise", "time_of_largest", "duration", "frequency",
    "energy",
]  # fmt: skip


@cache
def load_magnitude_model() -> onnxruntime.InferenceSession:
    path = Path(__file__).parent / "artifacts" / "magnitude.onnx"
    return onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])


def calculate_features(speed: np.ndarray) -> list[float]:
    """Seven numbers for the simple models, which cannot read a recording."""
    speed = speed - speed[: (BEFORE - 1) * RATE].mean()
    wave = speed[BEFORE * RATE :]
    largest = max(np.abs(wave).max(), 1e-10)
    loud = np.flatnonzero(np.abs(wave) > largest * 0.2)
    spectrum = np.abs(np.fft.rfft(wave))
    frequencies = np.fft.rfftfreq(len(wave), 1 / RATE)
    return [
        np.log10(largest),
        np.log10(np.abs(wave[: 3 * RATE]).max() + 1e-10),
        np.log10(speed[: (BEFORE - 1) * RATE].std() + 1e-10),
        np.abs(wave).argmax() / RATE,
        (loud[-1] - loud[0]) / RATE,
        float((frequencies * spectrum).sum() / max(spectrum.sum(), 1e-20)),
        np.log10((wave**2).sum() + 1e-20),
    ]


def prepare(speed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The network gets the shape of the movement and the seven features.

    The shape is scaled to values from -1 to 1. The square root makes the small first waves visible
    next to the large later ones. The size of the movement is one of the features.
    """
    speed = np.atleast_2d(speed)
    features = np.array([calculate_features(s) for s in speed], np.float32)
    shape = speed - speed[:, : (BEFORE - 1) * RATE].mean(axis=1, keepdims=True)
    shape = shape / np.maximum(np.abs(shape).max(axis=1, keepdims=True), 1e-10)
    shape = np.sign(shape) * np.sqrt(np.abs(shape))
    return shape[..., None].astype(np.float32), features


def estimate(speed: np.ndarray) -> np.ndarray:
    """One magnitude per recording."""
    session = load_magnitude_model()
    names = [i.name for i in session.get_inputs()]
    return session.run(None, dict(zip(names, prepare(speed), strict=True)))[0][:, 0]
