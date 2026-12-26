import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  buttonClass,
  Card,
  EmptyState,
  PageHeader,
  QueryState,
  Stat,
} from "../components/ui";
import { api, type Page } from "../lib/api";
import { useUser } from "../lib/auth";
import { formatDateTime } from "../lib/format";
import { percent, type Estimate, type Place } from "../lib/quake";

type Dashboard = {
  buildings: number;
  destroyed: number;
  reviewed: number;
  worst_places: Place[];
  estimates: number;
  average_error: number | null;
};

export function DashboardPage() {
  const user = useUser();
  const totals = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api.get<Dashboard>("/dashboard"),
  });
  const estimates = useQuery({
    queryKey: ["estimates", "latest"],
    queryFn: () => api.get<Page<Estimate>>("/magnitudes?page_size=5"),
  });
  return (
    <>
      <PageHeader title={`Hello, ${user.full_name.split(" ")[0]}`}>
        <Link to="/app/damage" className={buttonClass("secondary")}>
          Open damage map
        </Link>
        <Link to="/app/earthquakes" className={buttonClass()}>
          Estimate a magnitude
        </Link>
      </PageHeader>
      <QueryState query={totals}>
        {(t) => (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Stat
                label="Maybe destroyed"
                value={t.destroyed}
                note={
                  t.buildings > 0 &&
                  `${percent(t.destroyed / t.buildings)} of ${t.buildings}`
                }
              />
              <Stat
                label="Checked by people"
                value={t.reviewed}
                note={`of ${t.buildings}`}
              />
              <Stat label="My estimates" value={t.estimates} />
              <Stat
                label="My average error"
                value={t.average_error ?? "-"}
                note="magnitude units"
              />
            </div>
            <div className="mt-5 grid items-start gap-5 xl:grid-cols-[1.4fr_1fr]">
              <Card
                title="Latest estimates"
                action={
                  <Link
                    to="/app/estimates"
                    className="font-semibold text-accent-ink"
                  >
                    All estimates
                  </Link>
                }
              >
                <QueryState query={estimates}>
                  {(page) =>
                    page.items.length === 0 ? (
                      <EmptyState title="No estimates yet">
                        Choose an earthquake on the map.
                      </EmptyState>
                    ) : (
                      <ul className="-my-2 divide-y divide-line">
                        {page.items.map((e) => (
                          <li key={e.id}>
                            <Link
                              to={`/app/estimates/${e.id}`}
                              className="flex items-center gap-4 py-3"
                            >
                              <b className="w-10 text-xl tabular-nums text-accent-ink">
                                {e.magnitude.toFixed(1)}
                              </b>
                              <span className="min-w-0 truncate font-semibold">
                                {e.name}
                              </span>
                              <span className="text-muted max-sm:hidden">
                                {formatDateTime(e.quake_time ?? e.created_at)}
                              </span>
                              <span className="ml-auto whitespace-nowrap">
                                {e.official !== null &&
                                  `official ${e.official.toFixed(1)}`}
                              </span>
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )
                  }
                </QueryState>
              </Card>
              <Card title="Where to go first in İslahiye">
                <ol className="-my-1.5">
                  {t.worst_places.map((place, i) => (
                    <li key={i} className="flex items-center gap-3 py-1.5">
                      <b className="w-5 text-muted">{i + 1}</b>
                      <span className="tabular-nums">
                        {place.latitude.toFixed(3)},{" "}
                        {place.longitude.toFixed(3)}
                      </span>
                      <b className="ml-auto">{place.destroyed} alarms</b>
                    </li>
                  ))}
                </ol>
              </Card>
            </div>
          </>
        )}
      </QueryState>
    </>
  );
}
