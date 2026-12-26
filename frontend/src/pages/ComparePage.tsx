import { useMutation } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Choice } from "../components/Choice";
import { Button, Card, FormError, Input, PageHeader } from "../components/ui";
import { api } from "../lib/api";
import { percent } from "../lib/quake";

type Answer = { probability: number; destroyed: boolean; limit: number };
type Scan = {
  before: string; // pictures as data URLs, the second one is moved onto the first
  after: string;
  cells: { x: number; y: number; probability: number }[]; // middle, from 0 to 1
  cell: number; // width of a square as a part of the picture
  limit: number;
};
type Pair = { before: File | null; after: File | null };

function Preview({ file, label }: { file: File | null; label: string }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    if (!file) return setUrl("");
    const created = URL.createObjectURL(file);
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [file]);
  return url ? (
    <img
      src={url}
      alt={label}
      className="aspect-square w-full rounded object-cover"
    />
  ) : (
    <div className="flex aspect-square items-center justify-center rounded border border-dashed border-line-strong text-muted">
      {label}
    </div>
  );
}

async function loadExample(name: string) {
  const blob = await (await fetch(`/${name}.jpg`)).blob();
  return new File([blob], `${name}.jpg`, { type: "image/jpeg" });
}

/** Both forms on this page need two pictures and have an example. */
function PairForm({
  pair,
  examples,
  loading,
  action,
  onChoose,
  onSend,
  children,
}: {
  pair: Pair;
  examples: [string, string];
  loading: boolean;
  action: string;
  onChoose: (change: Partial<Pair>) => void;
  onSend: () => void;
  children?: ReactNode;
}) {
  return (
    <Card>
      <div className="grid grid-cols-2 gap-4">
        {(["before", "after"] as const).map((name) => (
          <div key={name} className="min-w-0 space-y-3">
            <Preview
              file={pair[name]}
              label={name === "before" ? "Before" : "After"}
            />
            <Input
              label={name === "before" ? "Picture before" : "Picture after"}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="py-1.5"
              onChange={(event) =>
                onChoose({ [name]: event.target.files?.[0] ?? null })
              }
            />
          </div>
        ))}
      </div>
      {children}
      <div className="mt-5 flex flex-wrap gap-2">
        <Button
          disabled={!pair.before || !pair.after}
          loading={loading}
          onClick={onSend}
        >
          {action}
        </Button>
        <Button
          variant="ghost"
          onClick={async () =>
            onChoose({
              before: await loadExample(examples[0]),
              after: await loadExample(examples[1]),
            })
          }
        >
          Use an example
        </Button>
      </div>
    </Card>
  );
}

/** Keeps two pictures and sends them. A new picture deletes the old answer. */
function usePair<T>(path: () => string) {
  const [pair, setPair] = useState<Pair>({ before: null, after: null });
  const send = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.append("before", pair.before!);
      form.append("after", pair.after!);
      return api.post<T>(path(), form);
    },
  });
  function choose(change: Partial<Pair>) {
    setPair((old) => ({ ...old, ...change }));
    send.reset();
  }
  return { pair, send, choose };
}

function OneBuilding() {
  const { pair, send, choose } = usePair<Answer>(() => "/compare");
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[1.7fr_1fr]">
      <PairForm
        pair={pair}
        examples={["example-before", "example-after"]}
        loading={send.isPending}
        action="Compare"
        onChoose={choose}
        onSend={() => send.mutate()}
      />
      <Card title="Result">
        <FormError>{send.error?.message}</FormError>
        {send.data ? (
          <div role="status">
            <p className="text-4xl font-extrabold">
              {send.data.destroyed ? "Destroyed" : "Standing"}
            </p>
            <p className="mt-2">
              The network is {percent(send.data.probability)} sure that the
              building is destroyed. From {percent(send.data.limit)} on it says
              “destroyed”.
            </p>
          </div>
        ) : (
          !send.error && (
            <p className="text-muted">
              Choose two pictures with the building in the middle. Each should
              show about 64 by 64 metres. They are not saved.
            </p>
          )
        )}
      </Card>
    </div>
  );
}

function ScanResult({ scan }: { scan: Scan }) {
  const [picture, setPicture] = useState<"before" | "after">("after");
  const alarms = scan.cells.filter((c) => c.probability >= scan.limit);
  const [size, setSize] = useState(1); // width divided by height
  return (
    <Card
      title={`${alarms.length} of ${scan.cells.length} places may have a destroyed building`}
      action={
        <Choice
          label="Picture"
          value={picture}
          onChange={setPicture}
          options={[
            ["before", "Before"],
            ["after", "After"],
          ]}
        />
      }
    >
      <div className="relative" role="status">
        <img
          src={scan[picture]}
          alt={`The area ${picture} the disaster`}
          className="w-full rounded"
          onLoad={({ currentTarget: image }) =>
            setSize(image.naturalWidth / image.naturalHeight)
          }
        />
        {alarms.map((cell) => (
          <span
            key={`${cell.x} ${cell.y}`}
            title={percent(cell.probability)}
            className="absolute border-2 border-[#ff3b30]"
            style={{
              left: `${(cell.x - scan.cell / 2) * 100}%`,
              top: `${(cell.y - (scan.cell * size) / 2) * 100}%`,
              width: `${scan.cell * 100}%`,
              height: `${scan.cell * size * 100}%`,
              background: `rgb(255 59 48 / ${0.45 * cell.probability})`,
            }}
          />
        ))}
      </div>
      <p className="mt-3 text-sm text-muted">
        Each square is 22 metres wide. The app moved the second picture onto the
        first one, because two flights never show exactly the same place.
      </p>
    </Card>
  );
}

function WholeArea() {
  const [width, setWidth] = useState("400");
  const { pair, send, choose } = usePair<Scan>(() => `/scan?width=${width}`);
  return (
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_1.2fr]">
      <PairForm
        pair={pair}
        examples={["scan-before", "scan-after"]}
        loading={send.isPending}
        action="Scan the area"
        onChoose={(change) => {
          choose(change);
          setWidth("400");
        }}
        onSend={() => send.mutate()}
      >
        <div className="mt-4 max-w-60">
          <Input
            label="Width of the first picture in metres"
            type="number"
            min={100}
            max={600}
            value={width}
            onChange={(event) => setWidth(event.target.value)}
          />
        </div>
      </PairForm>
      {send.data ? (
        <ScanResult scan={send.data} />
      ) : (
        <Card title="Result">
          <FormError>{send.error?.message}</FormError>
          {!send.error && (
            <p className="text-muted">
              No list of buildings is needed. The network looks at every place
              of the area. This takes some seconds, and the pictures are not
              saved.
            </p>
          )}
        </Card>
      )}
    </div>
  );
}

export function ComparePage() {
  const [mode, setMode] = useState<"building" | "area">("building");
  return (
    <>
      <PageHeader
        title="Compare pictures"
        subtitle="Two pictures from above, before and after a disaster. From a satellite, an aeroplane or a drone."
      >
        <Choice
          label="What do the pictures show?"
          value={mode}
          onChange={setMode}
          options={[
            ["building", "One building"],
            ["area", "Whole area"],
          ]}
        />
      </PageHeader>
      {mode === "building" ? <OneBuilding /> : <WholeArea />}
    </>
  );
}
