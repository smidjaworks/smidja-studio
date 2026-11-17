// "Add to catalog as a scene" (catalog canvas C1): compose's save keeps the composed animation in
// the library, and the toast that says so offers it to the catalog. The dialog makes it a new
// scene of a character or an asset, or the composed file of one it already has: the scene the
// scene step was opened from (its drawer's "open in scene →"), else one already pointing at this
// file, is chosen first. Nothing in the catalog changes until the dialog's button is pressed.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { Select } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { ownerOf } from "../../shared/assign_model.js";
import { sceneOriginIn } from "../../shared/scene_origin.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { t } from "../../lib/i18n.js";
import { isPlace } from "../../lib/route.js";

type Saved = Answer<"saveCompose">;
type CatalogAnswer = Answer<"getCatalog">;
type Scene = CatalogAnswer["scenes"][number];
// A save that is in the library, and the name a new scene would have.
type Offer = { saved: Saved; id: string; name: string };

const NEW = "";

// The toast after a save, offering the file to the catalog; `dialog` is what to draw.
export function useSceneOffer() {
  const showBanner = useBanner();
  const [offer, setOffer] = useState<Offer | null>(null);
  const tell = (saved: Saved, name: string, said: string) => {
    const text = said + (saved.note ? ` (${saved.note})` : "");
    const id = saved.library_id;
    // The offer leads into the catalog: with that place off (settings › features) the save is only said.
    if (!id || !isPlace("catalog")) { showBanner.done(text); return; }
    const from = sceneOriginIn(saved.set);
    const label = from ? t("update the scene {name}…", { name: from.name }) : t("add to catalog as a scene…");
    showBanner.done(text, { action: { label, onClick: () => setOffer({ saved, id, name }) }, ms: 15000 });
  };
  const dialog = offer && <SceneOfferDialog offer={offer} onClose={() => setOffer(null)} />;
  return { tell, dialog };
}

// The scene chosen first: the one the scene step came from, else one already showing this file.
function firstChoice(scenes: Scene[], offer: Offer): { owner: string; scene: string } {
  const from = sceneOriginIn(offer.saved.set);
  const known = from && scenes.find((one) => one.id === from.scene_id);
  const showing = known || scenes.find((one) => one.source?.kind === "library" && one.source.ref === offer.id);
  if (!showing) return { owner: "", scene: NEW };
  return { owner: showing.character_id ? "c:" + showing.character_id : "a:" + (showing.asset_id || ""), scene: showing.id };
}

// What the dialog has chosen so far, and the save.
function useSceneChoice(offer: Offer, onClose: () => void) {
  const [catalog] = useAnswer(() => api.catalog.read(), []);
  const scenes = catalog ? catalog.scenes : [];
  const [chosen, setChosen] = useState<{ owner: string; scene: string } | null>(null);
  const now = chosen || (catalog ? firstChoice(scenes, offer) : { owner: "", scene: NEW });
  const [name, setName] = useState(offer.name);
  const action = useAction({ inline: true });
  const who = ownerOf(now.owner);
  const theirs = scenes.filter((one) => (who?.character_id ? one.character_id === who.character_id : !!who && one.asset_id === who.asset_id));
  const scene = theirs.find((one) => one.id === now.scene) || null;
  const save = () => action.run(() => api.catalog.scenes.save({
    ...(scene ? { id: scene.id } : { ...who, name: name.trim() }),
    source: { kind: "library", ref: offer.id }, length_ms: Number(offer.saved.animation.duration_ms) || undefined,
  }), { say: (made) => t("{name} in the catalog now plays this file", { name: made.name }), onDone: onClose });
  return { catalog, now, setChosen, name, setName, theirs, scene, save, isReady: !!who && (!!scene || !!name.trim()), ...action };
}

type Choice = ReturnType<typeof useSceneChoice>;

// Whose scene, and which: a new one by name, or one it has.
function SceneFields({ choice }: { choice: Choice }): JSX.Element {
  const { catalog, now, setChosen, name, setName, theirs, scene } = choice;
  const owners = catalog ? [
    ...catalog.characters.map((one) => ({ value: "c:" + one.id, label: one.name, detail: one.role })),
    ...catalog.assets.map((one) => ({ value: "a:" + one.id, label: one.name, detail: t("asset") })),
  ] : [];
  const scenes = [{ value: NEW, label: t("a new scene") }, ...theirs.map((one) => ({ value: one.id, label: one.name, detail: one.source ? t("has a file") : "" }))];
  return (
    <>
      <Select label={t("character or asset")} value={now.owner} searchable={owners.length > 8}
        options={[{ value: "", label: t("choose…") }, ...owners]}
        onChange={(event) => setChosen({ owner: event.currentTarget.value, scene: NEW })} />
      {now.owner && <Select label={t("scene")} value={now.scene} options={scenes}
        onChange={(event) => setChosen({ ...now, scene: event.currentTarget.value })} />}
      {now.owner && !scene && <TextField label={t("name")} value={name} onInput={(event) => setName(event.currentTarget.value)} />}
      {scene && <span class="hint">{scene.source ? t("Its composed file is replaced by this one.") : t("This becomes its composed file.")}</span>}
    </>
  );
}

type SceneOfferDialogProps = { offer: Offer; onClose: () => void };

function SceneOfferDialog({ offer, onClose }: SceneOfferDialogProps): JSX.Element {
  const choice = useSceneChoice(offer, onClose);
  const { busy, problem, scene, isReady } = choice;
  const title = t("add to catalog as a scene");
  return (
    <Dialog size="small" label={title} onClose={onClose} locked={busy}>
      <DialogHeader title={title} onClose={onClose} disabled={busy} />
      <div class="dialog-body scene-offer">
        <div class="scene-offer-pic checker"><img class="px" src={api.library.imageUrl(offer.id)} alt={t("the composed animation")} /></div>
        <div class="scene-offer-fields">
          <SceneFields choice={choice} />
          <DialogError error={problem} />
        </div>
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose} disabled={busy}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || !isReady} onClick={choice.save}>
          {scene ? t("update {name}", { name: scene.name }) : t("add scene")}</button>
      </div>
    </Dialog>
  );
}
