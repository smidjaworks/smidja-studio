// The lists the rest of the catalog is built from: the animation types every character may need,
// the templates that require sets of them, the layer presets applied to areas, the slots a look's
// items go in (setup_slots.tsx), and a backup of the
// whole catalog. Each list is the one table (setup_table.tsx): a row opens in place to edit, and
// nothing is written until its save.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { CatFrame } from "./frame.js";
import { useFileInput } from "../../ui/file_input.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import type { Column } from "../../ui/data_table.js";
import { IconPlus, IconTrash } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { saveBlob } from "../../lib/download.js";
import { TagRules } from "./tag_rules.js";
import { forgetCells } from "./cell_drawer.js";
import { ItemSlots } from "./setup_slots.js";
import { moved } from "../../lib/collections.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { Field, counted, usedBy } from "./fields.js";
import { EditFoot, EditRow, SetupTable } from "./setup_table.js";
import type { RowFormProps, SetupRemoval } from "./setup_table.js";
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

const CATEGORIES = [w("movement"), w("combat"), w("reaction"), w("interaction"), w("emote")];

type SectionProps = { title: ComponentChildren; hint: ComponentChildren; children?: ComponentChildren };

// A list that is not a table (the backup): the same head as the tables', then what it holds.
function Section({ title, hint, children }: SectionProps): JSX.Element {
  return (
    <>
      <div class="cat-row head setup-head"><div class="grow"><h2>{title}</h2><div class="hint">{hint}</div></div></div>
      {children}
    </>
  );
}

// ---- animation types ------------------------------------------------------------------

type AnimTypeCells = { draft: AnimTypeDraft; set: (change: Partial<AnimTypeDraft>) => void };

// An animation type edited in its own row (ok-a2): each column's value as a control in its cell.
function AnimTypeForm({ item, span, act, onDone }: RowFormProps<AnimType, Lists>): JSX.Element {
  const [draft, setDraft] = useState<AnimTypeDraft>({ name: item.name || "", category: item.category || "movement", loops: item.loops ?? true,
    frames: text(item.frames), fps: text(item.fps) });
  const set = (change: Partial<AnimTypeDraft>) => setDraft((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.animTypes.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, category: draft.category, loops: draft.loops,
      frames: wholeField(draft.frames), fps: wholeField(draft.fps) }), t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  return (
    <>
      <AnimTypeRow draft={draft} set={set} />
      <EditFoot span={span} isNew={!item.id} canSave={!!draft.name.trim()} onSave={save} onCancel={onDone} />
    </>
  );
}

function AnimTypeRow({ draft, set }: AnimTypeCells): JSX.Element {
  return (
    <tr class="dt-row editing">
      <td><TextField bare label={t("name")} value={draft.name} onInput={(e) => set({ name: e.currentTarget.value })} /></td>
      <td><SelectBox label={t("group")} value={draft.category} options={CATEGORIES.map((id) => [id, tw(id)])} onChange={(e) => set({ category: e.currentTarget.value as AnimType["category"] })} /></td>
      <td><SelectBox label={t("plays")} value={draft.loops ? "loops" : "once"} options={[["loops", t("loops")], ["once", t("plays once")]]}
        onChange={(e) => set({ loops: e.currentTarget.value === "loops" })} /></td>
      <td class="dt-num"><TextField bare className="select text mono" label={t("frames")} value={draft.frames} onInput={(e) => set({ frames: e.currentTarget.value })} /></td>
      <td class="dt-num"><TextField bare className="select text mono" label={t("fps")} value={draft.fps} onInput={(e) => set({ fps: e.currentTarget.value })} /></td>
      <td class="dt-acts"></td>
    </tr>
  );
}

