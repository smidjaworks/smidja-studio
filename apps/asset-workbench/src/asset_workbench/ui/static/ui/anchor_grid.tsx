// A 3×3 picker of where something stays put as it is resized or placed: top-left to bottom-right.
// `options` maps a cell (0-8, row by row: 4 the centre, 7 the bottom-centre) to the value it stands
// for and the words it is named by; a cell not in it is drawn but cannot be chosen, so a caller
// offers only what it can do, and `onChange` is handed one of those values. `caption` goes beside it.

import type { ComponentChildren, JSX } from "preact";

type AnchorOption<T extends string> = { value: T; label: string };

type AnchorGridProps<T extends string> = {
  label: string;
  value: T;
  options: Record<number, AnchorOption<T>>;
  onChange: (value: T) => void;
  caption?: ComponentChildren;
};

export function AnchorGrid<T extends string>({ label, value, options, onChange, caption = null }: AnchorGridProps<T>): JSX.Element {
  return (
    <div class="anchor-grid-row">
      <div class="anchor-grid" role="group" aria-label={label}>
        {Array.from({ length: 9 }, (_, cell) => {
          const option: AnchorOption<T> | undefined = options[cell];
          const isOn = !!option && option.value === value;
          return (
            <button type="button" key={cell} class={"anchor-cell" + (isOn ? " on" : "")} disabled={!option}
              aria-pressed={option ? isOn : undefined} aria-label={option ? option.label : undefined} title={option ? option.label : undefined}
              onClick={() => option && onChange(option.value)}></button>
          );
        })}
      </div>
      {caption && <span class="anchor-grid-caption">{caption}</span>}
    </div>
  );
}
