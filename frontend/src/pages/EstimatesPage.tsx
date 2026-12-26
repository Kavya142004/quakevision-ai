import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { DataTable } from "../components/DataTable";
import {
  Button,
  Card,
  EmptyState,
  FormError,
  Input,
  PageHeader,
} from "../components/ui";
import { api, query, type Page } from "../lib/api";
import { formatDateTime } from "../lib/format";
import type { Estimate, EstimateDetail } from "../lib/quake";

const EXAMPLE_GAIN = "314800731"; // from the public description of this station

function FileForm() {
  const navigate = useNavigate();
  const queries = useQueryClient();
  const upload = useMutation({
    mutationFn: (form: FormData) =>
      api.post<EstimateDetail>("/magnitudes/file", form),
    onSuccess: (estimate) => {
      void queries.invalidateQueries({ queryKey: ["estimates"] });
      navigate(`/app/estimates/${estimate.id}`);
    },
  });
  async function tryExample() {
    const file = await (await fetch("/example.mseed")).blob();
    const form = new FormData();
    form.append("file", file, "example.mseed");
    form.append("name", "Example, official magnitude 5.2");
    form.append("gain", EXAMPLE_GAIN);
    upload.mutate(form);
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    upload.mutate(new FormData(event.currentTarget));
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <Input
        label="Recording (miniSEED or SAC)"
        name="file"
        type="file"
        required
        className="py-1.5"
      />
      <Input
        label="Name"
        name="name"
        defaultValue="My recording"
        required
        maxLength={120}
      />
      <Input
        label="Counts per metre per second"
        name="gain"
        type="number"
        step="any"
        min="0"
        defaultValue="1"
        required
        hint="The sensitivity of the instrument. Leave 1 if the file is already in metres per second."
      />
      <FormError>{upload.error?.message}</FormError>
      <div className="flex flex-wrap gap-2">
        {" "}
        <Button type="submit" loading={upload.isPending}>
          Estimate the magnitude
        </Button>
        <Button
          type="button"
          variant="ghost"
          disabled={upload.isPending}
          onClick={() => void tryExample()}
        >
          Use an example
        </Button>
      </div>
    </form>
  );
}

export function EstimatesPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const estimates = useQuery({
    queryKey: ["estimates", page],
    queryFn: () => api.get<Page<Estimate>>(`/magnitudes${query({ page })}`),
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <PageHeader
        title="My estimates"
        subtitle="What the network said, next to the magnitude of the seismologists."
      />
      <div className="grid items-start gap-5 xl:grid-cols-[1.7fr_1fr]">
        <Card className="min-w-0">
          <DataTable
            query={estimates}
            rowKey={(e) => e.id}
            onRowClick={(e) => navigate(`/app/estimates/${e.id}`)}
            onPage={setPage}
            empty={
              <EmptyState title="No estimates yet">
                Choose an earthquake on the map or upload a recording.
              </EmptyState>
            }
            columns={[
              {
                header: "Name",
                cell: (e) => (
                  <Link to={`/app/estimates/${e.id}`} className="font-semibold">
                    {e.name}
                  </Link>
                ),
              },
              {
                header: "Time",
                cell: (e) => formatDateTime(e.quake_time ?? e.created_at),
              },
              {
                header: "Network",
                align: "right",
                cell: (e) => <b>{e.magnitude.toFixed(1)}</b>,
              },
              {
                header: "Official",
                align: "right",
                cell: (e) => e.official?.toFixed(1) ?? "-",
              },
            ]}
          />
        </Card>
        <Card title="Use your own recording">
          <FileForm />
        </Card>
      </div>
    </>
  );
}
