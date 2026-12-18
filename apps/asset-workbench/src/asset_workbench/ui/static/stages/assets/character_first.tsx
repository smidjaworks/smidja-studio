// *sides and moves…* on a picture's page (sides and moves belong to a character, 2026-12-18): a
// picture's other sides and its moves are a character's, so the bar makes it one first, this
// picture its portrait and the first of its gallery, and the catalog opens on the character's
// sides or moves. A picture that already is a character's portrait goes straight there.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { useAction } from "../../ui/action.js";
import { TextField } from "../../ui/fields.js";
import { SelectBox } from "../../ui/select.js";
import { Segmented } from "../../ui/toggles.js";
import { AskFrame } from "../../shared/ask_bar.js";
import { ROLE_OPTIONS } from "../../shared/catalog_status.js";
import type { EditPicture } from "../../shared/edit_modes.js";
import type { Entry } from "./assets_model.js";
import type { AssetsWays } from "./use_handoffs.js";

type Role = BodyOf<"characterFromImages">["role"];
type OnCatalog = NonNullable<AssetsWays["onCatalog"]>;
type View = "sides" | "moves";

type BarProps = { item: Entry; isHeld: boolean; picture: EditPicture; onBack: () => void; onMade: OnCatalog };

// The picture as the route takes it: a render of the open project not kept yet is kept on the way.
const picturesOf = (item: Entry, isHeld: boolean) => (isHeld && item.render_id ? { render_ids: [item.render_id] } : { library_ids: [item.id] });

function CharacterFirstBar({ item, isHeld, picture, onBack, onMade }: BarProps): JSX.Element {
  const [name, setName] = useState(item.label || "");
  const [role, setRole] = useState<Role>("player");
  const [view, setView] = useState<View>("sides");
  const action = useAction();
  const clean = name.trim();
  const make = () => action.run(() => api.catalog.characters.fromImages({ name: clean, role, ...picturesOf(item, isHeld), portrait: 0 }),
    { onDone: (saved: { id: string }) => onMade({ kind: "character", id: saved.id, name: clean, view }) });
  const isBlocked = action.busy || !clean;
  return (
    <AskFrame pictures={[picture]} onBack={onBack} label={t("as a character first")}>
      <span class="ask-what">{t("as a character first")}</span>
      <TextField bare className="select text ask-field" label={t("its name")} placeholder={t("its name")} value={name} maxLength={64}
        autoFocus onInput={(event) => setName(event.currentTarget.value)} onEnter={() => { if (!isBlocked) make(); }} />
      <SelectBox label={t("role")} value={role} options={ROLE_OPTIONS} onChange={(event) => setRole(event.currentTarget.value as Role)} />
      <span class="grow"></span>
      <Segmented label={t("then open")} value={view} options={[["sides", t("its sides")], ["moves", t("its moves")]]} onChange={setView} />
      <button type="button" class="btn filled" disabled={isBlocked} aria-busy={action.busy} onClick={make}>{action.busy ? t("making…") : t("make it")}</button>
    </AskFrame>
  );
}

// `ask` opens the character the picture is the portrait of, else the bar, which `bar` draws.
// `isHere`: the picture is a render of the open project.
export function useCharacterFirst(item: Entry, isHere: boolean, picture: EditPicture, onCatalog: AssetsWays["onCatalog"]) {
  const [isAsking, setAsking] = useState(false);
  useEffect(() => { setAsking(false); }, [item.id]);
  const action = useAction();
  const ask = () => action.run(async () => {
    const { characters } = await api.catalog.read();
    const owner = characters.find(({ portrait }) => portrait?.kind === "library" && portrait.ref === item.id);
    if (owner && onCatalog) onCatalog({ kind: "character", id: owner.id, name: owner.name, view: "sides", isNew: false });
    else setAsking(true);
  });
  const bar = isAsking && onCatalog ? <CharacterFirstBar key={item.id} item={item} isHeld={isHere && item.state !== "kept"} picture={picture} onBack={() => setAsking(false)} onMade={onCatalog} /> : null;
  return { ask, bar, canAsk: !!onCatalog, isBusy: action.busy };
}