const ANIM_TYPE_COLUMNS: Column<AnimType>[] = [
  { id: "name", label: t("name"), cell: (a) => <b>{a.name}</b> },
  { id: "group", label: t("group"), width: "170px", cell: (a) => <span class="hint">{tw(a.category)}</span> },
  { id: "plays", label: t("plays"), width: "170px", cell: (a) => <span class="hint">{a.loops ? t("loops") : t("plays once")}</span> },
  { id: "frames", label: t("frames"), width: "90px", className: "dt-num", cell: (a) => <span class="mono">{a.frames ?? "–"}</span> },
  { id: "fps", label: t("fps"), width: "90px", className: "dt-num", cell: (a) => <span class="mono">{a.fps ?? "–"}</span> },
];

function AnimTypes({ data, act }: Lists): JSX.Element {
  const move = (index: number, by: number) => {
    act(api.catalog.animTypes.reorder(moved(data.anim_types.map((a) => a.id), index, index + by)));
  };
  const removal = (a: AnimType): SetupRemoval => ({ what: t("this animation type"), kind: t("animation type"),
    used: usedBy([
      counted(data.animations.filter((one) => one.anim_type_id === a.id).length, (n) => tn(n, "{n} animation", "{n} animations")),
      counted(data.templates.filter((template) => template.anim_type_ids.includes(a.id)).length, (n) => tn(n, "{n} template", "{n} templates")),
    ]),
    onConfirm: () => act(api.catalog.animTypes.remove(a.id), t("removed {name}; it is gone from every template and character", { name: a.name }))
      .then((removed) => { if (removed) forgetCells({ typeId: a.id }); return removed; }) });
  return (
    <SetupTable title={t("animation types")} hint={t("the master list every character draws from")} add={t("animation type")} none={t("no animation types yet")}
      items={data.anim_types} columns={ANIM_TYPE_COLUMNS} Form={AnimTypeForm} formProps={{ data, act }} onMove={move} removal={removal} />
  );
}

// ---- templates ------------------------------------------------------------------------

function TemplateForm({ data, item, span, act, onDone }: RowFormProps<Template, Lists>): JSX.Element {
  const [draft, setDraft] = useState({ name: item.name || "", notes: item.notes || "", anim_type_ids: item.anim_type_ids || [] });
  const toggle = (id: string) => setDraft((now) => ({ ...now,
    anim_type_ids: now.anim_type_ids.includes(id) ? now.anim_type_ids.filter((other) => other !== id) : [...now.anim_type_ids, id] }));
  const users = item.id ? data.characters.filter((c) => c.template_id === item.id).length : 0;
  const save = () =>
    act(api.catalog.templates.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, notes: draft.notes, anim_type_ids: draft.anim_type_ids }),
      users ? tn(users, "saved {name}; {n} character now requires the new set", "saved {name}; {n} characters now require the new set", { name: draft.name }) : t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  return (
    <>
      <EditRow span={span}>
        <TextField label={t("name")} value={draft.name} placeholder={t("Basic Enemy")} onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
        <Field label={t("requires")}>
          <div class="cat-chips row gap-8">{data.anim_types.map((a) => <Chip key={a.id} on={draft.anim_type_ids.includes(a.id)}
            onClick={() => toggle(a.id)}>{a.name}</Chip>)}</div></Field>
      </EditRow>
      <EditFoot span={span} isNew={!item.id} canSave={!!draft.name.trim()} onSave={save} onCancel={onDone} />
    </>
  );
}

function Templates({ data, act }: Lists): JSX.Element {
  const names = new Map(data.anim_types.map((a) => [a.id, a.name]));
  const columns: Column<Template>[] = [
    { id: "name", label: t("name"), width: "220px", cell: (template) => <b>{template.name}</b> },
    { id: "requires", label: t("requires"), cell: (template) => <span class="hint dt-text">{template.anim_type_ids.map((id) => names.get(id)).filter(Boolean).join(", ") || t("nothing yet")}</span> },
  ];
  const removal = (template: Template): SetupRemoval => ({ what: t("this template"), kind: t("template"),
    used: usedBy([counted(data.characters.filter((c) => c.template_id === template.id).length, (n) => tn(n, "{n} character", "{n} characters"))]),
    onConfirm: () => act(api.catalog.templates.remove(template.id), t("removed {name}; its characters keep their work", { name: template.name })) });
  return (
    <SetupTable title={t("requirement templates")} hint={t("a named set of animations, applied to a character, then adjusted")} add={t("template")} none={t("no templates yet")}
      items={data.templates} columns={columns} Form={TemplateForm} formProps={{ data, act }} removal={removal}
      empty={t("\"Basic Enemy = idle, walk, attack, hurt, death\" saves choosing them for every enemy.")} />
  );
}

