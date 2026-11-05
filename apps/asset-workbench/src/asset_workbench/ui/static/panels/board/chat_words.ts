// What a board chat's tool call says on its row (chat.tsx): the tool's own sentence
// (lib/agent_tools.ts, from the tool's description), with the things it names by their names on
// the board, and the thing to ring when the row is pointed at.

import { callDetail, callSays, isReading as isReadingCall } from "../../lib/agent_tools.js";
import type { AgentTools, Names } from "../../lib/agent_tools.js";
import type { BoardDoc } from "./model.js";
import { chipName } from "./making.js";
import type { ChatCall } from "./use_board_chat.js";

type Args = Record<string, unknown>;
// What a row's words are read from: the tools' sentences, and the board's things by id.
export type RowWords = { tools: AgentTools; names: Names };

// Every thing on the board (ghosts too), by id, as a chip names it.
export function wordsOf(tools: AgentTools, doc: BoardDoc): RowWords {
  return { tools, names: new Map(doc.items.map((it) => [it.id, chipName(it)])) };
}

const text = (value: unknown): string => (typeof value === "string" ? value : "");
const ids = (value: unknown): string[] => (Array.isArray(value) ? value.filter((id): id is string => typeof id === "string") : []);
const asCall = (call: ChatCall) => ({ tool: call.tool, args: call.args as Args });

// The row's words for `call`.
export const callText = (call: ChatCall, words: RowWords): string => callSays(words.tools, asCall(call), words.names);

// The row's small line: the tool's own, else the id of what it made or changed.
export function detailOf(call: ChatCall, words: RowWords): string {
  return callDetail(words.tools, asCall(call)) || text((call.result as Args | undefined)?.id) || text((call.args as Args).id);
}

// The thing to ring while the row is pointed at: what the call made, or the first thing it names.
export function ringOf(call: ChatCall): string | null {
  const args = call.args as Args;
  const made = text((call.result as Args | undefined)?.id);
  return made || text(args.id) || text(args.from) || ids(args.ids)[0] || text(args.group) || null;
}

// Whether a call only reads (its row is marked with an eye, not a tick).
export const isReading = (call: ChatCall, words: RowWords): boolean => isReadingCall(words.tools, asCall(call));
