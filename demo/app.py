"""Small Gradio demo of both parts of the project, without accounts and without a database.

pip install -r demo/requirements.txt
python demo/app.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"  # no usage statistics

import folium
import gradio as gr
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from app.ml.damage import destroyed_probability, load_model_card
from app.ml.magnitude import BEFORE, FEATURES, RATE, calculate_features, estimate

DATA = ROOT / "backend" / "app" / "data"
ROWS = pd.read_csv(DATA / "examples.csv")
COUNTS = np.load(DATA / "examples.npz")["counts"]
QUAKES = {
    f"Magnitude {e['magnitude'].iloc[0]}, {e['time'].iloc[0][:10]}": e.index
    for _, e in ROWS.groupby("event")
}
LIMIT = load_model_card()["damage"]["limit"]


def check_quake(name: str):
    """Magnitude of every station, the features of the first one and a map."""
    rows = ROWS.loc[QUAKES[name]]
    speed = COUNTS[rows.index] / rows["gain"].to_numpy()[:, None]
    answers = estimate(speed)
    table = pd.DataFrame({
        "Station": rows["network"] + "." + rows["station"],
        "Distance (km)": rows["distance"].round(1),
        "Magnitude": answers.astype(float).round(2),
    })  # fmt: skip
    features = pd.DataFrame(
        {"Feature": FEATURES, "Value": np.round(calculate_features(speed[0]), 3)}
    )

    figure, axis = plt.subplots(figsize=(8, 2.6), layout="constrained")
    axis.plot(
        np.arange(speed.shape[1]) / RATE,
        speed[0] * 1000,
        color="#5a3fc0",
        linewidth=0.7,
    )
    axis.axvline(BEFORE, color="#d33", linewidth=1)
    axis.set(
        xlabel="Seconds",
        ylabel="mm per second",
        title=f"Station {table['Station'].iloc[0]}",
    )

    quake = rows.iloc[0]
    place = [quake["latitude"], quake["longitude"]]
    world = folium.Map(place, zoom_start=8)
    folium.Circle(
        place, radius=2000 * 2 ** quake["magnitude"], color="#5a3fc0", fill=True
    ).add_to(world)
    folium.Marker(place, tooltip=f"Magnitude {quake['magnitude']}").add_to(world)
    middle = np.median(answers)
    text = f"## Network: {middle:.1f}, official: {quake['magnitude']:.1f}"
    plt.close(figure)
    return text, figure, table, features, world._repr_html_()


def check_building(before: np.ndarray, after: np.ndarray) -> str:
    if before is None or after is None:
        return "Choose two pictures."
    probability = destroyed_probability(before, after)
    return f"## {'Destroyed' if probability >= LIMIT else 'Standing'} ({probability:.0%} destroyed)"


def draw_buildings() -> str:
    buildings = pd.read_csv(DATA / "buildings.csv")
    center = [buildings["latitude"].mean(), buildings["longitude"].mean()]
    world = folium.Map(center, zoom_start=16)
    for b in buildings.itertuples():
        bad = b.probability >= LIMIT
        folium.CircleMarker(
            [b.latitude, b.longitude], radius=7 if bad else 2, color="#d33" if bad else "#888",
            fill=True, tooltip=f"{b.probability:.0%}",
        ).add_to(world)  # fmt: skip
    return world._repr_html_()


with gr.Blocks(title="QuakeVision AI") as demo:
    gr.Markdown(
        "# QuakeVision AI\nReal recordings and satellite pictures that the networks never saw."
    )
    with gr.Tab("Magnitude"):
        choice = gr.Dropdown(list(QUAKES), value=next(iter(QUAKES)), label="Earthquake")
        answer = gr.Markdown()
        plot = gr.Plot(label="Recording")
        with gr.Row():
            stations = gr.Dataframe(label="Stations")
            numbers = gr.Dataframe(label="Features of the first station")
        quake_map = gr.HTML()
        outputs = [answer, plot, stations, numbers, quake_map]
        choice.change(check_quake, choice, outputs)
        demo.load(check_quake, choice, outputs)
    with gr.Tab("Destroyed buildings"):
        with gr.Row():
            old = gr.Image(label="Before")
            new = gr.Image(label="After")
        result = gr.Markdown()
        gr.Button("Compare", variant="primary").click(
            check_building, [old, new], result
        )
        pictures = ROOT / "frontend" / "public"
        gr.Examples(
            [
                [
                    str(pictures / "example-before.jpg"),
                    str(pictures / "example-after.jpg"),
                ]
            ],
            [old, new],
        )
        gr.HTML(draw_buildings())

if __name__ == "__main__":
    demo.launch(allowed_paths=[str(ROOT / "frontend" / "public")])
