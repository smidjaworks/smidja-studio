// The lists the rest of the catalog is built from: the animation types every character may need,
// the templates that require sets of them, the layer presets applied to areas, the slots a look's
// items go in (setup_slots.tsx), and a backup of the
// whole catalog. Each list is a row you open to edit; nothing is written until its save.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { CatFrame } from "./frame.js";
import { useFileInput } from "../../ui/file_input.js";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { IconArrowUp, IconPlus, IconTrash } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { TagRules } from "./tag_rules.js";
import { ItemSlots } from "./setup_slots.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { ConfirmButton, EditableList, Field, FormActions, counted, usedBy } from "./fields.js";
import type { ListFormProps } from "./fields.js";
import { LAYER_OPTIONS } from "../../shared/catalog_status.js";
import { text, wholeField } from "./state.js";
import type { Act, AnimType, CatalogData } from "./state.js";
import { t, tn, tw, w } from "../../lib/i18n.js";

type Template = Schema<"Template">;
type LayerPreset = Schema<"LayerPreset">;
type LayerType = Schema<"BackgroundType">;
type Lists = { data: CatalogData; act: Act };
type AnimTypeDraft = { name: string; category: AnimType["category"]; loops: boolean; frames: string; fps: string };
type PresetLayer = { name: string; type: LayerType };

const CATEGORIES = ["movement", "combat", "reaction", "interaction", "emote"];

type SectionProps = { title: ComponentChildren; hint: ComponentChildren; children?: ComponentChildren };

function Section({ title, hint, children }: SectionProps): JSX.Element {
  return (
    <section class="cat-section panel">
      <div class="cat-row"><h2>{title}</h2><span class="hint">{hint}</span></div>
      {children}
    </section>
  );
}

// ---- animation types ------------------------------------------------------------------

function AnimTypeForm({ data, item, act, onDone }: ListFormProps<AnimType, Lists>): JSX.Element {
  const [draft, setDraft] = useState<AnimTypeDraft>({ name: item.name || "", category: item.category || "movement", loops: item.loops ?? true,
    frames: text(item.frames), fps: text(item.fps) });
  const set = (change: Partial<AnimTypeDraft>) => setDraft((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.animTypes.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, category: draft.category, loops: draft.loops,
      frames: wholeField(draft.frames), fps: wholeField(draft.fps) }), t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  const remove = () =>
    act(api.catalog.animTypes.remove(item.id as string), t("removed {name}; it is gone from every template and character", { name: item.name })).then((removed) => removed && onDone()); // only a saved type offers remove
  return (
    <div class="cat-inline">
      <TextField label={t("name")} value={draft.name} onInput={(e) => set({ name: e.currentTarget.value })} />
      <Field label={t("category")}>
        <SelectBox label={t("category")} value={draft.category} options={CATEGORIES} onChange={(e) => set({ category: e.currentTarget.value as AnimType["category"] })} /></Field>
      <Switch label={t("loops")} checked={draft.loops} onChange={() => set({ loops: !draft.loops })} />
      <NumberField label={t("frames")} value={draft.frames} min={1} onInput={(e) => set({ frames: e.currentTarget.value })} />
      <NumberField label={t("fps")} value={draft.fps} min={1} onInput={(e) => set({ fps: e.currentTarget.value })} />
      <FormActions canSave={!!draft.name.trim()} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what={t("this animation type")} kind={t("animation type")} onConfirm={remove} used={usedBy([
          counted(data.animations.filter((a) => a.anim_type_id === item.id).length, (n) => tn(n, "{n} animation", "{n} animations")),
          counted(data.templates.filter((template) => template.anim_type_ids.includes(item.id as string)).length, (n) => tn(n, "{n} template", "{n} templates")),
        ])} />}
      </FormActions>
    </div>
  );
}

function AnimTypes({ data, act }: Lists): JSX.Element {
  const ids = data.anim_types.map((a) => a.id);
  const move = (index: number, by: number) => {
    const next = [...ids];
    [next[index], next[index + by]] = [next[index + by], next[index]];
    act(api.catalog.animTypes.reorder(next));
  };
  return (
    <EditableList title={t("animation types")} hint={t("the master list every character draws from")} add={t("animation type")} none={t("no animation types yet")}
      items={data.anim_types} Form={AnimTypeForm} formProps={{ data, act }}
      line={(a) => <><b>{a.name}</b> <span class="hint">{a.category} · {a.loops ? t("loops") : t("plays once")}{a.frames ? " · " + t("{n} frames", { n: a.frames }) : ""}{a.fps ? " " + t("at {fps} fps", { fps: a.fps }) : ""}</span></>}
      tools={(a, i) => <button type="button" class="icon-btn" title={t("move up")} aria-label={t("move {name} up", { name: a.name })} disabled={i === 0} onClick={() => move(i, -1)}><IconArrowUp size="md" /></button>} />
  );
}

