import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Card, PageHeader, QueryState, Stat } from "../components/ui";
import { api } from "../lib/api";
import { formatDate, formatNumber } from "../lib/format";
import { percent } from "../lib/quake";

type Errors = {
  mae: number;
  within_03: number;
  event_mae: number;
  event_within_03: number;
};
type City = { pictures: number; destroyed: number };
type DamageTest = {
  buildings: number;
  destroyed: number;
  auc: number;
  average_precision: number;
  found: number;
  right_alarms: number;
};
type ModelCard = {
  magnitude: {
    weights: number;
    recordings: Record<string, number>;
    earthquakes: Record<string, number>;
    test: Record<string, Errors>;
    by_magnitude: {
      from: number;
      recordings: number;
      mae: number;
      bias: number;
    }[];
    points: [number, number][];
  };
  damage: {
    weights: number;
    limit: number;
    training: Record<string, City>;
    validation: DamageTest;
    test: DamageTest;
    passes: (DamageTest & { image: string })[];
  };
};

const names: Record<string, string> = {
  antakya: "Antakya",
  adiyaman: "Adıyaman",
  nurdagi: "Nurdağı",
  villages: "Villages near Nurdağı",
  kirikhan: "Kırıkhan",
};

const models = [
  ["always_the_same", "Always the same answer"],
  ["linear_regression", "Linear regression"],
  ["random_forest", "Random forest"],
  ["cnn", "1D CNN (used here)"],
] as const;

/** Each point is one recording. On the line, the network is exactly right. */
function Scatter({ points }: { points: [number, number][] }) {
  const [active, setActive] = useState<[number, number] | null>(null);
  const place = (value: number) => 40 + (value - 1) * 80;
  return (
    <figure>
      <svg
        viewBox="0 -8 460 448"
        role="img"
        aria-label="Official magnitude and answer of the network"
        className="w-full max-w-xl"
      >
        {[1, 2, 3, 4, 5, 6].map((m) => (
          <g key={m} stroke="var(--line)" fill="var(--muted)" fontSize="13">
            <line x1={place(m)} x2={place(m)} y1="0" y2="400" />
            <line
              x1="40"
              x2="460"
              y1={400 - place(m) + 40}
              y2={400 - place(m) + 40}
            />
            <text x={place(m)} y="418" textAnchor="middle" stroke="none">
              {m}
            </text>
            <text x="28" y={404 - place(m) + 40} textAnchor="end" stroke="none">
              {m}
            </text>
          </g>
        ))}
        <line
          x1="40"
          y1="400"
          x2="440"
          y2="0"
          stroke="var(--ink)"
          strokeWidth="1.5"
        />
        {points.map(([truth, answer], i) => (
          <circle
            key={i}
            cx={place(truth)}
            cy={440 - place(answer)}
            r="4.5"
            fill="var(--accent)"
            fillOpacity="0.45"
            stroke="var(--surface)"
            strokeWidth="0.75"
            onMouseEnter={() => setActive([truth, answer])}
            onMouseLeave={() => setActive(null)}
          />
        ))}
        <text
          x="240"
          y="437"
          textAnchor="middle"
          fill="var(--ink)"
          fontSize="13"
        >
          Official magnitude
        </text>
        <text x="52" y="16" fill="var(--ink)" fontSize="13">
          Network
        </text>
      </svg>
      <figcaption className="mt-2 text-sm text-muted">
        {active
          ? `Official ${active[0].toFixed(1)}, network ${active[1].toFixed(1)}`
          : `${points.length} recordings of the test years. On the line, the network is exactly right.`}
      </figcaption>
    </figure>
  );
}

