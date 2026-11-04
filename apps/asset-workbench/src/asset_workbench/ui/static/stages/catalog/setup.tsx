// The lists the rest of the catalog is built from: the animation types every character may need,
// the templates that require sets of them, the layer presets applied to areas, and a backup of the
// whole catalog. Each list is a row you open to edit; nothing is written until its save.

import type { ComponentChildren, JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { IconArrowUp, IconPlus, IconTrash } from "../../ui/icons.js";
import { saveBlob } from "../../lib/download.js";
import { TagRules } from "./tag_rules.js";
import * as api from "../../lib/api.js";
import { Chip } from "../../ui/chip.js";
import { plural } from "../../lib/format.js";
import { ConfirmButton, EditableList, Field, FormActions, usedBy } from "./fields.js";
import type { ListFormProps } from "./fields.js";
import { LAYER_TYPES } from "../../shared/catalog_status.js";
import { text, wholeField } from "./state.js";
import type { Act, AnimType, CatalogData } from "./state.js";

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
      frames: wholeField(draft.frames), fps: wholeField(draft.fps) }), `saved ${draft.name}`).then((saved) => saved && onDone());
  const remove = () =>
    act(api.catalog.animTypes.remove(item.id as string), `removed ${item.name}; it is gone from every template and character`).then((removed) => removed && onDone()); // only a saved type offers remove
  return (
    <div class="cat-inline">
      <TextField label="name" value={draft.name} onInput={(e) => set({ name: e.currentTarget.value })} />
      <Field label="category">
        <SelectBox label="category" value={draft.category} options={CATEGORIES} onChange={(e) => set({ category: e.currentTarget.value as AnimType["category"] })} /></Field>
      <Switch label="loops" checked={draft.loops} onChange={() => set({ loops: !draft.loops })} />
      <NumberField label="frames" value={draft.frames} min={1} onInput={(e) => set({ frames: e.currentTarget.value })} />
      <NumberField label="fps" value={draft.fps} min={1} onInput={(e) => set({ fps: e.currentTarget.value })} />
      <FormActions canSave={!!draft.name.trim()} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what="this animation type" onConfirm={remove} used={usedBy([
          [data.animations.filter((a) => a.anim_type_id === item.id).length, "animation"],
          [data.templates.filter((template) => template.anim_type_ids.includes(item.id as string)).length, "template"],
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
    <EditableList title="animation types" hint="the master list every character draws from" add="animation type"
      items={data.anim_types} Form={AnimTypeForm} formProps={{ data, act }}
      line={(a) => <><b>{a.name}</b> <span class="hint">{a.category} · {a.loops ? "loops" : "plays once"}{a.frames ? ` · ${a.frames} frames` : ""}{a.fps ? ` at ${a.fps} fps` : ""}</span></>}
      tools={(a, i) => <button type="button" class="icon-btn" title="move up" aria-label={`move ${a.name} up`} disabled={i === 0} onClick={() => move(i, -1)}><IconArrowUp size="md" /></button>} />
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
      users ? `saved ${draft.name}; ${plural(users, "character")} now require${users === 1 ? "s" : ""} the new set` : `saved ${draft.name}`).then((saved) => saved && onDone());
  const remove = () => act(api.catalog.templates.remove(item.id as string), `removed ${item.name}; its characters keep their work`).then((removed) => removed && onDone()); // only a saved template offers remove
  return (
    <div class="cat-inline">
      <TextField label="name" value={draft.name} placeholder="Basic Enemy" onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
      <Field label="requires">
        <div class="cat-chips">{data.anim_types.map((a) => <Chip key={a.id} on={draft.anim_type_ids.includes(a.id)}
          onClick={() => toggle(a.id)}>{a.name}</Chip>)}</div></Field>
      <FormActions canSave={!!draft.name.trim()} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what="this template" onConfirm={remove} used={usedBy([[users, "character"]])} />}
      </FormActions>
    </div>
  );
}

function Templates({ data, act }: Lists): JSX.Element {
  const names = new Map(data.anim_types.map((a) => [a.id, a.name]));
  return (
    <EditableList title="requirement templates" hint="a named set of animations, applied to a character, then adjusted" add="template"
      items={data.templates} Form={TemplateForm} formProps={{ data, act }}
      empty={'"Basic Enemy = idle, walk, attack, hurt, death" saves choosing them for every enemy.'}
      line={(template) => <><b>{template.name}</b> <span class="hint">{template.anim_type_ids.map((id) => names.get(id)).filter(Boolean).join(", ") || "nothing yet"}</span></>} />
  );
}

// ---- layer presets ----------------------------------------------------------------------

function PresetForm({ item, act, onDone }: ListFormProps<LayerPreset, { act: Act }>): JSX.Element {
  const [draft, setDraft] = useState<{ name: string; layers: PresetLayer[] }>({ name: item.name || "", layers: (item.layers || []).map((l) => ({ name: l.name, type: l.type })) });
  const layer = (i: number, change: Partial<PresetLayer>) => setDraft((now) => ({ ...now, layers: now.layers.map((l, at) => (at === i ? { ...l, ...change } : l)) }));
  const save = () =>
    act(api.catalog.layerPresets.save({ ...(item.id ? { id: item.id } : {}), name: draft.name, layers: draft.layers.filter((l) => l.name.trim()) }),
      `saved ${draft.name}`).then((saved) => saved && onDone());
  const remove = () => act(api.catalog.layerPresets.remove(item.id as string), `removed ${item.name}; areas keep the layers already made`).then((removed) => removed && onDone()); // only a saved preset offers remove
  return (
    <div class="cat-inline">
      <TextField label="name" value={draft.name} placeholder="Parallax forest" onInput={(e) => setDraft({ ...draft, name: e.currentTarget.value })} />
      <div class="cat-layers">
        {draft.layers.map((l, i) => (
          <div class="cat-row" key={i}>
            <TextField label={`layer ${i + 1}`} value={l.name} onInput={(e) => layer(i, { name: e.currentTarget.value })} />
            <Field label="type">
              <SelectBox label={`layer ${i + 1} type`} value={l.type} options={LAYER_TYPES} onChange={(e) => layer(i, { type: e.currentTarget.value as LayerType })} /></Field>
            <button type="button" class="icon-btn" title="remove layer" aria-label={`remove layer ${i + 1}`}
              onClick={() => setDraft({ ...draft, layers: draft.layers.filter((_, at) => at !== i) })}><IconTrash size="md" /></button>
          </div>
        ))}
        <button type="button" class="btn text small" onClick={() => setDraft({ ...draft, layers: [...draft.layers, { name: "", type: "parallax" }] })}><IconPlus size="sm" /> layer</button>
      </div>
      <FormActions canSave={!!draft.name.trim()} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what="this preset" onConfirm={remove} />}
      </FormActions>
    </div>
  );
}

