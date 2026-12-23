// A scene's composed file playing (catalog canvas C1): on its card while pointed at or focused,
// and at the top of its drawer with the shared Transport, "view…" (the full player: onion, zoom,
// speed) and "open in the scene →" (compose on the set it was made on, with its base). The frames
// are read and drawn by shared/anim_play.tsx, the loop is lib/player.ts's.

import type { JSX } from "preact";
import { useEffect } from "../../vendor/hooks.module.js";
import { Sprite, Transport, useAnim } from "../../shared/anim_play.js";
import type { Anim, AnimState } from "../../shared/anim_play.js";
import { fitScale } from "../../shared/anim_clock.js";
import { usePlayer } from "../../lib/player.js";
import { EmptySlot } from "../../ui/empty.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { sceneOf } from "./slot_player.js";
import type { SceneWay } from "./slot_player.js";
import type { LibraryById, LibraryEntry } from "./portrait.js";
import type { CatalogData } from "./state.js";

type Scene = Schema<"Scene">;
type SceneCue = Schema<"SceneCue">;

// The tallest the drawer's player draws the file; a small one is drawn a whole number of times larger.
const STAGE = 160;
// The same on a scene's card.
const CARD = 72;

// The library entry a scene's composed file is, while it is still there.
export function sceneFileOf(scene: Scene, byId: LibraryById): LibraryEntry | null {
  const source = scene.source;
  return source && source.kind === "library" && source.ok !== false ? byId.get(source.ref) || null : null;
}

// Where "open in the scene →" goes: the set the composed file was saved in, on the sheet animation it
// rides; for a scene with no file yet, the scene step of its first layer that is a slot.
export function sceneWayOf(scene: Scene, data: CatalogData, byId: LibraryById): SceneWay {
  const made = sceneFileOf(scene, byId)?.provenance;
  if (made && made.project_path && made.set) {
    return { lineage: { project_path: made.project_path, set: made.set, base: made.animation || null } };
  }
  const layer = scene.layers.find((one) => one.animation_id);
  const slot = layer ? data.animations.find((one) => one.id === layer.animation_id) : null;
  return slot ? sceneOf(slot, byId) : { why: t("no composed file or slot yet: give the scene a layer that is a slot") };
}

const msBefore = (anim: Anim, at: number): number => anim.frames.slice(0, at).reduce((sum, frame) => sum + frame.ms, 0);

// The file's frames in a loop that plays only while `live` (or always, for the drawer's player).
function useScenePlay(anim: AnimState, playing: boolean) {
  const count = anim ? anim.frames.length : 0;
  return usePlayer(count, (at) => (anim ? anim.frames[at].ms : null), { playing });
}

type ScenePictureProps = { scene: Scene; file: LibraryEntry | null; live: boolean };

// The card's picture: the first frame, playing while the card is pointed at or focused.
export function ScenePicture({ scene, file, live }: ScenePictureProps): JSX.Element {
  if (!file) return <EmptySlot className="cat-sheet-pic">{t("no picture")}</EmptySlot>;
  return <span class="cat-sheet-pic checker"><PlayingSprite url={api.library.imageUrl(file.id)} live={live} alt={scene.name} /></span>;
}

type PlayingSpriteProps = { url: string; live: boolean; alt: string };

function PlayingSprite({ url, live, alt }: PlayingSpriteProps): JSX.Element {
  const anim = useAnim(url);
  const player = useScenePlay(anim, false);
  const shown = live ? player.at : 0;
  // Let go, it is the first frame again: the card's still.
  useEffect(() => { player.setPlaying(live); if (!live) player.setAt(0); }, [live]);
  const zoom = anim ? fitScale([anim.width, anim.height], CARD, CARD) : 1;
  return <Sprite url={url} anim={anim} index={shown} zoom={zoom} alt={alt} className="px" />;
}

type ScenePlayerProps = { scene: Scene; file: LibraryEntry; way: SceneWay; onView: () => void; onOpenScene: (() => void) | null };

// The drawer's player: the composed file playing, stepped with the Transport, its cues under it
// with where it is now.
export function ScenePlayer({ scene, file, way, onView, onOpenScene }: ScenePlayerProps): JSX.Element {
  const url = api.library.imageUrl(file.id);
  const anim = useAnim(url);
  const player = useScenePlay(anim, true);
  const count = anim ? anim.frames.length : 0;
  const zoom = anim ? fitScale([anim.width, anim.height], STAGE, STAGE) : 1;
  return (
    <div class="cat-scene-player stack gap-8">
      <div class="cat-scene-stage checker">
        <Sprite url={url} anim={anim} index={count ? player.at : 0} zoom={zoom}
          alt={count ? t("{title}, frame {n} of {count}", { title: scene.name, n: player.at + 1, count }) : scene.name} />
      </div>
      <div class="cat-row cat-scene-bar">
        <Transport playing={player.playing} onToggle={player.toggle} onStep={player.step} disabled={count < 2}>
          {count ? `${player.at + 1} / ${count}` : null}</Transport>
        <button type="button" class="btn tonal small" onClick={onView}>{t("view…")}</button>
        <span class="grow"></span>
        {onOpenScene && <button type="button" class="btn text small" disabled={!way.lineage}
          title={way.lineage ? t("open the set it was composed in, in the scene step") : way.why} onClick={onOpenScene}>{t("open in the scene →")}</button>}
      </div>
      {anim && scene.length_ms && scene.cues.length > 0 && <CueRuler cues={scene.cues} length={scene.length_ms} at={msBefore(anim, player.at)} />}
    </div>
  );
}

type CueRulerProps = { cues: SceneCue[]; length: number; at?: number | null };

// Where each sound starts along the scene, and where the file is now (`at`; a card's ruler has none).
export function CueRuler({ cues, length, at = null }: CueRulerProps): JSX.Element {
  const left = (ms: number) => `${Math.min(100, (ms / length) * 100)}%`;
  return (
    <span class="cat-scene-ruler" aria-hidden="true">
      {cues.map((cue) => <i key={cue.id} style={{ left: left(cue.at_ms) }}></i>)}
      {at !== null && <b class="cat-scene-head" style={{ left: left(at) }}></b>}
    </span>
  );
}
