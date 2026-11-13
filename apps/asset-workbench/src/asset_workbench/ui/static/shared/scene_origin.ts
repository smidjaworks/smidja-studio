// The catalog scene the scene step was last opened from (its drawer's "open in scene →"), so a
// save there offers to update that scene rather than add another. Only this page's memory: a
// reload, or a save in another set, forgets it.

export type SceneOrigin = { scene_id: string; name: string; owner: string; set: string };

let origin: SceneOrigin | null = null;

export function rememberSceneOrigin(from: SceneOrigin | null): void {
  origin = from;
}

// The scene a save in `set` came from, if it came from one.
export function sceneOriginIn(set: string): SceneOrigin | null {
  return origin && origin.set === set ? origin : null;
}