// ---- templates ------------------------------------------------------------------------

function TemplateForm({ data, item, act, onDone }: ListFormProps<Template, Lists>): JSX.Element {
  const [draft, setDraft] = useState({ name: item.name || "", notes: item.notes || "", anim_type_ids: item.anim_type_ids || [] });
  const toggle = (id: string) => setDraft((now) => ({ ...now,
    anim_type_ids: now.anim_type_ids.includes(id) ? now.anim_type_ids.filter((other) => other !== id) : [...now.anim_type_ids, id] }));
  const users = item.id ? data.characters.filter((c) => c.template_id === item.id).length : 0;
  const save = () =>
    act(api.catalog.templates.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, notes: draft.notes, anim_type_ids: draft.anim_type_ids }),
      users ? tn(users, "saved {name}; {n} character now requires the new set", "saved {name}; {n} characters now require the new set", { name: draft.name }) : t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  const remove = () => act(api.catalog.templates.remove(item.id as string), t("removed {name}; its characters keep their work", { name: item.name })).then((removed) => removed && onDone()); // only a saved template offers remove
  return (
    <div class="cat-inline">
      <TextField label={t("name")} value={draft.name} placeholder={t("Basic Enemy")} onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
      <Field label={t("requires")}>
        <div class="cat-chips">{data.anim_types.map((a) => <Chip key={a.id} on={draft.anim_type_ids.includes(a.id)}
          onClick={() => toggle(a.id)}>{a.name}</Chip>)}</div></Field>
      <FormActions canSave={!!draft.name.trim()} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what={t("this template")} kind={t("template")} onConfirm={remove} used={usedBy([counted(users, (n) => tn(n, "{n} character", "{n} characters"))])} />}
      </FormActions>
    </div>
  );
}

function Templates({ data, act }: Lists): JSX.Element {
  const names = new Map(data.anim_types.map((a) => [a.id, a.name]));
  return (
    <EditableList title={t("requirement templates")} hint={t("a named set of animations, applied to a character, then adjusted")} add={t("template")} none={t("no templates yet")}
      items={data.templates} Form={TemplateForm} formProps={{ data, act }}
      empty={t("\"Basic Enemy = idle, walk, attack, hurt, death\" saves choosing them for every enemy.")}
      line={(template) => <><b>{template.name}</b> <span class="hint">{template.anim_type_ids.map((id) => names.get(id)).filter(Boolean).join(", ") || t("nothing yet")}</span></>} />
  );
}

// ---- layer presets ----------------------------------------------------------------------

function PresetForm({ item, act, onDone }: ListFormProps<LayerPreset, { act: Act }>): JSX.Element {
  const [draft, setDraft] = useState<{ name: string; layers: PresetLayer[] }>({ name: item.name || "", layers: (item.layers || []).map((l) => ({ name: l.name, type: l.type })) });
  const layer = (i: number, change: Partial<PresetLayer>) => setDraft((now) => ({ ...now, layers: now.layers.map((l, at) => (at === i ? { ...l, ...change } : l)) }));
  const save = () =>
    act(api.catalog.layerPresets.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, layers: draft.layers.filter((l) => l.name.trim()) }),
      t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  const remove = () => act(api.catalog.layerPresets.remove(item.id as string), t("removed {name}; areas keep the layers already made", { name: item.name })).then((removed) => removed && onDone()); // only a saved preset offers remove
  return (
    <div class="cat-inline">
      <TextField label={t("name")} value={draft.name} placeholder={t("Parallax forest")} onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
      <div class="cat-layers">
        {draft.layers.map((l, i) => (
          <div class="cat-row" key={i}>
            <TextField label={t("layer {n}", { n: i + 1 })} value={l.name} onInput={(e) => layer(i, { name: e.currentTarget.value })} />
            <Field label={t("type")}>
              <SelectBox label={t("layer {n} type", { n: i + 1 })} value={l.type} options={LAYER_OPTIONS} onChange={(e) => layer(i, { type: e.currentTarget.value as LayerType })} /></Field>
            <button type="button" class="icon-btn" title={t("remove layer")} aria-label={t("remove layer {n}", { n: i + 1 })}
              onClick={() => setDraft({ ...draft, layers: draft.layers.filter((_, at) => at !== i) })}><IconTrash size="md" /></button>
          </div>
        ))}
        <button type="button" class="btn text small" onClick={() => setDraft({ ...draft, layers: [...draft.layers, { name: "", type: "parallax" }] })}><IconPlus size="sm" /> {t("layer")}</button>
      </div>
      <FormActions canSave={!!draft.name.trim()} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what={t("this preset")} kind={t("preset")} onConfirm={remove} />}
      </FormActions>
    </div>
  );
}

