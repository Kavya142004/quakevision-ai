"""Cuts out every building before and after the earthquakes of 6 February 2023 in Turkey.

    python -m ml.prepare_buildings <folder for downloads, about 5 GB>

- Satellite images: Maxar Open Data Program (CC BY-NC 4.0), about 0.3 to 0.9 metres per pixel.
- Destroyed buildings: marked by volunteers in OpenStreetMap, export of 19 March 2023 by the
  Humanitarian OpenStreetMap Team. All other buildings: their current export (both ODbL).

Each city is used for one job only. İslahiye is the test: the network never sees this city before.
"""

import json
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from sklearn.neighbors import NearestNeighbors

AMAZON = "https://s3.us-east-1.amazonaws.com"
DESTROYED = f"{AMAZON}/exports-stage.hotosm.org/hotosm_tur_destroyed_buildings_polygons_geojson_geojson_uid_36e153f5-3942-4430-9760-ff9ae5d796a9.zip"
BUILDINGS = f"{AMAZON}/production-raw-data-api/ISO3/TUR/buildings/polygons/hotosm_tur_buildings_polygons_geojson.zip"
IMAGES = "https://maxar-opendata.s3.amazonaws.com/events/Kahramanmaras-turkey-earthquake-23/ard/37"

# city: (images before, images after). A satellite looks from another angle every time, and tall houses lean to another
# side. So more passes are more training pictures, and at the end the answers of several passes are averaged.
PASSES = {
    "islahiye": (
        ["2022-12-27/10300100E0287700"],
        ["2023-02-07/1040010082698700", "2023-02-07/1050050044DE7E00", "2023-02-08/10300500D9F8D300", "2023-02-13/1040010083278E00"],
    ),
    "antakya": (
        ["2022-12-22/10300100DF6BFE00", "2021-09-27/10300500BFF95000"],
        ["2023-02-08/10300500D9F8D500", "2023-02-11/10300100E18CB600"],
    ),
    "adiyaman": (["2023-01-18/10300500D8F90C00"], ["2023-02-08/10300500D9F8CC00", "2023-02-28/1040010082651500"]),
    "nurdagi": (
        ["2019-09-06/1030010098640300", "2015-01-08/103001003C3E4500"],
        ["2023-02-07/1040010082698700", "2023-02-07/1050050044DE7E00", "2023-02-08/10300500D9F8D300", "2023-02-11/10300100E19A4400", "2023-02-28/10300100E2C66F00"],
    ),
    "villages": (
        ["2019-09-06/1030010098640300", "2015-01-08/103001003C3E4500"],
        ["2023-02-11/10300100E19A4400", "2023-02-28/10300100E2C66F00"],
    ),
    "kirikhan": (
        ["2022-12-27/10300100DF069700", "2021-09-27/10300500BFF94C00"],
        ["2023-02-08/10300500D9F8D400", "2023-02-12/10300100E26DC400"],
    ),
    "kahramanmaras": (
        ["2022-07-26/10300100D797E100"],
        ["2023-02-11/10300100E291D100", "2023-02-08/10300500D9F8D200", "2023-02-11/10300100E19A4400", "2023-02-28/10300100E3154100"],
    ),
}  # fmt: skip
TILES = {
    "031133023302": "antakya", "031133023303": "antakya", "031133023320": "antakya", "031133023321": "antakya",
    "031131332211": "adiyaman", "031131332210": "adiyaman", "031131332033": "adiyaman", "031131332032": "adiyaman",
    "031133012111": "nurdagi", "031133013000": "villages", "031133003131": "kirikhan", "031131233233": "kahramanmaras",
    "031133012301": "islahiye", "031133012123": "islahiye", "031133012310": "islahiye",
}  # fmt: skip
SPLITS = {"islahiye": "test", "kahramanmaras": "validation"}

PARTS = Path("ml/parts")
METRES, SIZE = 64, 128  # each picture shows 64 x 64 metres
NEAR = 150  # metres: volunteers looked at the houses next to a destroyed one
SAFE = 45  # metres: no ruin in the middle of a picture of an empty place
SURE = 60  # metres: in the villages they did not mark every ruin that is farther away
NEW_SINCE = 1_150_000_000  # OpenStreetMap numbers above this were added after the earthquake
to_metres = Transformer.from_crs(4326, 32637, always_xy=True)


