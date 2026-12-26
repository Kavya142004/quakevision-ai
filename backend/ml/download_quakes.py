"""Downloads real earthquake recordings with their magnitude (see app/services/scedc.py).

    python -m ml.download_quakes

Every 200 earthquakes are saved in ml/parts. Start the script again to continue after a problem.
"""

import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from app.services.scedc import read_catalog, read_event, read_gains

YEARS = range(2010, 2026)
# Large earthquakes are rare, so we take all of them and only a part of the small ones.
WANTED = [(1.5, 2.0, 700), (2.0, 2.5, 700), (2.5, 3.0, 700), (3.0, 3.5, 700), (3.5, 8.0, 5000)]


def choose_events() -> list[dict]:
    with ThreadPoolExecutor(8) as pool:
        rows = [row for part in pool.map(read_catalog, YEARS) for row in part]
    rng = random.Random(1)
    chosen = []
    for low, high, count in WANTED:
        group = [r for r in rows if low <= r["magnitude"] < high]
        chosen += rng.sample(group, min(count, len(group)))
    rng.shuffle(chosen)
    return chosen


def download_part(events: list[dict], path: Path, pool: ThreadPoolExecutor) -> None:
    found = [item for part in pool.map(read_event, events) for item in part]
    rows = pd.DataFrame([row for row, _ in found]).to_json(orient="records")
    np.savez_compressed(path, counts=np.stack([data for _, data in found]), rows=rows)


def main() -> None:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    events = choose_events()[:limit]
    print(len(events), "earthquakes", flush=True)
    parts = Path("ml/parts")
    parts.mkdir(exist_ok=True)
    with ThreadPoolExecutor(48) as pool:
        for start in range(0, len(events), 200):
            path = parts / f"{start:05}.npz"
            if not path.exists():
                download_part(events[start : start + 200], path, pool)
                print(path.name, flush=True)
        files = [np.load(path) for path in sorted(parts.glob("*.npz"))]
        rows = pd.concat([pd.DataFrame(json.loads(str(f["rows"]))) for f in files])
        counts = np.concatenate([f["counts"] for f in files])
        rows["number"] = range(len(rows))
        stations = sorted(set(zip(rows["network"], rows["station"], strict=True)))
        gains = pd.DataFrame([g for part in pool.map(read_gains, stations) for g in part])
    # The instrument of a station can change, so the time must fit too.
    rows = rows.merge(gains, on=["network", "station", "location"])
    rows = rows[(rows["from"] <= rows["time"]) & (rows["time"] < rows["until"])]
    rows = rows.drop_duplicates("number").drop(columns=["from", "until"])
    np.savez_compressed("ml/quakes.npz", counts=counts[rows["number"]])
    rows.drop(columns="number").to_csv("ml/quakes.csv", index=False)
    print(len(rows), "recordings of", rows["event"].nunique(), "earthquakes")


if __name__ == "__main__":
    main()
