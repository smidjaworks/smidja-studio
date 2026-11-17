// The picked look's fields (looks canvas, L1a): its name, the name its exports carry ("exported
// as", her name and the look's slug: walk@frost-staff), written as a field is left, and render its
// picture… (the edit dialog, L5), make it the default and remove look….

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { TextField } from "../../ui/fields.js";
import * as api from "../../lib/api.js";
import { ConfirmButton } from "./fields.js";
import type { Act, Character, CharacterLook } from "./state.js";
import { t } from "../../lib/i18n.js";

type LookFieldsProps = { character: Character; look: CharacterLook; act: Act; onPicture: (() => void) | null };

// A field written when it is left or Enter is pressed, and only when it changed.
function useWritten(start: string, write: (value: string) => unknown) {
  const [value, setValue] = useState(start);
  const keep = () => { if (value.trim() && value.trim() !== start) write(value.trim()); };
  return { value, onInput: (event: { currentTarget: HTMLInputElement }) => setValue(event.currentTarget.value), onBlur: keep, onEnter: keep };
}

export function LookFields({ character, look, act, onPicture }: LookFieldsProps): JSX.Element {
  const save = (change: { name?: string; slug?: string; is_default?: boolean }) => act(api.catalog.looks.save({ id: look.id, ...change }));
  const name = useWritten(look.name, (value) => save({ name: value }));
  const slug = useWritten(look.slug, (value) => save({ slug: value }));
  return (
    <div class="look-fields">
      <TextField label={t("name")} maxLength={64} {...name} />
      <TextField label={t("exported as")} maxLength={48} {...slug} />
      <span class="hint">{character.name} · {t("her animations in this look are exported as walk@{slug}", { slug: look.slug })}</span>
      <div class="cat-row">
        <button type="button" class="btn tonal small" disabled={!onPicture} onClick={() => onPicture?.()}
          title={onPicture ? t("her portrait and the items, through an edit pipeline") : t("her portrait needs to be a picture of the library")}>{t("render its picture…")}</button>
        <button type="button" class="btn text small" disabled={look.is_default} onClick={() => save({ is_default: true })}>
          {look.is_default ? t("the default") : t("make it the default")}</button>
        <ConfirmButton what={t("this look")} kind={t("look")} also={t("its own animations go with it; the items stay")}
          onConfirm={() => act(api.catalog.looks.remove(look.id), t("removed {name}", { name: look.name }))} />
      </div>
    </div>
  );
}
