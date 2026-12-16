// One seed, to type or to draw again (`.seed-field`; assets canvas 2026-12-16, 4): the field, a
// button that puts another random seed in it, and the seed the picture was made with beside them.
// For a dialog that renders one thing once; how many seeds a maker renders is `RenderOptions`.

import type { JSX } from "preact";
import { Captioned, TextField } from "../ui/fields.js";
import { IconDice } from "../ui/icons.js";
import { t } from "../lib/i18n.js";
import { randomSeed } from "../lib/seeds.js";

type SeedFieldProps = { value: string; onInput: (seed: string) => void; was: number | null; onEnter?: () => void };

export function SeedField({ value, onInput, was, onEnter }: SeedFieldProps): JSX.Element {
  return (
    <Captioned label={t("seed")} className="seed-field">
      <div class="ropt-tick">
        <TextField bare label={t("seed")} className="select text mono" value={value} autoFocus
          onInput={(event) => onInput(event.currentTarget.value)} onEnter={onEnter} />
        <button type="button" class="btn tonal small" onClick={() => onInput(String(randomSeed()))}><IconDice size="sm" /> {t("another")}</button>
        {was !== null && <span class="hint">{t("it was made with {seed}", { seed: was })}</span>}
      </div>
    </Captioned>
  );
}