def download(url: str, path: Path) -> Path:
    if not path.exists():
        part = path.with_suffix(".part")
        with httpx.stream("GET", url, timeout=60) as answer, part.open("wb") as file:
            answer.raise_for_status()
            for block in answer.iter_bytes():
                file.write(block)
        part.rename(path)
    return path


def read_destroyed(path: Path) -> list[dict]:
    archive = zipfile.ZipFile(path)
    name = next(n for n in archive.namelist() if "polygons" in n)
    return json.loads(archive.read(name))["features"]


def read_buildings(path: Path):
    """One building per line, so the file with 5.8 million buildings needs little memory."""
    archive = zipfile.ZipFile(path)
    with archive.open(next(n for n in archive.namelist() if n.endswith("geojson"))) as file:
        for line in file:
            if b'"osm_id"' in line and in_region(line):
                yield json.loads(line.decode().strip().rstrip(","))


def in_region(line: bytes) -> bool:
    found = re.search(rb"\[\s*(3[5-9]\.\d+),\s*(3[5-9]\.\d+)", line)
    return bool(found) and 35.9 < float(found[1]) < 38.5 and 36.0 < float(found[2]) < 38.0


def middle(feature: dict) -> tuple[float, float]:
    ring = feature["geometry"]["coordinates"]
    while isinstance(ring[0][0], list):
        ring = ring[0]
    return tuple(np.mean(ring, axis=0)[:2])


def make_table(features, destroyed: int) -> pd.DataFrame:
    rows = [(f["properties"]["osm_id"], *middle(f), destroyed) for f in features]
    table = pd.DataFrame(rows, columns=["id", "longitude", "latitude", "destroyed"])
    table["x"], table["y"] = to_metres.transform(table["longitude"], table["latitude"])
    return table


def cut(image, x: float, y: float) -> np.ndarray:
    half = METRES / 2
    window = from_bounds(x - half, y - half, x + half, y + half, image.transform)
    return image.read(
        [1, 2, 3], window=window, out_shape=(3, SIZE, SIZE), boundless=True,
        fill_value=0, resampling=Resampling.average,
    ).transpose(1, 2, 0)  # fmt: skip


def useful(picture: np.ndarray) -> bool:
    """False for places without data and for thick clouds."""
    empty = (picture.max(axis=2) == 0).mean()
    return empty < 0.05 and picture.std() > 12


def cut_tile(tile: str, buildings: pd.DataFrame, folder: Path) -> pd.DataFrame:
    """Saves the pictures of one tile in ml/parts. All tiles together would need too much memory."""
    city = TILES[tile]
    names = [name for part in PASSES[city] for name in part]
    images = {
        name: rasterio.open(download(f"{IMAGES}/{tile}/{name}-visual.tif", folder / f"{tile}-{name[11:]}.tif"))
        for name in names
    }  # fmt: skip
    # Tiles overlap a little. Their real size is 5000 metres.
    bounds = np.array([image.bounds[:2] for image in images.values()]).min(axis=0)
    left, bottom = (round(v / 5000) * 5000 for v in bounds)
    inside = buildings[
        buildings["x"].between(left, left + 4999.9)
        & buildings["y"].between(bottom, bottom + 4999.9)
    ]
    if city not in SPLITS:  # training: at most four standing houses for each destroyed one
        few = inside[inside["destroyed"] == 1]
        many = inside[inside["destroyed"] == 0]
        some = many.sample(min(len(many), 4 * len(few)), random_state=1)
        inside = pd.concat([few, some, add_empty_places(few, many)])
    befores, afters = PASSES[city]
    rows, pictures = [], []
    for row in inside.itertuples(index=False):
        old = [
            picture
            for picture in (cut(images[name], row.x, row.y) for name in befores)
            if useful(picture)
        ]
        if not old:
            continue
        for number, name in enumerate(afters):
            new = cut(images[name], row.x, row.y)
            if useful(new):
                rows.append(
                    row._asdict() | {"city": city, "image": name[11:], "contrast": new.std()}
                )
                pictures.append((old[number % len(old)], new))
    print(tile, city, len(rows), flush=True)
    np.save(PARTS / f"{tile}.npy", np.array(pictures, np.uint8))
    return pd.DataFrame(rows).assign(tile=tile, number=range(len(rows)))


