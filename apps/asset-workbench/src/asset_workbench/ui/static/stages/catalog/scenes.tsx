// A character's scenes: several sprites animated together, with sound cues along the way (a sword
// swing with its swoosh). A scene is a row of the catalog like a slot, with a status of its own;
// its layers are the slots it is made of, its cues the sounds and when they start. The composed
// file is the truth: compose writes the cues, and the drawer shows them. The file plays on the card
// while it is pointed at, and at the top of the drawer (scene_player.tsx).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { IconAudio, IconPlus, IconTrash } from "../../ui/icons.js";
import { IconButton } from "../../ui/icon_button.js";
import { EmptyState } from "../../ui/empty.js";
import { useAction } from "../../ui/action.js";
import { Drawer, useWasOpen } from "../../ui/drawer.js";
import { AnimPlayer } from "../../shared/anim_player.js";
import { Avatar, StatusTag, directionText, statusMeta } from "../../shared/catalog_status.js";
import { LinkField } from "./link_field.js";
import type { FieldLink } from "./link_field.js";
import { useLibrary } from "./portrait.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import { CueRuler, ScenePicture, ScenePlayer, sceneFileOf, sceneWayOf } from "./scene_player.js";
import { joined, msText } from "../../lib/format.js";
import * as api from "../../lib/api.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { ConfirmButton, Field, NotesField, PriorityField, StatusField, Unsaved } from "./fields.js";
import type { Act, CatalogData, Character, OpenSet } from "./state.js";
import { t, tn } from "../../lib/i18n.js";

type Scene = Schema<"Scene">;
type SceneCue = Schema<"SceneCue">;
type SceneLayer = { animation_id: string | null; label: string };
type SceneForm = { name: string; status: string; priority: string; source: FieldLink | null; notes: string; layers: SceneLayer[] };

// What was typed into a scene's drawer and not saved, by scene.
const sceneDrafts = createDrafts<SceneForm>();
// A character removed takes its scenes with it, and what was typed into them.
export const forgetScenes = (data: CatalogData, characterId: string): void =>
  data.scenes.filter((scene) => scene.character_id === characterId).forEach((scene) => sceneDrafts.forget(scene.id));

const gain = (db: number): string => (db ? `${db > 0 ? "+" : "−"}${Math.abs(db)} dB` : "0 dB");

// Every slot of the catalog as a layer could name it: "Fox Girl · attack · right".
function slotOptions(data: CatalogData): Array<{ value: string; label: string }> {
  const types = new Map(data.anim_types.map((a) => [a.id, a.name]));
  const owners = new Map([...data.characters, ...data.assets].map((owner) => [owner.id, owner.name]));
  return data.animations.map((a) => ({
    value: a.id,
    label: joined(owners.get(a.character_id || a.asset_id || ""), types.get(a.anim_type_id), directionText(a.direction)),
  }));
}

type SceneDrawerProps = {
  data: CatalogData; scene: Scene; character: Character; act: Act; still: boolean; viewing: boolean;
  onView: (file: LibraryEntry) => void; onOpenSet?: OpenSet; onClose: () => void;
};

type SceneTopProps = { data: CatalogData; scene: Scene; onView: (file: LibraryEntry) => void; onOpenSet?: OpenSet };

// The composed file playing at the drawer's top, with the full player and the scene step a click away.
function SceneTop({ data, scene, onView, onOpenSet }: SceneTopProps): JSX.Element | null {
  const { byId } = useLibrary();
  const file = sceneFileOf(scene, byId);
  if (!file) return null;
  const way = sceneWayOf(scene, data, byId);
  const openScene = () => {
    if (!way.lineage || !onOpenSet) return;
    onOpenSet(way.lineage, "compose");
  };
  return <ScenePlayer scene={scene} file={file} way={way} onView={() => onView(file)} onOpenScene={onOpenSet ? openScene : null} />;
}