// ---- layer presets ----------------------------------------------------------------------

function PresetForm({ item, span, act, onDone }: RowFormProps<LayerPreset, { act: Act }>): JSX.Element {
  const [draft, setDraft] = useState<{ name: string; layers: PresetLayer[] }>({ name: item.name || "", layers: (item.layers || []).map((l) => ({ name: l.name, type: l.type })) });
  const save = () =>
    act(api.catalog.layerPresets.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, layers: draft.layers.filter((l) => l.name.trim()) }),
      t("saved {name}", { name: draft.name })).then((saved) => saved && onDone());
  return (
    <>
      <EditRow span={span}>
        <TextField label={t("name")} value={draft.name} placeholder={t("Parallax forest")} onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
        <PresetLayers layers={draft.layers} onChange={(layers) => setDraft({ ...draft, layers })} />
      </EditRow>
      <EditFoot span={span} isNew={!item.id} canSave={!!draft.name.trim()} onSave={save} onCancel={onDone} />
    </>
  );
}

// A preset's layers, each a name and a type, one removed by its bin.
function PresetLayers({ layers, onChange }: { layers: PresetLayer[]; onChange: (layers: PresetLayer[]) => void }): JSX.Element {
  const layer = (i: number, change: Partial<PresetLayer>) => onChange(layers.map((l, at) => (at === i ? { ...l, ...change } : l)));
  return (
    <div class="cat-layers">
      {layers.map((l, i) => (
        <div class="cat-row" key={i}>
          <TextField label={t("layer {n}", { n: i + 1 })} value={l.name} onInput={(e) => layer(i, { name: e.currentTarget.value })} />
          <Field label={t("type")}>
            <SelectBox label={t("layer {n} type", { n: i + 1 })} value={l.type} options={LAYER_OPTIONS} onChange={(e) => layer(i, { type: e.currentTarget.value as LayerType })} /></Field>
          <IconButton icon={IconTrash} label={t("remove layer {n}", { n: i + 1 })} hint={t("remove layer")}
            onClick={() => onChange(layers.filter((_, at) => at !== i))} />
        </div>
      ))}
      <button type="button" class="btn text small" onClick={() => onChange([...layers, { name: "", type: "parallax" }])}><IconPlus size="sm" /> {t("layer")}</button>
    </div>
  );
}

const PRESET_COLUMNS: Column<LayerPreset>[] = [
  { id: "name", label: t("name"), width: "220px", cell: (preset) => <b>{preset.name}</b> },
  { id: "layers", label: t("layers"), cell: (preset) => <span class="hint dt-text">{preset.layers.map((l) => l.name).join(", ") || t("no layers")}</span> },
];

function Presets({ data, act }: Lists): JSX.Element {
  const removal = (preset: LayerPreset): SetupRemoval => ({ what: t("this preset"), kind: t("preset"),
    onConfirm: () => act(api.catalog.layerPresets.remove(preset.id), t("removed {name}; areas keep the layers already made", { name: preset.name })) });
  return (
    <SetupTable title={t("layer presets")} hint={t("applied to an area, they make one background to draw per layer")} add={t("preset")} none={t("no presets yet")}
      items={data.layer_presets} columns={PRESET_COLUMNS} Form={PresetForm} formProps={{ act }} removal={removal} />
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
