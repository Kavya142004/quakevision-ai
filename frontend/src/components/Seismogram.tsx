type Props = { plot: [number, number][]; label: string; className?: string };

/** 30 seconds of ground movement. The line marks the first wave at second 5. */
export function Seismogram({ plot, label, className }: Props) {
  const top = plot.map(([, high], i) => `${i},${50 - high * 46}`);
  const bottom = plot.map(([low], i) => `${i},${50 - low * 46}`).reverse();
  const first = plot.length / 6;
  return (
    <svg
      viewBox={`0 0 ${plot.length} 100`}
      preserveAspectRatio="none"
      role="img"
      aria-label={label}
      className={className ?? "h-24 w-full"}
    >
      <line
        x1={first}
        x2={first}
        y1="0"
        y2="100"
        stroke="var(--danger)"
        strokeWidth="1.5"
        vectorEffect="non-scaling-stroke"
      />
      <polygon
        points={[...top, ...bottom].join(" ")}
        fill="var(--accent)"
        stroke="var(--accent)"
        strokeWidth="1"
        vectorEffect="non-scaling-stroke"
        strokeLinejoin="round"
      />
    </svg>
  );
}
