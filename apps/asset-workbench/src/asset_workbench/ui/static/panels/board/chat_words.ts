// What a board chat's tool call says on its row (chat.tsx): the tool's doing in a few words, with
// the things it names by their names on the board, and the thing to ring when the row is pointed
// at. A call to a tool this page does not know is shown by its name.

import { t, tn } from "../../lib/i18n.js";
import type { BoardDoc } from "./model.js";
import { chipName } from "./making.js";
import type { ChatCall } from "./use_board_chat.js";

type Args = Record<string, unknown>;
type Names = ReadonlyMap<string, string>;

// Every thing and relation on the board (ghosts too), by id, as a chip names it.
export function namesOf(doc: BoardDoc): Names {
  return new Map(doc.items.map((it) => [it.id, chipName(it)]));
}

const text = (value: unknown): string => (typeof value === "string" ? value : "");
const ids = (value: unknown): string[] => (Array.isArray(value) ? value.filter((id): id is string => typeof id === "string") : []);
const nameOf = (names: Names, id: unknown): string => names.get(text(id)) || text(id);

// A note's title: its first line without the heading's #.
const titleOf = (note: unknown): string => text(note).split("\n")[0].replace(/^#+\s*/, "").trim();

function listed(names: Names, value: unknown): string {
  const all = ids(value).map((id) => nameOf(names, id));
  if (all.length > 2) return tn(all.length, "{n} thing", "{n} things");
  return all.length === 2 ? t("{one} and {other}", { one: all[0], other: all[1] }) : all[0] ?? "";
}

const SAYS: Record<string, (args: Args, names: Names) => string> = {
  list_boards: () => t("list the boards"),
  read_board: () => t("read the board"),
  new_board: (args) => t("make board “{name}”", { name: text(args.name) }),
  add_note: (args) => (args.page ? t("add page “{title}”", { title: titleOf(args.text) }) : t("add note “{title}”", { title: titleOf(args.text) })),
  add_swatch: (args) => tn(ids(args.colours).length, "add a swatch of {n} colour", "add a swatch of {n} colours"),
  add_picture: (args) => (args.name ? t("add picture “{name}”", { name: text(args.name) }) : t("add a picture")),
  add_drawing: () => t("add a drawing"),
  add_group: (args) => t("make group “{name}”", { name: text(args.name) }),
  edit_note: (args, names) => t("rewrite {thing}", { thing: nameOf(names, args.id) }),
  relate: (args, names) => t("relate {from} → {to}", { from: nameOf(names, args.from), to: nameOf(names, args.to) }),
  move_into_group: (args, names) => (args.group
    ? t("move {things} into {group}", { things: listed(names, args.ids), group: nameOf(names, args.group) })
    : t("take {things} out of their group", { things: listed(names, args.ids) })),
  remove: (args, names) => t("remove {things}", { things: listed(names, args.ids) }),
  view_picture: (args, names) => t("look at {thing}", { thing: nameOf(names, args.id) }),
};

// The row's words for `call`.
export function callText(call: ChatCall, names: Names): string {
  const says = SAYS[call.tool];
  return says ? says(call.args as Args, names) : call.tool;
}

// The row's small line: a relation's name, else the id of what it made or changed.
export function callDetail(call: ChatCall): string {
  const args = call.args as Args;
  if (call.tool === "relate" && args.label) return `“${text(args.label)}”`;
  return text((call.result as Args | undefined)?.id) || text(args.id);
}

// The thing to ring while the row is pointed at: what the call made, or the first thing it names.
export function ringOf(call: ChatCall): string | null {
  const args = call.args as Args;
  const made = text((call.result as Args | undefined)?.id);
  return made || text(args.id) || text(args.from) || ids(args.ids)[0] || text(args.group) || null;
}

// Whether a call only reads (its row is marked with an eye, not a tick).
export const isReading = (call: ChatCall): boolean => ["list_boards", "read_board", "view_picture"].includes(call.tool);