function SceneDrawer({ data, scene, character, act, still, viewing, onView, onOpenSet, onClose }: SceneDrawerProps): JSX.Element {
  const { draft, set, isUnsaved, forget } = useDraft<SceneForm>(sceneDrafts, scene.id, {
    name: scene.name, status: scene.status, priority: scene.priority, source: scene.source,
    notes: scene.notes, layers: scene.layers.map(({ animation_id, label }) => ({ animation_id, label })),
  });
  // A slot added as a layer and reset to missing before the save is no layer any more.
  const form = { ...draft, layers: draft.layers.filter((layer) => !layer.animation_id || data.animations.some((slot) => slot.id === layer.animation_id)) };
  const done = () => { forget(); onClose(); };
  const saving = useAction();
  const save = () => saving.run(() => act(api.catalog.scenes.save({
    id: scene.id, name: form.name, status: form.status as Scene["status"], priority: form.priority as Scene["priority"], // the form's choices are the schema's
    source: form.source || null, notes: form.notes, layers: form.layers,
  }), t("saved {name}", { name: scene.name })).then((saved) => saved && done()));
  const remove = () => act(api.catalog.scenes.remove(scene.id), t("removed {name}", { name: scene.name })).then((removed) => removed && done());
  const facts = joined(scene.length_ms && msText(scene.length_ms), tn(scene.layers.length, "{n} layer", "{n} layers"),
    tn(scene.cues.length, "{n} sound", "{n} sounds"));
  return (
    <Drawer still={still} escape={!viewing} label={`${character.name} ${scene.name}`} title={`${character.name} · ${scene.name}`} hint={`${t("scene")} · ${facts}`}
      lead={<Avatar name={character.name} />} actions={isUnsaved && <Unsaved onRevert={forget} />} onClose={onClose}
      foot={<><ConfirmButton what={t("this scene")} kind={t("scene")} onConfirm={remove}
          used={scene.layers.length + scene.cues.length > 0 ? t("it holds {what}", { what: facts }) : ""} />
        <button type="button" class="btn filled" disabled={!form.name.trim() || saving.busy} aria-busy={saving.busy} onClick={save}>{t("save")}</button></>}>
      <SceneTop data={data} scene={scene} onView={onView} onOpenSet={onOpenSet} />
      <TextField label={t("name")} value={form.name} onInput={(e) => set({ name: e.currentTarget.value })} />
      <div class="cat-grid2">
        <StatusField value={form.status} onChange={(status) => set({ status })} />
        <PriorityField wide value={form.priority} onChange={(priority) => set({ priority })} />
      </div>
      <LinkField label={t("composed file")} kinds={["animation"]} title={t("choose the composed file")} value={form.source}
        onChange={(source) => set({ source })} />
      <LayersField data={data} layers={form.layers} onChange={(layers) => set({ layers })} />
      <Field label={t("sound cues")} hint={t("written by compose's save; the file is the truth")}>
        {scene.cues.length === 0
          ? <EmptyState inline icon={IconAudio} title={t("no sounds yet")}>{t("Add them on compose's sound row and save it into this scene.")}</EmptyState>
          : <CueTable cues={scene.cues} />}
      </Field>
      <NotesField rows={2} value={form.notes} onChange={(notes) => set({ notes })} />
    </Drawer>
  );
}

type LayersFieldProps = { data: CatalogData; layers: SceneLayer[]; onChange: (layers: SceneLayer[]) => void };

// The scene's layers, bottom to top: a slot each, or only a name; removed or added until save.
function LayersField({ data, layers, onChange }: LayersFieldProps): JSX.Element {
  const [label, setLabel] = useState("");
  const options = slotOptions(data);
  const named = new Map(options.map((option) => [option.value, option.label]));
  return (
    <Field label={t("layers")} hint={t("bottom to top")}>
      <div class="cat-scene-list stack gap-6">
        {layers.map((layer, i) => (
          <div key={i} class="cat-scene-layer">
            <span class="grow">{layer.animation_id ? named.get(layer.animation_id) || t("a slot") : layer.label}</span>
            {!layer.animation_id && <span class="badge">{t("no slot")}</span>}
            <IconButton icon={IconTrash} size="sm" label={t("remove this layer")} hint={t("remove this layer (kept until save)")}
              onClick={() => onChange(layers.filter((_, j) => j !== i))} />
          </div>
        ))}
        <div class="cat-row">
          <SelectBox label={t("add a slot as a layer")} placeholder={t("add a slot…")} value="" searchable={options.length > 8} options={options}
            onChange={(e) => onChange([...layers, { animation_id: e.currentTarget.value, label: "" }])} />
          <TextField ariaLabel={t("a layer's name")} placeholder={t("or a name, for a sprite with no slot")} value={label} onInput={(e) => setLabel(e.currentTarget.value)} />
          <button type="button" class="btn tonal small" disabled={!label.trim()}
            onClick={() => { onChange([...layers, { animation_id: null, label: label.trim() }]); setLabel(""); }}>{t("add")}</button>
        </div>
      </div>
    </Field>
  );
}

