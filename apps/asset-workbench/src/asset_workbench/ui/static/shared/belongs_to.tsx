// *Belongs to…* on a frame set (sets and characters canvas 2026-11-23, C1): whose the set is, said
// by hand, for a set nothing gave a character (one taken from a video, a folder, a tool), or to
// give it to another. The set bar's *this set* menu and the assets' tree rows open it; the choice
// is the set's row's (`POST /framesets/character`), so the tree, the set bar and the catalog's
// *sets* line group it under that character from then on.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { Captioned } from "../ui/fields.js";
import { SelectBox } from "../ui/select.js";
import { useAction } from "../ui/action.js";
import * as api from "../lib/api.js";
import { characterLabel, familyOrder } from "./set_characters.js";
import type { SetCharacter } from "./set_characters.js";
import { t } from "../lib/i18n.js";

// The set asked about: its catalog id, its name, the folder of its project (null: the open game)
// and whose it is now.
export type BelongingSet = { id: string; name: string; project: string | null; character_id?: string | null };

const NOBODY = "";

// Nobody first, then every character, a variation after its base and named under it.
function ownerChoices(characters: SetCharacter[]): Choice[] {
  return [
    { value: NOBODY, label: t("no character"), detail: t("the set stands apart") },
    ...familyOrder(characters).map((one) => ({ value: one.id, label: characterLabel(one, characters), detail: one.variant_of ? t("a variation") : undefined })),
  ];
}

type BelongsToDialogProps = {
  set: BelongingSet;
  characters: SetCharacter[];
  onClose: () => void;
  onDone: (row: Answer<"setFrameSetCharacter">) => void;
};

export function BelongsToDialog({ set, characters, onClose, onDone }: BelongsToDialogProps): JSX.Element {
  const [chosen, setChosen] = useState(set.character_id || NOBODY);
  const { busy, problem, run } = useAction({ inline: true });
  const save = () => run(() => api.framesets.setCharacter(set.project, { set_id: set.id, character_id: chosen || null }), { onDone });
  return (
    <Dialog label={t("belongs to")} size="small" locked={busy} onClose={onClose}>
      <DialogHeader title={t("whose is {set}?", { set: set.name })} onClose={onClose} />
      <div class="dialog-body">
        <Captioned label={t("belongs to")}>
          <SelectBox label={t("belongs to")} value={chosen} options={ownerChoices(characters)}
            onChange={(event) => setChosen(event.currentTarget.value)} />
        </Captioned>
        <p class="hint">{t("Its sets are grouped under the character in assets, in the set bar and in the catalog.")}</p>
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || chosen === (set.character_id || NOBODY)} aria-busy={busy} onClick={save}>{t("save")}</button>
      </div>
    </Dialog>
  );
}

// The row a set's menu offers: *belongs to…*, or *belongs to <name>…* once the set has a character.
export function belongsLabel(characterId: string | null | undefined, characters: SetCharacter[]): string {
  const owner = characterId ? characters.find((one) => one.id === characterId) : undefined;
  return owner ? t("belongs to {name}…", { name: characterLabel(owner, characters) }) : t("belongs to…");
}

// What a host says once the set's character is said.
export function belongedLine(row: Answer<"setFrameSetCharacter">, characters: SetCharacter[]): string {
  const owner = row.character_id ? characters.find((one) => one.id === row.character_id) : undefined;
  return owner ? t("{set} belongs to {name}", { set: row.name, name: characterLabel(owner, characters) }) : t("{set} belongs to no character", { set: row.name });
}
