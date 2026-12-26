"""Recordings of earthquakes from the Southern California Earthquake Data Center (SCEDC).

Public bucket on AWS, no account needed: https://scedc.caltech.edu/data/cloud.html
Please cite: SCEDC (2013), doi:10.7909/C3WD3xH1

One file per earthquake holds the recordings of all stations, often more than 50 MB. The records are
sorted by station, so a binary search finds a station with a few small requests.
"""

import io
import logging
import time
import warnings
from xml.etree import ElementTree

import httpx
import numpy as np
import obspy

from app.ml.magnitude import BEFORE, RATE, SECONDS

BUCKET = "https://scedc-pds.s3.us-west-2.amazonaws.com"
RECORD = 512  # bytes of one miniSEED record
STATIONS = 5  # per earthquake
client = httpx.Client(timeout=20, limits=httpx.Limits(max_connections=64))
logger = logging.getLogger(__name__)
warnings.filterwarnings("ignore", module="obspy")


def get(path: str, **options) -> httpx.Response:
    """The server drops a connection now and then, so we try three times."""
    for attempt in range(3):
        try:
            return client.get(f"{BUCKET}/{path}", **options)
        except httpx.HTTPError:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def read_catalog(year: int) -> list[dict]:
    rows = []
    for line in get(f"earthquake_catalogs/SCEC_DC/{year}.catalog").text.split("\n"):
        parts = line.split()
        if line.startswith("#") or len(parts) < 12 or parts[2] != "eq" or parts[3] != "l":
            continue
        rows.append(
            {"event": parts[10], "time": f"{parts[0].replace('/', '-')}T{parts[1]}",
             "magnitude": float(parts[4]), "latitude": float(parts[6]),
             "longitude": float(parts[7]), "depth": float(parts[8])}
        )  # fmt: skip
    return rows


def folder(event: dict) -> str:
    day = obspy.UTCDateTime(event["time"])
    return f"{day.year}/{day.year}_{day.julday:03d}/{event['event']}"


def read_arrivals(event: dict) -> list[dict]:
    """Stations with an exact time of the first wave, from the phase file of the analysts."""
    answer = get(f"event_phases/{folder(event)}.phase")
    if answer.status_code != 200:
        return []
    stations = {}
    for line in answer.text.split("\n")[1:]:
        p = line.split()
        if len(p) < 13 or p[0] not in ("CI", "AZ") or p[2][:2] != "HH" or p[7] != "P":
            continue
        stations[p[1]] = {"network": p[0], "station": p[1], "location": p[3],
                          "distance": float(p[11]), "p_time": float(p[12])}  # fmt: skip
    near = sorted(stations.values(), key=lambda s: s["distance"])
    return [s for s in near if s["distance"] < 150]


def record_name(url: str, number: int, cache: dict) -> str:
    """Network, station, location and channel of one record, for example CI PASC 00 HHZ."""
    if number not in cache:
        start = number * RECORD
        head = get(url, headers={"Range": f"bytes={start}-{start + 19}"}).content
        cache[number] = (
            f"{head[18:20].decode():2}{head[8:13].decode()}{head[13:15].decode()}{head[15:18].decode()}"
        )
    return cache[number]


def first_record(url: str, name: str, count: int, cache: dict) -> int:
    low, high = 0, count
    while low < high:
        middle = (low + high) // 2
        if record_name(url, middle, cache) < name:
            low = middle + 1
        else:
            high = middle
    return low


def read_recording(
    url: str, event: dict, station: dict, count: int, cache: dict, before=BEFORE, seconds=SECONDS
):  # fmt: skip
    """30 seconds of the vertical channel, still in counts of the instrument."""
    location = "  " if station["location"] == "--" else station["location"]
    name = f"{station['network']:2}{station['station']:5}{location}HHZ"
    start = first_record(url, name, count, cache)
    if start >= count or record_name(url, start, cache) != name:
        return None
    # 300 records are more than one recording. We throw away what belongs to the next channel.
    size = min(300, count - start) * RECORD
    span = f"bytes={start * RECORD}-{start * RECORD + size - 1}"
    data = get(url, headers={"Range": span}).content
    stream = obspy.read(io.BytesIO(data), format="MSEED")
    stream = stream.select(station=station["station"], channel="HHZ").merge()
    trace = stream[0]
    if len(stream) != 1 or np.ma.is_masked(trace.data) or trace.stats.sampling_rate != RATE:
        return None
    begin = obspy.UTCDateTime(event["time"]) + station["p_time"] - before
    part = trace.slice(begin, begin + seconds)
    if len(part) < seconds * RATE:
        return None
    return part.data[: seconds * RATE].astype(np.int32)


def read_event(event: dict) -> list[tuple[dict, np.ndarray]]:
    result = []
    try:
        stations = read_arrivals(event)
        if not stations:
            return []
        url = f"event_waveforms/{folder(event)}.ms"
        size = int(client.head(f"{BUCKET}/{url}").headers.get("content-length", 0))
        cache = {}
        for station in stations:
            data = read_recording(url, event, station, size // RECORD, cache)
            if data is not None:
                result.append((event | station, data))
            if len(result) == STATIONS:
                break
    except (httpx.HTTPError, ValueError, TypeError, UnicodeDecodeError) as error:
        logger.warning("Earthquake %s: %s", event["event"], type(error).__name__)
    return result


def read_gains(station: tuple[str, str]) -> list[dict]:
    """Counts per metre per second, from the public description of a station (StationXML)."""
    network, name = station
    answer = get(f"FDSNstationXML/{network}/{network}_{name}.xml")
    if answer.status_code != 200:
        return []
    space = "{http://www.fdsn.org/xml/station/1}"
    rows = []
    for channel in ElementTree.fromstring(answer.content).iter(f"{space}Channel"):
        value = channel.find(f"{space}Response/{space}InstrumentSensitivity/{space}Value")
        if channel.get("code") == "HHZ" and value is not None:
            rows.append(
                {"network": network, "station": name,
                 "location": channel.get("locationCode").strip() or "--",
                 "from": channel.get("startDate")[:19], "until": channel.get("endDate", "2099")[:19],
                 "gain": float(value.text)}
            )  # fmt: skip
    return rows


def find_gain(row: dict) -> float | None:
    """The instrument of a station can change, so the time must fit too."""
    for gain in read_gains((row["network"], row["station"])):
        if gain["location"] == row["location"] and gain["from"] <= row["time"] < gain["until"]:
            return gain["gain"]
    return None