function Presets({ data, act }: Lists): JSX.Element {
  return (
    <EditableList title={t("layer presets")} hint={t("applied to an area, they make one background to draw per layer")} add={t("preset")} none={t("no presets yet")}
      items={data.layer_presets} Form={PresetForm} formProps={{ act }}
      line={(preset) => <><b>{preset.name}</b> <span class="hint">{preset.layers.map((l) => l.name).join(", ") || t("no layers")}</span></>} />
  );
}

// ---- backup -----------------------------------------------------------------------------

type Dump = BodyOf<"restoreCatalog">;

function Backup({ data, act }: Lists): JSX.Element {
  const [pending, setPending] = useState<Dump | null>(null);
  const hasAny = data.summary.characters + data.summary.areas + data.summary.assets > 0;
  const download = () =>
    act(api.catalog.dump().then((doc) => saveBlob(new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" }), "catalog-backup.json")), undefined);
  const restore = ([picked]: File[]) => {
    picked.text().then((raw) => {
      let doc: Dump;
      try { doc = JSON.parse(raw); } catch (_error) { act(Promise.reject(new Error(t("that file is not JSON")))); return; }
      if (hasAny) setPending(doc);
      else act(api.catalog.restore(doc), t("restored the catalog"));
    });
  };
  const backup = useFileInput(restore, { accept: "application/json,.json", label: t("backup file") });
  return (
    <Section title={t("backup")} hint={t("the catalog is the game's own file; a dump is the same data as readable JSON")}>
      <div class="cat-row">
        <button type="button" class="btn tonal" onClick={download}>{t("download a backup")}</button>
        <button type="button" class="btn tonal" onClick={backup.choose}>{t("restore from a backup…")}</button>
        {backup.input}
      </div>
      {pending && (
        <div class="cat-confirm" role="alert">
          <span>{t("Replace everything in this catalog with the backup? What is here now is lost.")}</span>
          <button type="button" class="btn filled danger" onClick={() => act(api.catalog.restore(pending, true), t("restored the catalog")).then(() => setPending(null))}>{t("replace it")}</button>
          <button type="button" class="btn text" onClick={() => setPending(null)}>{t("keep what is here")}</button>
        </div>
      )}
    </Section>
  );
}

type SetupList = { id: string; name: string; count: (data: CatalogData) => number | null; View: (props: Lists) => JSX.Element };

// Setup's lists, each a row of the frame's list (ok-k6); the chosen one fills the detail.
const SETUP_LISTS: SetupList[] = [
  { id: "types", name: w("animation types"), count: (data) => data.anim_types.length, View: AnimTypes },
  { id: "templates", name: w("requirement templates"), count: (data) => data.templates.length, View: Templates },
  { id: "presets", name: w("layer presets"), count: (data) => data.layer_presets.length, View: Presets },
  { id: "slots", name: w("item slots"), count: (data) => data.item_slots.length, View: ItemSlots },
  { id: "rules", name: w("auto-tag rules"), count: (data) => (data.tag_rules || []).length, View: TagRules },
  { id: "backup", name: w("backup"), count: () => null, View: Backup },
];

export function SetupTab({ data, act }: Lists): JSX.Element {
  const [chosen, setChosen] = useState(SETUP_LISTS[0].id);
  const list = SETUP_LISTS.find((one) => one.id === chosen) ?? SETUP_LISTS[0];
  return (
    <CatFrame tools={<span class="hint">{t("the lists every character, area and asset draws from")}</span>}><div class="cat-split">
      <div class="panel" role="group" aria-label={t("setup")}>
        {SETUP_LISTS.map((one) => (
          <button type="button" key={one.id} class={"cat-item small" + (one.id === list.id ? " on" : "")} aria-pressed={one.id === list.id} onClick={() => setChosen(one.id)}>
            <span class="grow"><b>{tw(one.name)}</b></span>{one.count(data) !== null && <span class="hint mono">{one.count(data)}</span>}</button>))}
      </div>
      <div class="cat-detail cat-stack"><list.View data={data} act={act} /></div>
    </div></CatFrame>
  );
}
