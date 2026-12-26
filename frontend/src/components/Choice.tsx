import { cx } from "./ui";

/** A row of buttons, one of them is chosen. */
export function Choice<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: [T, string][];
  onChange: (value: T) => void;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="flex rounded-control border border-line-strong bg-surface p-0.5"
    >
      {options.map(([key, text]) => (
        <button
          key={key}
          type="button"
          aria-pressed={key === value}
          onClick={() => onChange(key)}
          className={cx(
            "cursor-pointer rounded-md px-3 py-1.5 text-sm font-semibold",
            key === value ? "bg-accent text-on-accent" : "hover:bg-hover",
          )}
        >
          {text}
        </button>
      ))}
    </div>
  );
}
