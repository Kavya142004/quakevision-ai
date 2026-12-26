"""Trains the magnitude models on recordings of real earthquakes.

    python -m ml.train_magnitude

Three ways to get from 30 seconds of ground movement to a magnitude:

- Linear Regression and Random Forest with seven features that we calculate ourselves
- a 1D convolutional network that sees the recording itself and the same features

Training: until 2020, validation: 2021 and 2022, test: 2023 to 2025. An earthquake is recorded by up
to five stations, and all of them are always in the same part.
"""

import json
from datetime import date
from pathlib import Path

import joblib
import keras
import numpy as np
import onnx
import pandas as pd
import tensorflow as tf
from keras import layers
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score

from app.ml.magnitude import FEATURES, LENGTH, load_magnitude_model, prepare

ARTIFACTS = Path("app/ml/artifacts")
EPOCHS = 25


def build_model() -> keras.Model:
    wave = keras.Input((LENGTH, 1), name="wave")
    numbers = keras.Input((len(FEATURES),), name="features")
    scaled = layers.BatchNormalization()(numbers)
    x = wave
    for filters, kernel in ((16, 11), (32, 9), (64, 7), (96, 5), (128, 3)):
        x = layers.Conv1D(filters, kernel, padding="same", use_bias=False)(x)
        x = layers.BatchNormalization()(x)
        x = layers.ReLU()(x)
        x = layers.MaxPooling1D(4)(x)
    x = layers.Dropout(0.4)(layers.Flatten()(x))
    x = layers.Dense(48, activation="relu")(x)
    x = layers.Concatenate()([x, scaled])
    x = layers.Dense(48, activation="relu")(x)
    x = layers.Concatenate()([x, scaled])
    return keras.Model([wave, numbers], layers.Dense(1, name="magnitude")(x))


def shift(inputs, truth, weight):
    """Moves the wave by up to 0.3 seconds, because the first wave is never found exactly."""
    wave, numbers = inputs
    return (tf.roll(wave, tf.random.uniform([], -30, 31, tf.int32), axis=0), numbers), truth, weight


def measure(rows: pd.DataFrame, answer: np.ndarray) -> dict:
    """Errors for one station and for the median of all stations of an earthquake."""
    error = np.abs(answer - rows["magnitude"])
    events = rows.assign(answer=answer).groupby("event")[["answer", "magnitude"]].median()
    return {
        "mae": round(float(error.mean()), 3),
        "within_03": round(float((error <= 0.3).mean()), 3),
        "r2": round(float(r2_score(rows["magnitude"], answer)), 3),
        "event_mae": round(float(mean_absolute_error(events["magnitude"], events["answer"])), 3),
        "event_within_03": round(
            float(((events["answer"] - events["magnitude"]).abs() <= 0.3).mean()), 3
        ),
    }


def main() -> None:
    keras.utils.set_random_seed(7)
    rows = pd.read_csv("ml/quakes.csv")
    speed = (
        np.load("ml/quakes.npz")["counts"] / rows["gain"].to_numpy()[:, None]
    )  # metres per second
    year = rows["time"].str[:4].astype(int)
    parts = {"train": year <= 2020, "validation": year.between(2021, 2022), "test": year >= 2023}
    print({name: (int(m.sum()), rows[m]["event"].nunique()) for name, m in parts.items()})
    waves, features = prepare(speed)
    truth = rows["magnitude"].to_numpy(np.float32)
    train, validation, test = parts.values()

    results = {}
    guess = np.full(int(test.sum()), np.median(truth[train]))
    results["always_the_same"] = measure(rows[test], guess)
    simple = {
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(300, min_samples_leaf=3, n_jobs=-1, random_state=7),
    }
    for name, model in simple.items():
        model.fit(features[train], truth[train])
        results[name] = measure(rows[test], model.predict(features[test]))
        checked = measure(rows[validation], model.predict(features[validation]))
        print(name, "validation:", checked["mae"], "test:", results[name], flush=True)
    joblib.dump(simple["random_forest"], "ml/random_forest.joblib")

    # Strong earthquakes are rare, so they count more.
    group = np.clip((truth[train] - 1.5) // 0.5, 0, 5).astype(int)
    weight = np.sqrt(len(group) / np.bincount(group)[group])
    model = build_model()
    steps = EPOCHS * (int(train.sum()) // 64 + 1)
    model.compile(
        keras.optimizers.AdamW(keras.optimizers.schedules.CosineDecay(1e-3, steps), 1e-3),
        keras.losses.Huber(0.5), metrics=["mae"],
    )  # fmt: skip
    best = keras.callbacks.ModelCheckpoint(
        "ml/magnitude.keras", monitor="val_mae", save_best_only=True
    )
    data = tf.data.Dataset.from_tensor_slices(
        ((waves[train], features[train]), truth[train], weight / weight.mean())
    )
    data = data.shuffle(len(group)).map(shift, tf.data.AUTOTUNE).batch(64).prefetch(4)
    known = ([waves[validation], features[validation]], truth[validation])
    model.fit(data, validation_data=known, epochs=EPOCHS, callbacks=[best], verbose=2)

    model = keras.models.load_model("ml/magnitude.keras")
    model.predict([waves[:1], features[:1]], verbose=0)
    path = str(ARTIFACTS / "magnitude.onnx")
    model.export(path, format="onnx", verbose=False)
    file = onnx.load(path)
    del file.graph.input[2:]
    onnx.save(file, path)
    session = load_magnitude_model()
    names = [i.name for i in session.get_inputs()]
    answer = session.run(None, dict(zip(names, (waves[test], features[test]), strict=True)))[0][
        :, 0
    ]
    results["cnn"] = measure(rows[test], answer)
    print("cnn", results["cnn"])

    error = pd.Series(answer - truth[test], index=rows[test].index)
    groups = pd.cut(rows[test]["magnitude"], [1.5, 2, 2.5, 3, 3.5, 4, 5, 9], right=False)
    card = {
        "version": date.today().isoformat(),
        "weights": model.count_params(),
        "recordings": {name: int(mask.sum()) for name, mask in parts.items()},
        "earthquakes": {name: rows[mask]["event"].nunique() for name, mask in parts.items()},
        "test": results,
        "by_magnitude": [
            {"from": float(k.left), "recordings": len(e), "mae": round(float(e.abs().mean()), 3),
             "bias": round(float(e.mean()), 3)}
            for k, e in error.groupby(groups, observed=True)
        ],
        "points": [[float(t), round(float(a), 2)] for t, a in
                   zip(truth[test][::7], answer[::7], strict=True)],
        "importance": dict(zip(FEATURES, simple["random_forest"].feature_importances_.round(3).tolist(),
                               strict=True)),
    }  # fmt: skip
    old = ARTIFACTS / "model_card.json"
    cards = json.loads(old.read_text()) if old.exists() else {}
    old.write_text(json.dumps(cards | {"magnitude": card}, indent=1))


if __name__ == "__main__":
    main()
