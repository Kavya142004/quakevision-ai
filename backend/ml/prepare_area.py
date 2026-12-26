"""Makes the map of the test city for the app: two satellite pictures and all buildings.

    python -m ml.prepare_area <folder of prepare_buildings>

Run it after train_damage. The network never saw this city in training.
"""

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.transform import from_bounds
from rasterio.warp import reproject, transform_bounds

from ml.prepare_buildings import PASSES, TILES

METRES, STEPS = 400, 40  # size of the example for the scan, and how the best place is searched
OTHER_FLIGHT = 3  # index in PASSES: the scan example shows six days later, from another angle

WEST, SOUTH, EAST, NORTH = 36.6225, 37.0145, 36.6407, 37.0305
WIDTH = 3400  # pixels, about 0.48 metres each


def draw(paths: list[Path], file: Path) -> None:
    """Cuts the area out of the tiles and turns it into the projection of web maps."""
    box = transform_bounds(4326, 32637, WEST, SOUTH, EAST, NORTH, densify_pts=21)
    mosaic, place = merge(paths, bounds=box, indexes=[1, 2, 3])
    web = transform_bounds(4326, 3857, WEST, SOUTH, EAST, NORTH)
    height = round(WIDTH * (web[3] - web[1]) / (web[2] - web[0]))
    picture = np.zeros((3, height, WIDTH), np.uint8)
    reproject(
        mosaic, picture, src_transform=place, src_crs=32637, dst_crs=3857,
        dst_transform=from_bounds(*web, WIDTH, height), resampling=Resampling.average,
    )  # fmt: skip
    cv2.imwrite(str(file), picture.transpose(1, 2, 0)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 72])
    print(file, picture.shape, file.stat().st_size // 1000, "KB")


def save_scan_example(rows: pd.DataFrame, files: list[list[Path]]) -> None:
    """Two pictures of the place with the most ruins, as different as two real flights are."""
    ruins = rows[rows["destroyed"] == 1][["x", "y"]].to_numpy()
    half = METRES / 2
    inside = [(np.abs(ruins - ruin) < half).all(axis=1).sum() for ruin in ruins]
    x, y = ruins[int(np.argmax(inside))]
    print("scan example with", max(inside), "ruins")
    for name, paths in zip(("before", "after"), files, strict=True):
        picture, _ = merge(
            paths, bounds=(x - half, y - half, x + half, y + half), indexes=[1, 2, 3]
        )
        file = f"../frontend/public/scan-{name}.jpg"
        cv2.imwrite(file, picture.transpose(1, 2, 0)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(file, picture.shape)


def save_examples(rows: pd.DataFrame) -> None:
    """Pictures for the start page and one pair of pictures to try the comparison."""
    pictures = np.load("ml/buildings.npy", mmap_mode="r")
    ruin = rows[rows["destroyed"] == 1].sort_values("probability").iloc[-1]
    web = transform_bounds(4326, 3857, WEST, SOUTH, EAST, NORTH)
    x, y = transform_bounds(4326, 3857, *ruin[["longitude", "latitude"] * 2])[:2]
    for number, name in enumerate(("before", "after")):
        example = cv2.resize(
            pictures[ruin["place"], number][..., ::-1], (384, 384), interpolation=cv2.INTER_CUBIC
        )
        cv2.imwrite(f"../frontend/public/example-{name}.jpg", example)
        area = cv2.imread(f"../frontend/public/area-{name}.jpg")
        column = round((x - web[0]) / (web[2] - web[0]) * area.shape[1]) - 400
        row = round((web[3] - y) / (web[3] - web[1]) * area.shape[0]) - 300
        column = int(np.clip(column, 0, area.shape[1] - 800))
        row = int(np.clip(row, 0, area.shape[0] - 600))
        cv2.imwrite(
            f"../frontend/public/landing-{name}.jpg", area[row : row + 600, column : column + 800]
        )


def main() -> None:
    folder = Path(sys.argv[1])
    tiles = [name for name, city in TILES.items() if city == "islahiye"]
    (before,), afters = PASSES["islahiye"]
    after = afters[0]

    def files(image: str) -> list[Path]:
        return [folder / f"{tile}-{image[11:]}.tif" for tile in tiles]

    draw(files(before), Path("../frontend/public/area-before.jpg"))
    draw(files(after), Path("../frontend/public/area-after.jpg"))

    rows = pd.read_csv("ml/buildings.csv")
    rows["place"] = rows.index  # in buildings.npy
    rows = rows[(rows["split"] == "test") & (rows["image"] == after[11:])].set_index("id")
    answers = pd.read_csv("ml/test_answers.csv", index_col="id")["answer"].round(4)
    rows = rows.join(answers.rename("probability"), how="inner").reset_index()
    rows = rows[rows["longitude"].between(WEST, EAST) & rows["latitude"].between(SOUTH, NORTH)]
    area = {
        "name": "İslahiye, Türkiye",
        "bounds": [[SOUTH, WEST], [NORTH, EAST]],
        "before": before[:10],
        "after": after[:10],
    }
    Path("app/data").mkdir(exist_ok=True)
    Path("app/data/area.json").write_text(json.dumps(area, ensure_ascii=False, indent=1))
    columns = ["id", "longitude", "latitude", "probability", "destroyed"]
    rows[columns].round(6).to_csv("app/data/buildings.csv", index=False)
    print(len(rows), "buildings,", rows["destroyed"].sum(), "destroyed")
    save_examples(rows)
    save_scan_example(rows, [files(before), files(afters[OTHER_FLIGHT])])


if __name__ == "__main__":
    main()
