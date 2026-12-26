"""Trains the network that compares a building before and after an earthquake.

    python -m ml.train_damage
    python -m ml.train_damage evaluate    only exports and measures the finished network

One EfficientNetV2-B0 (ImageNet weights) looks at both pictures. The network then gets the features of the
picture after the earthquake and the difference to the picture before it.

Only the middle of the picture counts. The first version used the average of the whole picture and
often called a building destroyed because the house next to it had collapsed.

Several satellites flew over each city. Every pass is a training picture of its own, and in the test the
answers of all passes over one building are averaged.
"""

import json
import sys
from datetime import date
from pathlib import Path

import keras
import numpy as np
import onnx
import pandas as pd
import tensorflow as tf
from keras import layers
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

from app.ml.damage import SIZE, ask_network, load_damage_model

ARTIFACTS = Path("app/ml/artifacts")
STEPS = (("new layers", 1, 1e-3), ("all layers", 6, 2e-4))  # name, epochs, learning rate
MIDDLE, ZOOMED = 88, 160  # pixels
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)  # of the ImageNet pictures


def build_model() -> tuple[keras.Model, keras.Model]:
    base = keras.applications.EfficientNetV2B0(
        input_shape=(ZOOMED, ZOOMED, 3), include_top=False, include_preprocessing=False
    )
    # The colors as the start weights know them. The same layer inside of the network cannot be exported.
    colors = layers.Rescaling(
        [1 / 255 / d for d in STD], [-m / d for m, d in zip(MEAN, STD, strict=True)]
    )
    before = keras.Input((SIZE, SIZE, 3), name="before")
    after = keras.Input((SIZE, SIZE, 3), name="after")

    def describe(picture):
        x = layers.Cropping2D((SIZE - MIDDLE) // 2)(picture)  # 44 x 44 metres around the building
        x = layers.Resizing(ZOOMED, ZOOMED)(x)
        x = layers.Cropping2D(1)(base(colors(x)))  # 5 x 5 places, the outer ones are the neighbours
        return layers.GlobalAveragePooling2D()(x)

    old, new = describe(before), describe(after)
    x = layers.Concatenate()([new, layers.Subtract()([new, old])])
    x = layers.Dropout(0.4)(x)
    x = layers.Dense(64, activation="relu")(x)
    x = layers.Dropout(0.3)(x)
    return keras.Model([before, after], layers.Dense(1, activation="sigmoid")(x)), base


def change(pair, label):
    """The same turn for both pictures, but different light: each satellite flight is different."""
    pair = tf.image.rot90(pair, tf.random.uniform([], 0, 4, tf.int32))
    pair = tf.image.random_flip_left_right(pair)
    pictures = []
    for picture in tf.unstack(tf.cast(pair, tf.float32)):
        moved = tf.image.resize_with_crop_or_pad(picture, SIZE + 8, SIZE + 8)
        picture = tf.image.random_crop(moved, (SIZE, SIZE, 3))
        picture = tf.image.random_brightness(picture, 25)
        picture = tf.image.random_contrast(picture, 0.7, 1.4)
        picture = tf.image.random_saturation(picture, 0.6, 1.3)
        pictures.append(tf.clip_by_value(picture, 0, 255))
    return tuple(pictures), label


def balanced(
    pictures: np.ndarray, labels: np.ndarray, rows: np.ndarray
) -> tuple[tf.data.Dataset, int]:
    """Every batch has as many destroyed as standing buildings. The pictures stay on the disk (4 GB)."""

    def one_class(value: int) -> tf.data.Dataset:
        places = rows[labels[rows] == value]
        data = tf.data.Dataset.from_tensor_slices(places).shuffle(len(places)).repeat()
        return data.map(
            lambda i: (tf.numpy_function(lambda k: pictures[k], [i], tf.uint8), float(value))
        )

    data = tf.data.Dataset.sample_from_datasets([one_class(0), one_class(1)], [0.5, 0.5])
    data = data.map(lambda p, y: (tf.ensure_shape(p, (2, SIZE, SIZE, 3)), y))
    data = data.map(change, tf.data.AUTOTUNE).batch(32).prefetch(4)
    return data, 2 * int((labels[rows] == 1).sum()) // 32


def in_order(pictures: np.ndarray, labels: np.ndarray, rows: np.ndarray) -> tf.data.Dataset:
    def read(i, label):
        pair = tf.numpy_function(lambda k: pictures[k].astype(np.float32), [i], tf.float32)
        pair = tf.ensure_shape(pair, (None, 2, SIZE, SIZE, 3))
        return (pair[:, 0], pair[:, 1]), label

    data = tf.data.Dataset.from_tensor_slices((rows, labels[rows].astype(np.float32)))
    return data.batch(64).map(read).prefetch(1)


def combine(rows: pd.DataFrame, answers: np.ndarray) -> pd.DataFrame:
    """One line per building: the mean of the answers of all passes."""
    table = rows.assign(answer=answers).groupby("id", sort=False)
    return table.agg(
        destroyed=("destroyed", "first"), answer=("answer", "mean"), passes=("image", "size")
    )


def measure(truth: np.ndarray, answer: np.ndarray, limit: float) -> dict:
    alarm = answer >= limit
    found = int((alarm & (truth == 1)).sum())
    return {
        "buildings": len(truth),
        "destroyed": int(truth.sum()),
        "auc": round(float(roc_auc_score(truth, answer)), 4),
        "average_precision": round(float(average_precision_score(truth, answer)), 4),
        "found": round(found / int(truth.sum()), 4),
        "right_alarms": round(found / max(int(alarm.sum()), 1), 4),
        "accuracy": round(float((alarm == (truth == 1)).mean()), 4),
    }


def train(data: tf.data.Dataset, steps: int, check: tf.data.Dataset) -> None:
    """The epoch with the best answers for the validation buildings stays in ml/damage.keras."""
    model, base = build_model()
    best = keras.callbacks.ModelCheckpoint(
        "ml/damage.keras", monitor="val_auc", mode="max", save_best_only=True
    )
    for name, epochs, rate in STEPS:
        base.trainable = name == "all layers"
        for layer in base.layers:
            if isinstance(layer, layers.BatchNormalization):
                layer.trainable = False
        print(name, flush=True)
        model.compile(
            keras.optimizers.Adam(keras.optimizers.schedules.CosineDecay(rate, epochs * steps)),
            keras.losses.BinaryCrossentropy(label_smoothing=0.05),
            metrics=[keras.metrics.AUC(name="auc")],
        )
        model.fit(data, epochs=epochs, steps_per_epoch=steps, validation_data=check,
                  callbacks=[best], verbose=2)  # fmt: skip


def main() -> None:
    keras.utils.set_random_seed(3)
    rows = pd.read_csv("ml/buildings.csv")
    pictures = np.load("ml/buildings.npy", mmap_mode="r")
    labels = rows["destroyed"].to_numpy()
    training = np.flatnonzero(rows["split"] == "training")
    parts = {name: rows[rows["split"] == name] for name in ("validation", "test")}
    few = parts["validation"].sample(3000, random_state=1)  # enough to find the best epoch
    check = in_order(pictures, labels, few.index.to_numpy())

    if "evaluate" not in sys.argv:
        train(*balanced(pictures, labels, training), check)
    model = keras.models.load_model("ml/damage.keras")
    model.predict(check.take(1), verbose=0)
    path = str(ARTIFACTS / "damage.onnx")
    model.export(path, format="onnx", verbose=False)
    file = onnx.load(path)
    del file.graph.input[2:]
    onnx.save(file, path)

    session = load_damage_model()
    answers, buildings = {}, {}
    for name, part in parts.items():
        batches = np.array_split(part.index, len(part) // 64)
        answers[name] = np.concatenate(
            [ask_network(session, *np.float32(pictures[b]).swapaxes(0, 1)) for b in batches]
        )
        buildings[name] = combine(part, answers[name])
    # F2: a missed ruin is worse than a false alarm. Only the validation buildings decide.
    checked, tested = buildings["validation"], buildings["test"]
    precision, recall, limits = precision_recall_curve(checked["destroyed"], checked["answer"])
    balance = 5 * precision * recall / np.maximum(4 * precision + recall, 1e-9)
    limit = round(float(limits[min(int(balance.argmax()), len(limits) - 1)]), 3)
    card = {
        "version": date.today().isoformat(),
        "weights": model.count_params(),
        "limit": limit,
        "training": rows.iloc[training].groupby("city")["destroyed"].agg(["size", "sum"])
        .rename(columns={"size": "pictures", "sum": "destroyed"}).to_dict("index"),
        "validation_cities": rows[rows["split"] == "validation"]["city"].unique().tolist(),
        "validation": measure(*checked[["destroyed", "answer"]].to_numpy().T, limit),
        "test": measure(*tested[["destroyed", "answer"]].to_numpy().T, limit),
        "passes": [
            {"image": image} | measure(part["destroyed"].to_numpy(), part["answer"].to_numpy(), limit)
            for image, part in parts["test"].assign(answer=answers["test"]).groupby("image", sort=False)
        ],
    }  # fmt: skip
    old = ARTIFACTS / "model_card.json"
    cards = json.loads(old.read_text()) if old.exists() else {}
    old.write_text(json.dumps(cards | {"damage": card}, indent=1))
    print(json.dumps(card, indent=1))
    tested.to_csv("ml/test_answers.csv")


if __name__ == "__main__":
    main()