function Presets({ data, act }: Lists): JSX.Element {
  return (
    <EditableList title="layer presets" hint="applied to an area, they make one background to draw per layer" add="preset"
      items={data.layer_presets} Form={PresetForm} formProps={{ act }}
      line={(preset) => <><b>{preset.name}</b> <span class="hint">{preset.layers.map((l) => l.name).join(", ") || "no layers"}</span></>} />
  );
}

// ---- backup -----------------------------------------------------------------------------

type Dump = BodyOf<"restoreCatalog">;

function Backup({ data, act }: Lists): JSX.Element {
  const file = useRef<HTMLInputElement | null>(null);
  const [pending, setPending] = useState<Dump | null>(null);
  const hasAny = data.summary.characters + data.summary.areas + data.summary.assets > 0;
  const download = () =>
    act(api.catalog.dump().then((doc) => saveBlob(new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" }), "catalog-backup.json")), undefined);
  const choose = (event: JSX.TargetedEvent<HTMLInputElement>) => {
    const picked = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!picked) return;
    picked.text().then((raw) => {
      let doc: Dump;
      try { doc = JSON.parse(raw); } catch (_error) { act(Promise.reject(new Error("that file is not JSON"))); return; }
      if (hasAny) setPending(doc);
      else act(api.catalog.restore(doc), "restored the catalog");
    });
  };
  return (
    <Section title="backup" hint="the catalog is the game's own file; a dump is the same data as readable JSON">
      <div class="cat-row">
        <button type="button" class="btn tonal" onClick={download}>download a backup</button>
        <button type="button" class="btn tonal" onClick={() => file.current && file.current.click()}>restore from a backup…</button>
        <input ref={file} type="file" accept="application/json,.json" hidden aria-label="backup file" onChange={choose} />
      </div>
      {pending && (
        <div class="cat-confirm" role="alert">
          <span>Replace everything in this catalog with the backup? What is here now is lost.</span>
          <button type="button" class="btn filled danger" onClick={() => act(api.catalog.restore(pending, true), "restored the catalog").then(() => setPending(null))}>replace it</button>
          <button type="button" class="btn text" onClick={() => setPending(null)}>keep what is here</button>
        </div>
      )}
    </Section>
  );
}

export function SetupTab({ data, act }: Lists): JSX.Element {
  return (
    <div class="cat-page cat-stack">
      <AnimTypes data={data} act={act} /><Templates data={data} act={act} /><Presets data={data} act={act} /><TagRules data={data} act={act} /><Backup data={data} act={act} />
    </div>
  );
}