type CueTableProps = { cues: SceneCue[] };

function CueTable({ cues }: CueTableProps): JSX.Element {
  return (
    <div class="cat-cues" role="table" aria-label={t("sound cues")}>
      <div class="cat-cue head" role="row"><span role="columnheader">{t("at")}</span><span role="columnheader">{t("frame")}</span>
        <span role="columnheader">{t("track")}</span><span role="columnheader">{t("gain")}</span></div>
      {cues.map((cue) => (
        <div key={cue.id} class="cat-cue" role="row">
          <span role="cell" class="mono">{msText(cue.at_ms)}</span><span role="cell" class="mono">{cue.frame == null ? "" : "#" + cue.frame}</span>
          <span role="cell">♪ {cue.label || cue.track_ref}</span><span role="cell" class="mono">{gain(cue.gain_db)}</span></div>
      ))}
    </div>
  );
}

type SceneCardProps = { scene: Scene; byId: LibraryById; onOpen: () => void };

// A scene's card: its file (playing while pointed at or focused), layers, sounds and cues.
function SceneCard({ scene, byId, onOpen }: SceneCardProps): JSX.Element {
  const meta = statusMeta(scene.status);
  const [isLive, setLive] = useState(false);
  const length = scene.length_ms;
  return (
    <button type="button" class={"cat-scene-card " + meta.cls} onClick={onOpen}
      onPointerEnter={() => setLive(true)} onPointerLeave={() => setLive(false)} onFocus={() => setLive(true)} onBlur={() => setLive(false)}>
      <ScenePicture scene={scene} file={sceneFileOf(scene, byId)} live={isLive} />
      <span class="grow cat-scene-facts">
        <span class="cat-row"><b class="grow">{scene.name}</b><StatusTag status={scene.status} /></span>
        <span class="cat-chips row gap-8">{scene.layers.map((layer, i) => <span key={i} class="badge">{layer.label || t("slot")}</span>)}
          {scene.cues.map((cue) => <span key={cue.id} class="badge info">♪ {cue.label || cue.track_ref}</span>)}</span>
        {length && <CueRuler cues={scene.cues} length={length} />}
      </span>
    </button>
  );
}

type ScenesViewProps = { data: CatalogData; character: Character; act: Act; onOpenSet?: OpenSet };

export function ScenesView({ data, character, act, onOpenSet }: ScenesViewProps): JSX.Element {
  const { byId } = useLibrary();
  const scenes = data.scenes.filter((s) => s.character_id === character.id);
  const [open, setOpen] = useState<string | null>(null); // a scene's id
  const [viewed, setViewed] = useState<LibraryEntry | null>(null); // the file the full player shows
  const [name, setName] = useState("");
  const adding = useAction();
  const add = () => adding.run(() => act(api.catalog.scenes.save({ character_id: character.id, name: name.trim() }), t("added {name}", { name: name.trim() }))
    .then((made) => { if (made) { setName(""); setOpen(made.id); } }));
  const shown = scenes.find((s) => s.id === open);
  // Saved, a scene's drawer is drawn afresh (its key), in place.
  const still = useWasOpen(!!shown);
  return (
    <div class="cat-section cat-scenes">
      <p class="hint">{t("Several sprites animated together, with sounds along the way. A scene counts on its own, beside the slots.")}</p>
      {scenes.map((scene) => <SceneCard key={scene.id} scene={scene} byId={byId} onOpen={() => setOpen(scene.id)} />)}
      <div class="cat-row cat-scene-add">
        <TextField ariaLabel={t("a new scene's name")} placeholder={t("a new scene's name, like sword swing")} value={name} onInput={(e) => setName(e.currentTarget.value)} />
        <button type="button" class="btn tonal" disabled={!name.trim() || adding.busy} aria-busy={adding.busy} onClick={add}><IconPlus size="md" /> {t("scene")}</button>
        <span class="hint">{t("then choose its file: an animation from assets")}</span>
      </div>
      {shown && <SceneDrawer key={shown.id + shown.updated} data={data} scene={shown} character={character} act={act} still={still}
        viewing={!!viewed} onView={setViewed} onOpenSet={onOpenSet} onClose={() => setOpen(null)} />}
      {shown && viewed && <AnimPlayer url={api.library.imageUrl(viewed.id)} title={`${character.name} · ${shown.name}`}
        status={<StatusTag status={shown.status} />} onClose={() => setViewed(null)} />}
    </div>
  );
}
