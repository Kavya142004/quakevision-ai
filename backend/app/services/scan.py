"""Looks for destroyed buildings in two pictures of a whole area, without a list of the buildings.

1. Two flights never show exactly the same place, so the second picture is moved onto the first one.
2. A window of 64 metres moves over the area, and the network compares both pictures in every window.
"""

import cv2
import numpy as np

from app.ml.damage import SIZE, ask_network, load_damage_model

METRES = 64  # the window of the network
STEP = 22  # metres between two windows. The network judges the middle 44 metres
SCALE = SIZE / METRES  # pixels per metre
MIN_WIDTH, MAX_WIDTH = 100, 600  # metres
MIN_MATCHES = 25
BATCH = 32


class ScanError(Exception):
    """The pictures cannot be compared. The message is shown to the user."""


def align(before: np.ndarray, after: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Finds the same corners in both pictures and moves the second picture onto the first one.

    Returns the moved picture and a mask of the pixels that exist in both.
    """
    orb = cv2.ORB_create(6000)
    gray = [cv2.cvtColor(p, cv2.COLOR_RGB2GRAY) for p in (before, after)]
    (places, looks), (new_places, new_looks) = (orb.detectAndCompute(g, None) for g in gray)
    if looks is None or new_looks is None:
        raise ScanError("The pictures have too few details to compare them.")
    matches = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(new_looks, looks)
    if len(matches) < MIN_MATCHES:
        raise ScanError("The pictures do not show the same place.")
    source = np.float32([new_places[m.queryIdx].pt for m in matches])
    target = np.float32([places[m.trainIdx].pt for m in matches])
    # Many matches are wrong after an earthquake. RANSAC finds the movement on which most corners agree.
    move, good = cv2.estimateAffinePartial2D(source, target, ransacReprojThreshold=5)
    if move is None or good.sum() < MIN_MATCHES or not 0.7 < np.hypot(*move[0, :2]) < 1.4:
        raise ScanError("The pictures do not show the same place.")
    size = before.shape[1::-1]
    moved = cv2.warpAffine(after, move, size, flags=cv2.INTER_AREA)
    mask = cv2.warpAffine(np.ones(after.shape[:2], np.uint8), move, size)
    return moved, mask


def scan(before: np.ndarray, after: np.ndarray, width: float) -> dict:
    """`width` is the width of the first picture in metres. Both pictures are RGB."""
    scale = width * SCALE / before.shape[1]
    before = cv2.resize(before, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    if min(before.shape[:2]) < SIZE:
        raise ScanError(f"The area has to be at least {METRES} metres wide and high.")
    share = before.shape[1] / after.shape[1]
    after = cv2.resize(after, None, fx=share, fy=share, interpolation=cv2.INTER_AREA)
    after, mask = align(before, after)

    step = round(STEP * SCALE)
    height, wide = before.shape[:2]
    corners = [
        (x, y)
        for y in range(0, height - SIZE + 1, step)
        for x in range(0, wide - SIZE + 1, step)
        if mask[y : y + SIZE, x : x + SIZE].mean() > 0.95
    ]
    if not corners:
        raise ScanError("The two pictures have no common area.")
    windows = [
        np.stack([p[y : y + SIZE, x : x + SIZE] for x, y in corners]).astype(np.float32)
        for p in (before, after)
    ]
    session = load_damage_model()
    answers = np.concatenate(
        [
            ask_network(session, *(w[i : i + BATCH] for w in windows), turns=1)
            for i in range(0, len(corners), BATCH)
        ]
    )
    cells = [
        {
            "x": round((x + SIZE / 2) / wide, 4),
            "y": round((y + SIZE / 2) / height, 4),
            "probability": round(float(answer), 4),
        }
        for (x, y), answer in zip(corners, answers, strict=True)
    ]
    return {"before": before, "after": after, "cells": cells, "cell": step / wide}
