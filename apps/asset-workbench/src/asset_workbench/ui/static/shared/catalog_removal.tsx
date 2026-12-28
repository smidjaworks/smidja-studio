// Removing a character or an area, asked the same way wherever it is removed (the catalog, the
// levels place): the shared RemoveDialog with the server's count of what goes with it (its
// slots, scenes, items and sounds; its level, backgrounds and what was placed) and of what stays and is
// left without it (story steps, dialog lines, sprites in levels, cards on boards).

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { t, tw, w } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { RemoveDialog } from "./remove_dialog.js";

type Removal = Answer<"getCatalogRemoval">;
type Kind = Removal["kind"];
type Count = Removal["goes"][number];

// What each count is called; marked words, drawn with tw().
const SAID: Record<Count["what"], string> = {
  animations: w("animation slots"),
  scenes: w("scenes"),
  items: w("items it holds"),
  sounds: w("sounds"),
  relations: w("ties to other characters"),
  level: w("its level"),
  backgrounds: w("backgrounds (its layers)"),
  sprites: w("placed sprites"),
  props: w("placed props"),
  markers: w("markers"),
  tile_layers: w("tile layers"),
  variations: w("variations, characters of their own from now on"),
  story_steps: w("story steps it is in"),
  dialog_lines: w("dialog lines left without a speaker"),
  level_sprites: w("its sprites placed in levels"),
  voice_lines: w("lines it says outside dialogs"),
  recordings: w("recordings of its voice and lines"),
  made_sounds: w("sounds to be made for it"),
  sound_takes: w("takes of those sounds"),
  borrowed_voices: w("variations that speak with its voice"),
  board_cards: w("its cards on boards"),
};

// A story step names an area as its place, a character as someone in it.
const label = (kind: Kind, what: Count["what"]): string =>
  (kind === "area" && what === "story_steps" ? t("story steps that happen there") : tw(SAID[what]));

const rows = (kind: Kind, counts: ReadonlyArray<Count>): [string, number][] =>
  counts.filter((each) => each.count > 0).map((each): [string, number] => [label(kind, each.what), each.count]);

const STAYS: Record<Kind, string> = {
  character: w("The pictures and sounds in assets stay."),
  area: w("The pictures in assets stay, and so does a scene already exported to the Godot game."),
};

type CatalogRemoveDialogProps = {
  kind: Kind;
  id: string;
  name: string;
  onConfirm: () => unknown;
  onClose: () => void;
};

// The red button names what goes ("remove Moss Imp", D5 of the one set).
export function CatalogRemoveDialog({ kind, id, name, onConfirm, onClose }: CatalogRemoveDialogProps): JSX.Element {
  const showBanner = useBanner();
  const [found] = useAnswer(() => api.catalog.removal(kind, id), [kind, id],
    { onError: (error) => { showBanner.error(error); onClose(); } });
  const goes = found ? rows(kind, found.goes) : null;
  return <RemoveDialog what={name} action={t("remove {what}", { what: name })}
    goes={goes && goes.length === 0 ? undefined : goes}
    used={found ? rows(kind, found.loses) : undefined}
    usedLead={t("These stay, and are left without it:")}
    stays={tw(STAYS[kind])} onConfirm={onConfirm} onClose={onClose} />;
}