def add_empty_places(few: pd.DataFrame, many: pd.DataFrame) -> pd.DataFrame:
    """Gardens, streets and fields next to standing houses. Without them the network does not know how to
    answer for a place without a building, and the app could not scan a whole area."""
    luck = np.random.default_rng(1)
    places = many.sample(min(len(many), len(few)), random_state=2)
    angle, distance = luck.uniform(0, 2 * np.pi, len(places)), luck.uniform(15, 40, len(places))
    places = places.assign(
        id=-places["id"],
        x=places["x"] + distance * np.cos(angle),
        y=places["y"] + distance * np.sin(angle),
    )
    ruins = NearestNeighbors(n_neighbors=1).fit(few[["x", "y"]].to_numpy())
    return places[ruins.kneighbors(places[["x", "y"]].to_numpy())[0][:, 0] > SAFE]


def choose_buildings(destroyed: pd.DataFrame, others: pd.DataFrame) -> pd.DataFrame:
    """Standing houses near a destroyed one. Far away nobody may have looked at them."""
    others = others[(others["id"] < NEW_SINCE) & ~others["id"].isin(destroyed["id"])]
    points = destroyed[["x", "y"]].to_numpy()
    nearest = NearestNeighbors(n_neighbors=1).fit(points)
    distance = nearest.kneighbors(others[["x", "y"]].to_numpy())[0][:, 0]
    return pd.concat([destroyed, others[(distance > 8) & (distance < NEAR)]])


def add_splits(rows: pd.DataFrame) -> pd.DataFrame:
    """Kahramanmaras has only large blocks, so a quarter of the small town Nurdagi helps to validate.

    Pictures on the border would show the same place in training and validation. They are removed.
    """
    rows["split"] = rows["city"].map(SPLITS).fillna("training")
    small_town = rows["city"] == "nurdagi"
    border = rows[small_town & (rows["destroyed"] == 1)]["x"].quantile(0.25)
    rows.loc[small_town & (rows["x"] < border), "split"] = "validation"
    keep = ~(small_town & ((rows["x"] - border).abs() < METRES / 2)).to_numpy()
    return rows[keep].reset_index(drop=True)


def clean(rows: pd.DataFrame) -> pd.DataFrame:
    """Removes clouds and doubtful "standing" houses from the validation part.

    This part decides about the limit, so its labels must be good. The test city stays as it is.
    With cleaned training houses the network was not better, so they stay as they are, too.
    """
    keep = np.ones(len(rows), bool)
    for _, city in rows[rows["split"] == "validation"].groupby("city"):
        ruins = NearestNeighbors(n_neighbors=1).fit(city[city["destroyed"] == 1][["x", "y"]])
        distance = ruins.kneighbors(city[["x", "y"]])[0][:, 0]
        clouds = (city["contrast"] < 25).to_numpy()
        keep[city.index] = (distance <= SURE) & ~clouds
    return rows[keep].reset_index(drop=True)


def main() -> None:
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    destroyed = make_table(read_destroyed(download(DESTROYED, folder / "destroyed.zip")), 1)
    others = make_table(read_buildings(download(BUILDINGS, folder / "buildings.zip")), 0)
    buildings = choose_buildings(destroyed, others)
    print(len(destroyed), "destroyed,", len(buildings) - len(destroyed), "standing", flush=True)
    PARTS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        rows = pd.concat(pool.map(lambda tile: cut_tile(tile, buildings, folder), TILES))
    rows = clean(add_splits(rows.reset_index(drop=True)))
    pictures = np.lib.format.open_memmap(
        "ml/buildings.npy", "w+", np.uint8, (len(rows), 2, SIZE, SIZE, 3)
    )
    for tile, part in rows.groupby("tile"):
        pictures[part.index] = np.load(PARTS / f"{tile}.npy", mmap_mode="r")[part["number"]]
    rows.drop(columns=["tile", "number", "contrast"]).to_csv("ml/buildings.csv", index=False)
    print(rows.groupby(["split", "city", "image", "destroyed"]).size().unstack())


if __name__ == "__main__":
    main()