export function ModelPage() {
  const card = useQuery({
    queryKey: ["model-card"],
    queryFn: () => api.get<ModelCard>("/model-card"),
    staleTime: Infinity,
  });
  return (
    <>
      <PageHeader
        title="How good is it?"
        subtitle="Tested with earthquakes after 2022 and with a city that the networks never saw."
      />
      <QueryState query={card}>
        {({ magnitude, damage }) => {
          const worst = Math.max(
            ...models.map(([key]) => magnitude.test[key].mae),
          );
          return (
            <div className="space-y-5">
              <h2 className="text-2xl font-bold">Magnitude</h2>
              <div className="grid items-start gap-5 xl:grid-cols-2">
                <Card title="Average error in magnitude units">
                  <table className="w-full">
                    <thead className="sr-only">
                      <tr>
                        <th>Model</th>
                        <th>Average error</th>
                      </tr>
                    </thead>
                    <tbody>
                      {models.map(([key, name]) => (
                        <tr key={key}>
                          <td className="py-2.5">
                            <div className="flex justify-between gap-3">
                              <span
                                className={
                                  key === "cnn" ? "font-bold" : undefined
                                }
                              >
                                {name}
                              </span>
                              <b className="tabular-nums">
                                {magnitude.test[key].mae.toFixed(2)}
                              </b>
                            </div>
                            <div
                              className={`mt-1.5 h-2.5 rounded-r ${key === "cnn" ? "bg-accent" : "bg-line-strong"}`}
                              style={{
                                width: `${(magnitude.test[key].mae / worst) * 100}%`,
                              }}
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="mt-4 text-muted">
                    Trained with {formatNumber(magnitude.recordings.train)}{" "}
                    recordings of {formatNumber(magnitude.earthquakes.train)}{" "}
                    earthquakes (2010 to 2020), tested with{" "}
                    {formatNumber(magnitude.recordings.test)} recordings of{" "}
                    {formatNumber(magnitude.earthquakes.test)} later ones. With
                    the middle value of all stations the average error is{" "}
                    {magnitude.test.cnn.event_mae.toFixed(2)}, and{" "}
                    {percent(magnitude.test.cnn.event_within_03)} of the
                    earthquakes are at most 0.3 away.
                  </p>
                </Card>
                <Card title="Official and estimated">
                  <Scatter points={magnitude.points} />
                </Card>
              </div>
              <Card title="Average error by strength, one station">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-md tabular-nums">
                    <thead>
                      <tr className="border-b border-line text-left text-sm text-muted">
                        <th className="py-2 font-normal">Magnitude</th>
                        <th className="text-right font-normal">Recordings</th>
                        <th className="text-right font-normal">
                          Average error
                        </th>
                        <th className="text-right font-normal">
                          Too high or too low
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {magnitude.by_magnitude.map((row, i, all) => (
                        <tr key={row.from}>
                          <td className="py-2.5">
                            {all[i + 1]
                              ? `${row.from} to ${all[i + 1].from}`
                              : `${row.from} and more`}
                          </td>
                          <td className="text-right">{row.recordings}</td>
                          <td className="text-right font-semibold">
                            {row.mae.toFixed(2)}
                          </td>
                          <td className="text-right">{`${row.bias > 0 ? "+" : ""}${row.bias.toFixed(2)}`}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-4 text-muted">
                  Only three test earthquakes had a magnitude of 5 or more, so
                  the last row says little.
                </p>
              </Card>
              <h2 className="pt-3 text-2xl font-bold">Destroyed buildings</h2>
              <div className="grid gap-4 sm:grid-cols-3">
                <Stat
                  label="Found"
                  value={percent(damage.test.found)}
                  note={`of ${damage.test.destroyed} destroyed buildings`}
                />
                <Stat
                  label="Right alarms"
                  value={percent(damage.test.right_alarms)}
                  note="when the network says “destroyed”"
                />
                <Stat
                  label="ROC AUC"
                  value={damage.test.auc.toFixed(3)}
                  note="0.5 is guessing, 1 is perfect"
                />
              </div>
              <Card title="Why several satellite flights help">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-md tabular-nums">
                    <thead>
                      <tr className="border-b border-line text-left text-sm text-muted">
                        <th className="py-2 font-normal">
                          Pictures of the test city
                        </th>
                        <th className="text-right font-normal">Found</th>
                        <th className="text-right font-normal">Right alarms</th>
                        <th className="text-right font-normal">ROC AUC</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {damage.passes.map((pass) => (
                        <tr key={pass.image}>
                          <td className="py-2.5">
                            Flight of {formatDate(pass.image.slice(0, 10))}
                          </td>
                          <td className="text-right">{percent(pass.found)}</td>
                          <td className="text-right">
                            {percent(pass.right_alarms)}
                          </td>
                          <td className="text-right">{pass.auc.toFixed(3)}</td>
                        </tr>
                      ))}
                      <tr className="font-semibold">
                        <td className="py-2.5">Mean of all flights</td>
                        <td className="text-right">
                          {percent(damage.test.found)}
                        </td>
                        <td className="text-right">
                          {percent(damage.test.right_alarms)}
                        </td>
                        <td className="text-right">
                          {damage.test.auc.toFixed(3)}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p className="mt-4 max-w-prose text-muted">
                  Every flight has another angle and another light, so a shadow
                  or a leaning tower is a mistake only once. The mean of the
                  answers is more reliable than most single pictures.
                </p>
              </Card>
              <Card title="Cities">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-md tabular-nums">
                    <thead>
                      <tr className="border-b border-line text-left text-sm text-muted">
                        <th className="py-2 font-normal">City</th>
                        <th className="font-normal">Used for</th>
                        <th className="text-right font-normal">
                          Pairs of pictures
                        </th>
                        <th className="text-right font-normal">Destroyed</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line">
                      {Object.entries(damage.training).map(([city, row]) => (
                        <tr key={city}>
                          <td className="py-2.5">{names[city] ?? city}</td>
                          <td>Training</td>
                          <td className="text-right">
                            {formatNumber(row.pictures)}
                          </td>
                          <td className="text-right">
                            {formatNumber(row.destroyed)}
                          </td>
                        </tr>
                      ))}
                      <tr>
                        <td className="py-2.5">
                          Kahramanmaraş, west of Nurdağı
                        </td>
                        <td>Choosing the limit</td>
                        <td className="text-right">
                          {formatNumber(damage.validation.buildings)}
                        </td>
                        <td className="text-right">
                          {formatNumber(damage.validation.destroyed)}
                        </td>
                      </tr>
                      <tr>
                        <td className="py-2.5 font-semibold">İslahiye</td>
                        <td className="font-semibold">Test</td>
                        <td className="text-right">
                          {formatNumber(damage.test.buildings)}
                        </td>
                        <td className="text-right">
                          {formatNumber(damage.test.destroyed)}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
                <p className="mt-4 max-w-prose text-muted">
                  Volunteers marked the destroyed buildings in OpenStreetMap.
                  They did not mark every one, so some “wrong” alarms are real
                  damage. The alarm limit was chosen so that a missed ruin
                  counts more than a false alarm. Houses next to a collapsed
                  building are the most common mistake, and cracks cannot be
                  seen from above. That is why a person has to check the list.
                </p>
              </Card>
            </div>
          );
        }}
      </QueryState>
    </>
  );
}
