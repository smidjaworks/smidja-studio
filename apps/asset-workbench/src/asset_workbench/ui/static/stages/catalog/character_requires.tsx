// Two parts of a character's details: how tall it stands (SpriteSize) and what it requires (its
// template's animations, plus the ones added and minus the ones removed here).

import type { JSX } from "preact";
import { SelectBox } from "../../ui/select.js";
import { NumberField } from "../../ui/fields.js";
import { IconX } from "../../ui/icons.js";
import { Chip } from "../../ui/chip.js";
import { CatFold } from "./cat_fold.js";
import { HEIGHT_OFF } from "../../shared/anim_play.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { NO_TEMPLATE } from "./character_model.js";
import type { CharacterDraft } from "./character_model.js";
import type { Act, AnimType, CatalogData, Character } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type SpriteSizeProps = {
  draft: CharacterDraft;
  set: (change: Partial<CharacterDraft>) => void;
  character: Character | undefined;
  inherited: number | null;
  // Inside a form row, whose caption already names the field: its label is then for screen readers only.
  hideLabel?: boolean;
};

// "sprite size": the height the character stands at in the game's pixels, and what its linked
// frame sets measure. The sets are read from the animations that link them, so the chip is a
// finding, not a field; "use median" sets the height from it. A variant that leaves the field
// blank stands as tall as its original (shown as the placeholder). "measure the portrait" sets it
// from the portrait instead, for a character no set is linked to yet. The field's caption is over its
// box, so the chip and the buttons are a row as tall as the box, at the foot beside it.
export function SpriteSize({ draft, set, character, inherited, hideLabel = false }: SpriteSizeProps): JSX.Element {
  const id = draft.id;
  const [sizes] = useAnswer(() => (id ? api.catalog.characters.sizes(id) : null), [id, character && character.updated], { empty: null });
  const stands = Number(draft.standing_height) || inherited || 0;
  const sets = sizes ? sizes.sets : [];
  // Amber once a linked set stands off by more than any view lets pass.
  const isDrifting = stands > 0 && sets.some((s) => Math.abs(s.median - stands) > stands * HEIGHT_OFF);
  const spread = sizes && sets.length ? (sizes.min === sizes.max ? `${sizes.min} px` : `${sizes.min}–${sizes.max} px`) : "";
  const title = sets.map((s) => t("{name}: {median} px ({n} frames)", { name: s.name, median: s.median, n: s.frames })).join("\n");
  return (
    <div class="cat-sprite-size">
      <NumberField label={t("standing height")} unit={t("px tall")} min="1" max="4096" value={draft.standing_height} hideLabel={hideLabel}
        placeholder={inherited ? String(inherited) : ""}
        title={t("how tall the character stands in the game's own pixels; pick, edit and normalise bring frames to it")}
        onInput={(e) => set({ standing_height: e.currentTarget.value })} />
      <div class="cat-row">
        {id && <span class={"badge" + (isDrifting ? " warn" : sets.length ? " ok" : "")} title={title || t("no linked frame set has been measured yet")}>
          {sets.length ? tn(sets.length, "{n} set · {spread}", "{n} sets · {spread}", { spread }) : t("no linked sets measured")}</span>}
        {id && <button type="button" class="btn tonal small" disabled={!sets.length}
          title={t("set the standing height to the median of the linked sets")}
          onClick={() => { if (sizes) set({ standing_height: String(sizes.median) }); }}>{t("use median")}</button>}
        {id && <MeasurePortrait id={id} hasPortrait={!!(character && character.portrait && character.portrait.kind === "library")}
          onHeight={(height) => set({ standing_height: String(height) })} />}
        {!draft.standing_height && inherited ? <span class="hint">{t("stands as tall as its original: {n} px", { n: inherited })}</span> : null}
      </div>
    </div>
  );
}

type MeasurePortraitProps = { id: string; hasPortrait: boolean; onHeight: (height: number) => void };

