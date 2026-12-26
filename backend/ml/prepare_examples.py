"""Saves a few recordings of the test years for the demo data, the tests and the Gradio demo.

python -m ml.prepare_examples
"""

import json
from pathlib import Path

import numpy as np
import obspy
import pandas as pd

from app.ml.magnitude import RATE, estimate
from app.services import scedc
from app.services.recordings import describe

WANTED = (2.3, 3.1, 3.8, 4.6, 5.2)  # magnitudes


def main() -> None:
    rows = pd.read_csv("ml/quakes.csv", dtype={"event": str, "location": str})
    counts = np.load("ml/quakes.npz")["counts"]
    recent = rows[rows["time"] >= "2023"]
    complete = recent.groupby("event").filter(lambda e: len(e) == 5)
    chosen = []
    for wanted in WANTED:
        nearest = (complete["magnitude"] - wanted).abs().idxmin()
        chosen.append(complete.loc[nearest, "event"])
    part = rows[rows["event"].isin(chosen)]
    part.to_csv("app/data/examples.csv", index=False)
    np.savez_compressed("app/data/examples.npz", counts=counts[part.index])
    print(part.groupby("event")["magnitude"].first())

    # The recording on the start page.
    place = part.index[(part["event"] == chosen[2])][0]
    row, speed = part.loc[place], counts[place] / part.loc[place, "gain"]
    drawn = describe(
        f"{row['network']}.{row['station']}", speed, estimate(speed)[0], row["distance"]
    )
    Path("../frontend/src/lib/example-recording.json").write_text(
        json.dumps(drawn | {"official": float(row["magnitude"])})
    )

    # A longer recording as a file, to try the upload. It has 20 quiet seconds before the wave.
    row = part[part["event"] == chosen[4]].sort_values("distance").iloc[0].to_dict()
    url = f"event_waveforms/{scedc.folder(row)}.ms"
    size = int(scedc.client.head(f"{scedc.BUCKET}/{url}").headers["content-length"])
    data = scedc.read_recording(url, row, row, size // scedc.RECORD, {}, before=20, seconds=60)
    trace = obspy.Trace(data)
    trace.stats.update({"network": row["network"], "station": row["station"], "channel": "HHZ"})
    trace.stats.sampling_rate = RATE
    trace.stats.starttime = obspy.UTCDateTime(row["time"]) + row["p_time"] - 20
    trace.write("../frontend/public/example.mseed", format="MSEED")
    print("example.mseed: magnitude", row["magnitude"], "gain", row["gain"])


if __name__ == "__main__":
    main()
