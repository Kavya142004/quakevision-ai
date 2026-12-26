"""Compares a building in two satellite pictures and says how likely it was destroyed."""

import json
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import onnxruntime

SIZE = 128  # pixels, the picture shows 64 x 64 metres
ARTIFACTS = Path(__file__).parent / "artifacts"


@cache
def load_damage_model() -> onnxruntime.InferenceSession:
    return onnxruntime.InferenceSession(
        ARTIFACTS / "damage.onnx", providers=["CPUExecutionProvider"]
    )


@cache
def load_model_card() -> dict:
    return json.loads((ARTIFACTS / "model_card.json").read_text())


def destroyed_probability(before: np.ndarray, after: np.ndarray) -> float:
    """Both pictures as RGB arrays that show the same place."""
    session = load_damage_model()
    pair = [
        cv2.resize(p, (SIZE, SIZE), interpolation=cv2.INTER_AREA)[None].astype(np.float32)
        for p in (before, after)
    ]
    return float(ask_network(session, *pair)[0])


def ask_network(session, before: np.ndarray, after: np.ndarray, turns: int = 4) -> np.ndarray:
    """Turns the pictures (up to four times) and takes the average, which is a little more reliable."""
    names = [i.name for i in session.get_inputs()]
    answers = []
    for turn in range(turns):
        turned = [np.rot90(p, turn, (1, 2)).copy() for p in (before, after)]
        answers.append(session.run(None, dict(zip(names, turned, strict=True)))[0][:, 0])
    return np.mean(answers, axis=0)
