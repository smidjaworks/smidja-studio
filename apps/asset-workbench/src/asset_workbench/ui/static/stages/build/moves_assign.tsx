// The sheet's moves to a catalog character (M5, moves_sheet.tsx): each to the anim type of its
// name, for the direction the picture faces (a one-direction character's only one). A slot that
// points elsewhere is named, and the button becomes "replace and assign".

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { faceOf } from "./moves_model.js";
import type { AnimType, BuiltSheet, MovesCharacter } from "./moves_model.js";
import { directionsOf } from "../../shared/assign_model.js";

type Character = Schema<"Character">;

type AssignMovesProps = {
  sheet: BuiltSheet; types: AnimType[]; characters: Character[]; character: MovesCharacter | null;
  owner: string; onOwner: (id: string) => void; faces: string;
};

// The directions the moves go to on a character: its one, or the way the picture faces; null
// when the character has no such direction.
function directionsFor(who: Character | null, direction: string): string[] | null {
  if (!who) return null;
  if (who.directions === 1) return [""];
  return directionsOf(who.directions).includes(direction) ? [direction] : null;
}

// Every move with an anim type of its name, assigned from the newest copy of the sheet in assets.
async function sendMoves(sheet: BuiltSheet, moves: AnimType[], who: Character, directions: string[] | null, replace: boolean): Promise<number> {
  const entries = (await api.library.list()).entries
    .filter((entry) => entry.kind === "sheet" && entry.exists !== false && (entry.provenance || {}).set === sheet.set)
    .sort((a, b) => String(b.created).localeCompare(String(a.created)));
  if (!entries.length) throw new Error(t("the sheet is not in assets yet"));
  for (const type of moves) {
    await api.catalog.animations.assign({ entry_id: entries[0].id, use: "sheet", animation: type.name, character_id: who.id,
      anim_type_id: type.id, directions, replace });
  }
  return moves.length;
}

// Who the moves go to, where, and the assign with its conflict and what it did.
function useAssign({ sheet, types, characters, owner, faces }: AssignMovesProps) {
  const showBanner = useBanner();
  const action = useAction({ inline: true });
  const [hasConflict, setConflict] = useState(false);
  const [done, setDone] = useState<number | null>(null);
  const who = characters.find((one) => one.id === owner) || null;
  const typeOf = (move: string) => types.find((type) => type.name === move);
  const face = faceOf(faces);
  const directions = directionsFor(who, face.direction);
  const moves = sheet.moves.map(typeOf).filter((type): type is AnimType => !!type);
  const assign = (replace: boolean) => action.run(() => sendMoves(sheet, moves, who!, directions, replace).catch((error) => {
    if (error && error.code === "catalog.slot_taken") setConflict(true);
    throw error;
  }), {
    onDone: (count: number) => { setDone(count); showBanner.done(tn(count, "assigned {n} move to {name}", "assigned {n} moves to {name}", { name: who!.name })); },
  }); // the assign button shows only with someone chosen
  return { action, hasConflict, done, who, typeOf, face, directions, moves, assign };
}

type Assign = ReturnType<typeof useAssign>;

export function AssignMoves(props: AssignMovesProps): JSX.Element {
  const { sheet, characters, character, owner, onOwner } = props;
  const assign = useAssign(props);
  const { who, action } = assign;
  return (
    <div class="moves-assign">
      <div class="moves-head"><span class="field-cap">{t("then · into the catalog")}</span><span class="grow"></span>
        {!character && <SelectBox label={t("character")} value={owner}
          options={[{ value: "", label: t("no one") }, ...characters.map((one) => ({ value: one.id, label: one.name }))]}
          onChange={(e) => onOwner(e.currentTarget.value)} />}</div>
      {who && <AssignList sheet={sheet} assign={assign} />}
      {who && <AssignBar assign={assign} name={who.name} />}
      <DialogError error={action.problem} />
    </div>
  );
}

// Where each of the sheet's moves goes, or why it cannot.
function AssignList({ sheet, assign }: { sheet: BuiltSheet; assign: Assign }): JSX.Element {
  const { typeOf, directions, face } = assign;
  return (
    <ul class="moves-assign-list">
      {sheet.moves.map((move) => <li key={move}><b>{move}</b> <span class="hint">{typeOf(move)
        ? t("→ {type} · {where}", { type: move, where: directions ? (directions[0] || t("its one direction")) : t("no {side} direction", { side: tw(face.label) }) })
        : t("no anim type called {name}: add it in setup", { name: move })}</span></li>)}
    </ul>
  );
}

function AssignBar({ assign, name }: { assign: Assign; name: string }): JSX.Element {
  const { action, done, hasConflict, directions, moves } = assign;
  return (
    <div class="moves-knobs">
      <span class="hint grow">{done !== null ? tn(done, "{n} move assigned; its slots wait for review", "{n} moves assigned; their slots wait for review")
        : hasConflict ? t("a slot already points at another file") : t("slots go to needs review")}</span>
      <button type="button" class="btn tonal" disabled={action.busy || done !== null || !directions || !moves.length}
        onClick={() => assign.assign(hasConflict)}>{hasConflict ? t("replace and assign") : tn(moves.length, "assign {n} to {name}", "assign {n} to {name}", { name })}</button>
    </div>
  );
}
