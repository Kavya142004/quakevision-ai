import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { markerColor } from "../components/AreaMap";
import { BuildingPicture } from "../components/BuildingPicture";
import { Seismogram } from "../components/Seismogram";
import {
  formatSpeed,
  percent,
  placeInPicture,
  type Bounds,
  type Building,
} from "../lib/quake";

const bounds: Bounds = [
  [37, 36],
  [37.02, 36.02],
];
const building: Building = {
  id: 1,
  longitude: 36.01,
  latitude: 37.01,
  probability: 0.9,
  marked_destroyed: false,
  review: null,
  reviewed_at: null,
  destroyed: true,
};

describe("placeInPicture", () => {
  it("knows the corners and the middle", () => {
    expect(placeInPicture(bounds, 36, 37.02)).toEqual({ x: 0, y: 0 });
    expect(placeInPicture(bounds, 36.02, 37).y).toBeCloseTo(1);
    const middle = placeInPicture(bounds, 36.01, 37.01);
    expect(middle.x).toBeCloseTo(0.5);
    expect(middle.y).toBeCloseTo(0.5, 3);
  });
});

describe("markerColor", () => {
  it("is red when the building is destroyed", () => {
    expect(markerColor(building, "now", 0.5)).toBe("#ff3b30");
    expect(markerColor({ ...building, destroyed: false }, "now", 0.5)).toBe(
      "#ffffff",
    );
  });
  it("shows what the network got wrong", () => {
    const color = (probability: number, marked: boolean) =>
      markerColor(
        { ...building, probability, marked_destroyed: marked },
        "mistakes",
        0.5,
      );
    expect(color(0.9, true)).toBe("#3ddc84"); // found
    expect(color(0.9, false)).toBe("#ffd60a"); // only the network
    expect(color(0.1, true)).toBe("#ff3b30"); // missed
    expect(color(0.1, false)).toBeNull();
  });
});

describe("numbers", () => {
  it("chooses a unit that is easy to read", () => {
    expect(formatSpeed(0.0123)).toBe("12.3 mm/s");
    expect(formatSpeed(0.00012)).toBe("120 µm/s");
    expect(formatSpeed(2.5e-7)).toBe("250 nm/s");
    expect(percent(0.123)).toBe("12%");
  });
});

describe("pictures", () => {
  it("draws every part of the recording", () => {
    render(
      <Seismogram
        label="Test"
        plot={[
          [-1, 1],
          [-0.5, 0.5],
        ]}
      />,
    );
    const drawing = screen.getByRole("img", { name: "Test" });
    expect(
      drawing.querySelector("polygon")!.getAttribute("points")!.split(" "),
    ).toHaveLength(4);
  });
  it("puts the building in the middle", () => {
    render(
      <BuildingPicture
        {...building}
        bounds={bounds}
        picture="after"
        label="After"
      />,
    );
    const style = screen.getByRole("img").style;
    expect(style.backgroundImage).toContain("area-after.jpg");
    expect(parseFloat(style.backgroundPosition)).toBeCloseTo(50, 0);
  });
});
