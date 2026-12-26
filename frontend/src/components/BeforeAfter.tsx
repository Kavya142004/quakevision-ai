import { useState } from "react";

/** Two pictures of the same place on top of each other. The slider moves the border between them. */
export function BeforeAfter() {
  const [border, setBorder] = useState(48);
  return (
    <figure>
      <div className="relative aspect-4/3 overflow-hidden rounded-card">
        <img
          src="/landing-after.jpg"
          alt="İslahiye after the earthquake, collapsed buildings"
          className="size-full object-cover"
        />
        <img
          src="/landing-before.jpg"
          alt="The same place before the earthquake"
          className="absolute inset-0 size-full object-cover"
          style={{ clipPath: `inset(0 ${100 - border}% 0 0)` }}
        />
        <div
          className="absolute inset-y-0 w-1 -translate-x-1/2 bg-white"
          style={{ left: `${border}%` }}
        >
          <span
            className="absolute top-1/2 left-1/2 flex h-12 w-7 -translate-1/2 items-center justify-center rounded-full bg-white text-[#221c38]"
            aria-hidden
          >
            ||
          </span>
        </div>
        <input
          type="range"
          min="0"
          max="100"
          value={border}
          onChange={(event) => setBorder(Number(event.target.value))}
          aria-label="Move between before and after"
          className="absolute inset-0 size-full cursor-ew-resize opacity-0"
        />
      </div>
      <figcaption className="mt-3 flex justify-between gap-4 text-sm text-[#b9b1d4]">
        <span>December 2022</span>
        <span>February 2023</span>
      </figcaption>
    </figure>
  );
}
