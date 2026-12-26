import L from "leaflet";
import { useEffect, useRef } from "react";
import type { Quake } from "../lib/quake";

const CENTER: [number, number] = [34.4, -117.6];

/** Earthquakes as circles. The outline of the land is our own file, so no map server is needed. */
export function QuakeMap({
  quakes,
  selected,
  onSelect,
}: {
  quakes: Quake[];
  selected?: string;
  onSelect: (event: string) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map>(null);
  const circles = useRef<L.LayerGroup>(null);

  useEffect(() => {
    const created = L.map(box.current!, {
      center: CENTER,
      zoom: 6,
      minZoom: 5,
      maxZoom: 11,
    });
    created.attributionControl
      .setPrefix(false)
      .addAttribution("Data: SCEDC / Caltech");
    L.control.scale({ imperial: false }).addTo(created);
    circles.current = L.layerGroup().addTo(created);
    map.current = created;
    void fetch("/region.json")
      .then((answer) => answer.json())
      .then((region) => {
        if (map.current !== created) return; // the page was closed in the meantime
        const land = L.geoJSON(region, {
          interactive: false,
          style: {
            color: "var(--line-strong)",
            weight: 1,
            fillColor: "var(--surface)",
            fillOpacity: 1,
          },
        });
        land.addTo(created).bringToBack();
      });
    return () => {
      map.current = null;
      created.remove();
    };
  }, []);

  useEffect(() => {
    circles.current!.clearLayers();
    for (const quake of [...quakes].sort((a, b) => b.magnitude - a.magnitude)) {
      const active = quake.event === selected;
      L.circleMarker([quake.latitude, quake.longitude], {
        radius: 3 + (quake.magnitude - 1) * 2.4,
        color: active ? "var(--ink)" : "var(--accent)",
        weight: active ? 3 : 1.5,
        fillColor: "var(--accent)",
        fillOpacity: active ? 0.9 : 0.35,
      })
        .bindTooltip(`Magnitude ${quake.magnitude}`)
        .on("click", () => onSelect(quake.event))
        .addTo(circles.current!);
    }
  }, [quakes, selected, onSelect]);

  return (
    <div
      ref={box}
      aria-label="Map of the earthquakes"
      className="z-0 h-[26rem] rounded-card border border-line bg-hover xl:h-[34rem]"
    />
  );
}