// The character's height in its portrait, measured on the server (its silhouette's box), as the
// standing height: in the portrait's pixels, the ones its renders and their frame sets share.
function MeasurePortrait({ id, hasPortrait, onHeight }: MeasurePortraitProps): JSX.Element {
  const showBanner = useBanner();
  const { busy, run } = useAction();
  const measure = () => run(() => api.catalog.characters.portraitHeight(id), {
    onDone: (found: { height: number }) => { onHeight(found.height); showBanner.done(t("stands {n} px tall in its portrait", { n: found.height })); },
  });
  return (
    <button type="button" class="btn tonal small" disabled={!hasPortrait || busy} onClick={measure}
      title={hasPortrait ? t("set the standing height to how tall it stands in its portrait") : t("give it a portrait from the assets first")}>
      {busy ? t("measuring…") : t("measure the portrait")}</button>
  );
}

// The template choice: no template, or one of the catalog's with how many animations it holds.
export const templateOptions = (data: CatalogData): Choice[] =>
  [{ value: NO_TEMPLATE, label: t("no template") }, ...data.templates.map((one) => ({ value: one.id, label: one.name, detail: tn(one.anim_type_ids.length, "{n} animation", "{n} animations") }))];

type RequirementChipProps = { kind: "" | "added" | "removed"; label: string; onClick: () => void; children: Children };

// A requirement: × takes it away (or the added one off); a removed one is brought back.
function RequirementChip({ kind, label, onClick, children }: RequirementChipProps): JSX.Element {
  return (
    <Chip className={"cat-req " + kind} title={label} label={label} onClick={onClick}>
      {children}{kind === "" || kind === "added" ? <> <IconX size="xs" /></> : ""}</Chip>
  );
}

type RequirementsProps = { data: CatalogData; character: Character; act: Act };

export function Requirements({ data, character, act }: RequirementsProps): JSX.Element {
  const types = new Map(data.anim_types.map((a) => [a.id, a]));
  const template = data.templates.find((one) => one.id === character.template_id);
  const base = new Set(template ? template.anim_type_ids : []);
  const extras = character.extras || {};
  const set = (typeId: string, mode: BodyOf<"setRequirement">["mode"]) =>
    act(api.catalog.setRequirement({ character_id: character.id, anim_type_id: typeId, mode }));
  const typesOf = (ids: Iterable<string>) => [...ids].map((id) => types.get(id)).filter((a): a is AnimType => !!a);
  const added = Object.keys(extras).filter((id) => extras[id] === "add" && !base.has(id));
  const addable = data.anim_types.filter((a) => !(base.has(a.id) && extras[a.id] !== "remove") && extras[a.id] !== "add");
  const required = typesOf(base).filter((a) => extras[a.id] !== "remove").length + added.length;
  const summary = (template ? template.name + " · " : "") + tn(required, "{n} animation", "{n} animations");
  return (
    <CatFold id="requires" title={t("requires")} summary={summary}>
      <div class="cat-row">
        <SelectBox label={t("template")} value={character.template_id || NO_TEMPLATE} placeholder={t("no template")} options={templateOptions(data)}
          onChange={(e) => act(api.catalog.applyTemplate({ character_id: character.id, template_id: e.currentTarget.value || null, clear_overrides: false }))} />
        <span class="hint">{template ? t("a template is live: changing it in Setup changes every character that uses it") : t("pick a template, or add animations one by one")}</span>
      </div>
      <div class="cat-chips row gap-8">
        {typesOf(base).map((a) => extras[a.id] === "remove"
          ? <RequirementChip key={a.id + "removed"} kind="removed" label={t("bring back {name}", { name: a.name })} onClick={() => set(a.id, "default")}>{t("{name} (removed)", { name: a.name })}</RequirementChip>
          : <RequirementChip key={a.id} kind="" label={t("stop requiring {name}", { name: a.name })} onClick={() => set(a.id, "remove")}>{a.name}</RequirementChip>)}
        {typesOf(added).map((a) =>
          <RequirementChip key={a.id + "added"} kind="added" label={t("remove the added {name}", { name: a.name })} onClick={() => set(a.id, "default")}>{t("{name} (added)", { name: a.name })}</RequirementChip>)}
        {addable.length > 0 && <SelectBox label={t("add an animation")} placeholder={t("add an animation…")} value=""
          options={addable.map((a) => ({ value: a.id, label: a.name }))} onChange={(e) => set(e.currentTarget.value, "add")} />}
      </div>
      <p class="hint">{t("A removed requirement keeps any work already done: that row stays in the matrix, marked extra.")}</p>
    </CatFold>
  );
}
