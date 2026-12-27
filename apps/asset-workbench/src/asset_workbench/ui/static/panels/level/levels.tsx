// The levels place: every area of the catalog drawn as a level, a card each (its layers stacked as a
// picture, its size, who stands in it), and "+ level", which makes a new area with its level and the
// backgrounds of a layer preset. A card opens the level's editor (?level=<area id>, editor.tsx); its
// ⋯ menu opens or removes it (canvas 2026-10-24, 1A). A level is the catalog's area: its parallax
// layers are the same rows as catalog › Backgrounds, and removing the level removes the area and them.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { placeItem, setHashParams, useHashParam } from "../../lib/route.js";
import { refusedBy, useBanner } from "../../ui/banner.js";
import { areaKindLabel, areaKindOptions } from "../../shared/catalog_status.js";
import type { AreaKind } from "../../shared/catalog_status.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { FormRow, FormRows } from "../../ui/form_rows.js";
import { useAction } from "../../ui/action.js";
import { IconArrowRight, IconLevel, IconPlus } from "../../ui/icons.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { whenLeftSent } from "../../lib/send_soon.js";
import { tellOwnerGone } from "../../lib/unsaved.js";
import { usePlaceStatus } from "../../lib/place_status.js";
import { CouldNotLoad, EmptySlot, EmptyState, Loading } from "../../ui/empty.js";
import { PageHead } from "../../ui/page_head.js";
import { ItemMenu } from "../../shared/item_menu.js";
import { CatalogRemoveDialog } from "../../shared/catalog_removal.js";
import { LevelEditor } from "./editor.js";
import { LEVEL_SIZE, TILE_SIZE, levelFacts } from "./model.js";
import { t, tn } from "../../lib/i18n.js";

type Card = Schema<"LevelCard">;
type Preset = Schema<"LevelsOverview">["presets"][number];

const kindOf = (value: string): AreaKind => value as AreaKind; // the kind field's options are the kinds

// The area's drawn layers stacked back to front, as the card's picture.
function Stack({ layers }: { layers: Card["layers"] }): JSX.Element {
  const drawn = layers.filter((layer) => layer.drawn && layer.image);
  if (drawn.length === 0) {
    const missing = layers.filter((layer) => layer.status === "missing").length;
    return <EmptySlot className="lv-card-pic" icon={IconLevel}>{layers.length === 0 ? t("no layers yet") : tn(missing, "{n} layer to draw", "{n} layers to draw")}</EmptySlot>;
  }
  return (
    <div class="lv-card-pic">
      {drawn.map((layer) => <span key={layer.name} class="lv-card-layer" style={`background-image:url("${layer.image}")`}></span>)}
    </div>
  );
}

type LevelCardProps = { card: Card; onOpen: () => void; onRemove: () => void };

function LevelCard({ card, onOpen, onRemove }: LevelCardProps): JSX.Element {
  const { area, level, layers, missing, who } = card;
  return (
    <div class="lv-card">
      <button type="button" class="lv-card-open" onClick={onOpen} aria-label={t("open {name}", { name: area.name })}>
        <Stack layers={layers} />
        <span class="lv-card-body">
          <span class="lv-card-title"><b>{area.name}</b><span class="hint">{areaKindLabel(area.kind)}</span></span>
          <span class="hint">{level ? levelFacts(level) : t("not drawn as a level yet")}</span>
          <span class="lv-chips">
            <span class="chip">{tn(layers.length, "{n} layer", "{n} layers")}</span>
            {missing > 0 && <span class="chip warn">{t("{n} missing", { n: missing })}</span>}
            {who.map((each) => <span key={each.name} class="chip">{each.name}{each.count > 1 ? ` ×${each.count}` : ""}</span>)}
          </span>
        </span>
      </button>
      <span class="lv-card-menu"><ItemMenu label={t("more for {name}", { name: area.name })}
        items={[{ id: "open", label: t("open"), icon: <IconArrowRight size="md" />, onPick: onOpen }]} onRemove={onRemove} /></span>
    </div>
  );
}

type Draft = { name: string; kind: AreaKind; preset_id: string; w: string; h: string; tile: string };
type NewLevelProps = { presets: Preset[]; onMade: (areaId: string) => void; onClose: () => void };

// The new level's rows: its name, kind, preset and size.
function NewLevelFields({ draft, presets, onDraft }: { draft: Draft; presets: Preset[]; onDraft: (draft: Draft) => void }): JSX.Element {
  const options = [{ value: "", label: t("none") }, ...presets.map((preset) => ({ value: preset.id, label: preset.name, detail: tn(preset.layers, "{n} layer", "{n} layers") }))];
  const set = (patch: Partial<Draft>): void => onDraft({ ...draft, ...patch });
  return (
    <>
      <FormRow label={t("name")}>
        <TextField bare label={t("name")} value={draft.name} placeholder={t("Whispering Woods 1-1")} autoFocus={true} onInput={(e) => set({ name: e.currentTarget.value })} />
      </FormRow>
      <FormRow label={t("kind")}>
        <SelectBox label={t("kind")} value={draft.kind} options={areaKindOptions()} onChange={(e) => set({ kind: kindOf(e.currentTarget.value) })} />
      </FormRow>
      <FormRow label={t("layer preset")}>
        <SelectBox label={t("layer preset")} value={draft.preset_id} options={options} onChange={(e) => set({ preset_id: e.currentTarget.value })} />
      </FormRow>
      <FormRow label={t("width")} narrow><span class="set-knob"><NumberField label={t("width")} unit="px" min={LEVEL_SIZE[0]} max={LEVEL_SIZE[1]} step={16} value={draft.w} onInput={(e) => set({ w: e.currentTarget.value })} /></span></FormRow>
      <FormRow label={t("height")} narrow><span class="set-knob"><NumberField label={t("height")} unit="px" min={LEVEL_SIZE[0]} max={LEVEL_SIZE[1]} step={16} value={draft.h} onInput={(e) => set({ h: e.currentTarget.value })} /></span></FormRow>
      <FormRow label={t("tile")} narrow><span class="set-knob"><NumberField label={t("tile")} unit="px" min={TILE_SIZE[0]} max={TILE_SIZE[1]} value={draft.tile} onInput={(e) => set({ tile: e.currentTarget.value })} /></span></FormRow>
    </>
  );
}

