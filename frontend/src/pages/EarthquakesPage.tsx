import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { QuakeMap } from "../components/QuakeMap";
import {
  Button,
  Card,
  cx,
  FormError,
  PageHeader,
  QueryState,
  Select,
} from "../components/ui";
import { api } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { useEstimateQuake, type Quake } from "../lib/quake";

export function EarthquakesPage() {
  const [days, setDays] = useState("30");
  const [smallest, setSmallest] = useState("3");
  const [selected, setSelected] = useState<string>();
  const estimate = useEstimateQuake();
  const quakes = useQuery({
    queryKey: ["earthquakes", days, smallest],
    queryFn: () =>
      api.get<Quake[]>(`/earthquakes?days=${days}&smallest=${smallest}`),
    placeholderData: (old) => old,
    staleTime: 600_000,
  });
  const quake = quakes.data?.find((q) => q.event === selected);
  return (
    <>
      <PageHeader
        title="Earthquakes in Southern California"
        subtitle="Choose one. The app downloads the recordings and the network estimates the magnitude."
      >
        <div className="flex gap-3">
          <Select
            label="Time"
            value={days}
            onChange={(e) => setDays(e.target.value)}
            options={[
              { value: "7", label: "7 days" },
              { value: "30", label: "30 days" },
              { value: "90", label: "90 days" },
              { value: "365", label: "One year" },
            ]}
          />
          <Select
            label="Magnitude"
            value={smallest}
            onChange={(e) => setSmallest(e.target.value)}
            options={["2", "2.5", "3", "3.5", "4"].map((m) => ({
              value: m,
              label: `${m} and more`,
            }))}
          />
        </div>
      </PageHeader>
      <QueryState query={quakes}>
        {(list) => (
          <div className="grid items-start gap-5 xl:grid-cols-[1.6fr_1fr]">
            <QuakeMap
              quakes={list}
              selected={selected}
              onSelect={setSelected}
            />
            <div className="space-y-5">
              {quake && (
                <Card>
                  <div className="flex items-baseline justify-between gap-3">
                    <p className="text-3xl font-extrabold">
                      Magnitude {quake.magnitude}
                    </p>
                    <span className="text-muted">official</span>
                  </div>
                  <p className="mt-1 text-muted">
                    {formatDateTime(`${quake.time}Z`)}, {quake.depth} km deep
                  </p>
                  <Button
                    className="mt-4 w-full"
                    loading={estimate.isPending}
                    onClick={() => estimate.mutate(quake.event)}
                  >
                    {estimate.isPending
                      ? "Downloading recordings"
                      : "Estimate the magnitude"}
                  </Button>
                  <div className="mt-3 empty:hidden">
                    <FormError>{estimate.error?.message}</FormError>
                  </div>
                </Card>
              )}
              <Card title={`${list.length} earthquakes`}>
                {list.length === 0 ? (
                  <p className="text-muted">
                    Nothing in this time. Choose more days or smaller
                    earthquakes.
                  </p>
                ) : (
                  <ul className="-m-2 max-h-[23.5rem] overflow-y-auto">
                    {list.map((q) => (
                      <li key={q.event}>
                        <button
                          type="button"
                          onClick={() => setSelected(q.event)}
                          aria-pressed={q.event === selected}
                          className={cx(
                            "flex w-full cursor-pointer items-center gap-4 rounded-control px-3 py-2 text-left hover:bg-hover",
                            q.event === selected && "bg-accent-soft",
                          )}
                        >
                          <b className="w-9 tabular-nums">
                            {q.magnitude.toFixed(1)}
                          </b>
                          <span>{formatDateTime(`${q.time}Z`)}</span>
                          <span className="ml-auto text-sm text-muted">
                            {Math.round(q.depth)} km deep
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          </div>
        )}
      </QueryState>
    </>
  );
}
