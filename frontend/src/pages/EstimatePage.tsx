import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";
import { Seismogram } from "../components/Seismogram";
import { useToast } from "../components/toast";
import { Button, Card, PageHeader, QueryState } from "../components/ui";
import { api } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { formatSpeed, type EstimateDetail } from "../lib/quake";

export function EstimatePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queries = useQueryClient();
  const toast = useToast();
  const estimate = useQuery({
    queryKey: ["estimate", id],
    queryFn: () => api.get<EstimateDetail>(`/magnitudes/${id}`),
  });
  const remove = useMutation({
    mutationFn: () => api.delete(`/magnitudes/${id}`),
    onSuccess: () => {
      void queries.invalidateQueries({ queryKey: ["estimates"] });
      void queries.invalidateQueries({ queryKey: ["dashboard"] });
      toast.success("Estimate deleted.");
      navigate("/app/estimates");
    },
    onError: toast.error,
  });
  return (
    <QueryState query={estimate}>
      {(e) => (
        <>
          <PageHeader
            title={e.name}
            subtitle={formatDateTime(e.quake_time ?? e.created_at)}
          >
            <Button
              variant="secondary"
              loading={remove.isPending}
              onClick={() => remove.mutate()}
            >
              <Trash2 className="size-4" /> Delete
            </Button>
          </PageHeader>
          <Card>
            <dl className="flex flex-wrap gap-x-14 gap-y-5">
              <div>
                <dt className="text-muted">Network</dt>
                <dd className="text-6xl font-extrabold tabular-nums text-accent-ink">
                  {e.magnitude.toFixed(1)}
                </dd>
              </div>
              {e.official !== null && (
                <>
                  <div>
                    <dt className="text-muted">Official</dt>
                    <dd className="text-6xl font-extrabold tabular-nums">
                      {e.official.toFixed(1)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted">Difference</dt>
                    <dd className="text-6xl font-extrabold tabular-nums text-muted">
                      {Math.abs(e.magnitude - e.official).toFixed(2)}
                    </dd>
                  </div>
                </>
              )}
            </dl>
            <p className="mt-4 max-w-prose text-muted">
              The network looks at each recording alone and does not know the
              distance. The result is the middle value of all stations.
            </p>
          </Card>
          <Card title="Recordings" className="mt-5">
            <ul className="divide-y divide-line">
              {e.stations.map((s) => (
                <li
                  key={s.station}
                  className="grid items-center gap-x-6 gap-y-2 py-4 first:pt-0 last:pb-0 lg:grid-cols-[9rem_1fr_7rem]"
                >
                  <div>
                    <p className="font-bold">{s.station}</p>
                    <p className="text-sm text-muted">
                      {s.distance !== null &&
                        `${Math.round(s.distance)} km away, `}
                      up to {formatSpeed(s.largest)}
                    </p>
                  </div>
                  <Seismogram
                    plot={s.plot}
                    label={`Ground movement at ${s.station}, 30 seconds`}
                  />
                  <p className="text-3xl font-extrabold tabular-nums lg:text-right">
                    {s.magnitude.toFixed(1)}
                  </p>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-sm text-muted">
              30 seconds of vertical movement. The red line is the first wave.
            </p>
          </Card>
        </>
      )}
    </QueryState>
  );
}
