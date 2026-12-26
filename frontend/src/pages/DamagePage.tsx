import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useCallback, useState } from "react";
import { AreaMap, type Colors } from "../components/AreaMap";
import { BuildingPicture } from "../components/BuildingPicture";
import { Choice } from "../components/Choice";
import { useToast } from "../components/toast";
import { Badge, Button, Card, PageHeader, QueryState } from "../components/ui";
import { api, downloadFile } from "../lib/api";
import { formatDate } from "../lib/format";
import {
  percent,
  useArea,
  type Area,
  type Building,
  type Review,
} from "../lib/quake";

const reviews: { value: Review; label: string }[] = [
  { value: "destroyed", label: "Destroyed" },
  { value: "damaged", label: "Damaged" },
  { value: "standing", label: "Standing" },
];

function BuildingPanel({ area, building }: { area: Area; building: Building }) {
  const queries = useQueryClient();
  const toast = useToast();
  const review = useMutation({
    mutationFn: (value: Review | null) =>
      api.put<Building>(`/buildings/${building.id}/review`, { review: value }),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: ["area"] });
      void queries.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: toast.error,
  });
  return (
    <Card
      title={`Building ${building.id}`}
      action={
        <Badge tone={building.destroyed ? "danger" : "success"}>
          {!building.destroyed
            ? "Standing"
            : building.review
              ? "Destroyed"
              : "Maybe destroyed"}
        </Badge>
      }
    >
      <div className="grid grid-cols-2 gap-3">
        <BuildingPicture
          {...building}
          bounds={area.bounds}
          picture="before"
          label={formatDate(area.before)}
        />
        <BuildingPicture
          {...building}
          bounds={area.bounds}
          picture="after"
          label={formatDate(area.after)}
        />
      </div>
      <dl className="mt-4 space-y-1.5">
        <div className="flex justify-between gap-3">
          <dt className="text-muted">Network</dt>
          <dd className="font-semibold tabular-nums">
            {percent(building.probability)}, alarm from {percent(area.limit)}
          </dd>
        </div>
        <div className="flex justify-between gap-3">
          <dt className="text-muted">Volunteers in 2023</dt>
          <dd className="font-semibold">
            {building.marked_destroyed ? "Destroyed" : "Not marked"}
          </dd>
        </div>
      </dl>
      <p className="mt-4 font-semibold">What do you see?</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {reviews.map(({ value, label }) => (
          <Button
            key={value}
            small
            variant={building.review === value ? "primary" : "secondary"}
            aria-pressed={building.review === value}
            disabled={review.isPending}
            onClick={() =>
              review.mutate(building.review === value ? null : value)
            }
          >
            {label}
          </Button>
        ))}
      </div>
    </Card>
  );
}

function DamageMap({ area }: { area: Area }) {
  const [picture, setPicture] = useState<"before" | "after">("after");
  const [colors, setColors] = useState<Colors>("now");
  const [chosen, setChosen] = useState<number | null>(null);
  const select = useCallback((id: number) => setChosen(id), []);
  const building = area.buildings.find((b) => b.id === chosen) ?? null;
  const destroyed = area.buildings.filter((b) => b.destroyed).length;

  function openPlace(longitude: number, latitude: number) {
    // The most certain alarm within about 70 metres of the middle of the square
    const near = area.buildings
      .filter(
        (b) =>
          b.destroyed &&
          Math.abs(b.longitude - longitude) < 0.0008 &&
          Math.abs(b.latitude - latitude) < 0.0006,
      )
      .sort((x, y) => y.probability - x.probability)[0];
    if (near) setChosen(near.id);
  }

  return (
    <>
      <PageHeader
        title={area.name}
        subtitle={`${destroyed} of ${area.buildings.length} buildings may be destroyed. The network never saw this city in training and ${percent(area.right_alarms)} of its alarms are right here, so check them.`}
      >
        <Choice
          label="Picture"
          value={picture}
          onChange={setPicture}
          options={[
            ["before", "Before"],
            ["after", "After"],
          ]}
        />
        <Choice
          label="Colours"
          value={colors}
          onChange={setColors}
          options={[
            ["now", "Result"],
            ["mistakes", "Mistakes"],
          ]}
        />
        <Button
          variant="secondary"
          onClick={() =>
            void downloadFile("/area/report.csv", "destroyed-buildings.csv")
          }
        >
          <Download className="size-4" /> CSV
        </Button>
      </PageHeader>
      <div className="grid items-start gap-5 xl:grid-cols-[1.9fr_1fr]">
        <div className="min-w-0">
          <AreaMap
            area={area}
            picture={picture}
            colors={colors}
            selected={building}
            onSelect={select}
          />
          <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1.5 text-sm">
            {(colors === "now"
              ? [
                  ["#ff3b30", "Maybe destroyed"],
                  ["#ffffff", "Standing"],
                ]
              : [
                  ["#3ddc84", "Found, also marked by volunteers"],
                  ["#ffd60a", "Network only"],
                  ["#ff3b30", "Missed by the network"],
                ]
            ).map(([color, text]) => (
              <li key={text} className="flex items-center gap-2">
                <span
                  className="size-3 rounded-full border border-line-strong"
                  style={{ background: color }}
                />
                {text}
              </li>
            ))}
          </ul>
        </div>
        <div className="space-y-5">
          {building ? (
            <BuildingPanel area={area} building={building} />
          ) : (
            <Card>
              <p>
                Click a building on the map to see it before and after the
                earthquake.
              </p>
            </Card>
          )}
          <Card title="Where to go first">
            <ol className="-m-2">
              {area.worst_places.map((place, i) => (
                <li key={i}>
                  <button
                    type="button"
                    onClick={() => openPlace(place.longitude, place.latitude)}
                    className="flex w-full cursor-pointer items-center gap-3 rounded-control px-3 py-2 text-left hover:bg-hover"
                  >
                    <b className="w-5 text-muted">{i + 1}</b>
                    <span className="tabular-nums">
                      {place.latitude.toFixed(3)}, {place.longitude.toFixed(3)}
                    </span>
                    <b className="ml-auto">{place.destroyed} alarms</b>
                  </button>
                </li>
              ))}
            </ol>
            <p className="mt-4 text-sm text-muted">
              Squares of about 100 metres with the most destroyed buildings.
            </p>
          </Card>
        </div>
      </div>
    </>
  );
}

export function DamagePage() {
  const area = useArea();
  return <QueryState query={area}>{(a) => <DamageMap area={a} />}</QueryState>;
}