function NewLevel({ presets, onMade, onClose }: NewLevelProps): JSX.Element {
  const [draft, setDraft] = useState<Draft>({ name: "", kind: "level", preset_id: presets[0]?.id || "", w: "1920", h: "360", tile: "16" });
  // run ignores a second Enter while the first runs, so no second level is made.
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  const make = (): void => {
    run(() => api.levels.make({ name: draft.name.trim(), kind: draft.kind, preset_id: draft.preset_id || null, w: Number(draft.w), h: Number(draft.h), tile: Number(draft.tile) }),
      { onDone: (made) => onMade(made.area_id) });
  };
  return (
    <Dialog label={t("new level")} size="rows" onClose={onClose} locked={isBusy}>
      <DialogHeader title={t("new level")} onClose={onClose} />
      <FormRows>
        <NewLevelFields draft={draft} presets={presets} onDraft={setDraft} />
        <DialogError error={problem} />
      </FormRows>
      <DialogFoot outcome={t("an area of the catalog, drawn as a level")} onCancel={onClose}
        commit={t("make the level")} disabled={!draft.name.trim()} busy={isBusy} onCommit={make} />
    </Dialog>
  );
}

type LevelsBodyProps = { cards: Card[] | null; onMake: () => void; onOpen: (areaId: string) => void; onRemove: (card: Card) => void };

function LevelsBody({ cards, onMake, onOpen, onRemove }: LevelsBodyProps): JSX.Element {
  if (cards === null) return <Loading>{t("reading the levels…")}</Loading>;
  if (cards.length === 0) {
    return <EmptyState icon={IconLevel} title={t("no levels yet")}
      action={<button type="button" class="btn filled" onClick={onMake}>{t("make a level")}</button>}>{t("A level is an area of the catalog: its backgrounds are the parallax layers, and the sprites placed in it are the catalog's slots.")}</EmptyState>;
  }
  return <div class="lv-cards">{cards.map((card) => <LevelCard key={card.area.id} card={card} onOpen={() => onOpen(card.area.id)} onRemove={() => onRemove(card)} />)}</div>;
}

type LevelsPlaceProps = { version: number; onChanged: () => void };

export function LevelsPlace({ version, onChanged }: LevelsPlaceProps): JSX.Element {
  const showBanner = useBanner();
  const open = useHashParam("level");
  const [isMaking, setMaking] = useState(false);
  const [removing, setRemoving] = useState<Card | null>(null);
  const overview = useAnswer(() => (open ? null : whenLeftSent().then(api.levels.overview)), [version, open], { onErrorShown: showBanner.error });
  const { answer: data, reload: load } = overview;
  const go = (areaId: string): void => setHashParams({ level: areaId }, { push: true });
  usePlaceStatus([!open && data !== null && tn(data.levels.length, "{n} level", "{n} levels")]);
  if (open) return <LevelEditor key={open} areaId={open} version={version} onBack={() => setHashParams({ level: null })} />;
  const remove = (card: Card) => api.catalog.areas.remove(card.area.id)
    .then(() => { tellOwnerGone({ kind: "area", id: card.area.id }); showBanner.done(t("removed {name}", { name: card.area.name })); load(); onChanged(); })
    .catch(refusedBy(showBanner));
  return (
    <div class="stage">
      <PageHead title={t("levels")} place={placeItem("levels")} count={data !== null && tn(data.levels.length, "{n} level", "{n} levels")}
        hint={t("every area of the catalog, drawn as a level: its parallax, who stands where")}>
        <button type="button" class="btn filled small" disabled={data === null} onClick={() => setMaking(true)}><IconPlus size="md" /> {t("level")}</button>
      </PageHead>
      <div class="stage-body">{overview.error && data === null
        ? <CouldNotLoad title={t("the levels could not be read")} error={overview.error} onRetry={load} />
        : <LevelsBody cards={data ? data.levels : null} onMake={() => setMaking(true)} onOpen={go} onRemove={setRemoving} />}</div>
      {removing && <CatalogRemoveDialog kind="area" id={removing.area.id} name={removing.area.name}
        onConfirm={() => remove(removing)} onClose={() => setRemoving(null)} />}
      {isMaking && data && <NewLevel presets={data.presets} onClose={() => setMaking(false)}
        onMade={(areaId) => { setMaking(false); onChanged(); go(areaId); }} />}
    </div>
  );
}
