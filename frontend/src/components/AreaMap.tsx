import L from "leaflet";
import { useEffect, useRef } from "react";
import type { Area, Building } from "../lib/quake";

export type Colors = "now" | "mistakes";

/** Red: destroyed, white: standing. In the comparison: what the network got wrong. */
export function markerColor(building: Building, colors: Colors, limit: number) {
  if (colors === "now") return building.destroyed ? "#ff3b30" : "#ffffff";
  const alarm = building.probability >= limit;
  if (alarm && building.marked_destroyed) return "#3ddc84";
  if (alarm) return "#ffd60a";
  return building.marked_destroyed ? "#ff3b30" : null;
}

type Props = {
  area: Area;
  picture: "before" | "after";
  colors: Colors;
  selected: Building | null;
  onSelect: (id: number) => void;
};

export function AreaMap({ area, picture, colors, selected, onSelect }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map>(null);
  const overlay = useRef<L.ImageOverlay>(null);
  const markers = useRef<L.LayerGroup>(null);
  const { bounds } = area;

  useEffect(() => {
    const created = L.map(box.current!, {
      minZoom: 14,
      maxZoom: 19,
      preferCanvas: true,
      maxBounds: L.latLngBounds(bounds).pad(0.3),
    });
    created.fitBounds(bounds);
    created.setZoom(16);
    created.attributionControl
      .setPrefix(false)
      .addAttribution("Images: Maxar (CC BY-NC 4.0), buildings: OpenStreetMap");
    L.control.scale({ imperial: false }).addTo(created);
    overlay.current = L.imageOverlay("/area-after.jpg", bounds).addTo(created);
    markers.current = L.layerGroup().addTo(created);
    map.current = created;
    return () => {
      map.current = null;
      created.remove();
    };
  }, [bounds]);

  useEffect(() => {
    overlay.current!.setUrl(`/area-${picture}.jpg`);
  }, [picture, bounds]);

  useEffect(() => {
    markers.current!.clearLayers();
    for (const building of area.buildings) {
      const color = markerColor(building, colors, area.limit);
      const active = building.id === selected?.id;
      if (!color && !active) continue;
      L.circleMarker([building.latitude, building.longitude], {
        radius: active ? 13 : color === "#ffffff" ? 3.5 : 7,
        color: active ? "#ffffff" : (color ?? "#ffffff"),
        weight: active ? 4 : 2,
        fillColor: color ?? "#ffffff",
        fillOpacity: active ? 0 : color === "#ffffff" ? 0.6 : 0.35,
      })
        .on("click", () => onSelect(building.id))
        .addTo(markers.current!);
    }
  }, [area, colors, selected, onSelect]);

  useEffect(() => {
    if (selected)
      map.current!.setView(
        [selected.latitude, selected.longitude],
        Math.max(map.current!.getZoom(), 17),
      );
  }, [selected]);

  return (
    <div
      ref={box}
      aria-label="Map of the buildings"
      className="z-0 h-[28rem] rounded-card border border-line bg-hover xl:h-[calc(100dvh-15rem)] xl:min-h-[32rem]"
    />
  );
}
