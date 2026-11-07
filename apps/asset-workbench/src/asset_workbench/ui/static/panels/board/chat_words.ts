// What a board chat's tool call says on its row (chat.tsx): the tool's own sentence
// (lib/agent_tools.ts, from the tool's description), with the things it names by their names on
// the board, and the thing to ring when the row is pointed at.

import { callDetail, callSays, isReading as isReadingCall } from "../../lib/agent_tools.js";
import { tn } from "../../lib/i18n.js";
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

// A page a search found: its title and address.
export type FoundPage = { title: string; url: string };

// What a search answered (its result holds `results` and who searched, `by`), or null.
function searchOf(call: ChatCall): { by: string; results: FoundPage[] } | null {
  const result = call.result as Args | undefined;
  if (call.status !== "done" || !result || !Array.isArray(result.results) || !text(result.by)) return null;
  const results = (result.results as Args[]).filter((page) => text(page.url)).map((page) => ({ title: text(page.title) || text(page.url), url: text(page.url) }));
  return { by: text(result.by), results };
}

// Every page the turn's searches found, each once, in the order found.
export function searchedOf(calls: ReadonlyArray<ChatCall>): FoundPage[] {
  const seen = new Map<string, FoundPage>();
  for (const call of calls) for (const page of searchOf(call)?.results ?? []) if (!seen.has(page.url)) seen.set(page.url, page);
  return [...seen.values()];
}

// A search's small line: how many pages, and who searched ("5 results · tavily").
function searchDetail(call: ChatCall): string {
  const search = searchOf(call);
  return search ? tn(search.results.length, "{n} result · {by}", "{n} results · {by}", { by: search.by }) : "";
}

// The row's small line: the tool's own, a search's results, else the id of what it made or changed.
export function detailOf(call: ChatCall, words: RowWords): string {
  return callDetail(words.tools, asCall(call)) || searchDetail(call) || text((call.result as Args | undefined)?.id) || text((call.args as Args).id);
}

// The thing to ring while the row is pointed at: what the call made, or the first thing it names.
export function ringOf(call: ChatCall): string | null {
  const args = call.args as Args;
  const made = text((call.result as Args | undefined)?.id);
  return made || text(args.id) || text(args.from) || ids(args.ids)[0] || text(args.group) || null;
}

// Whether a call only reads (its row is marked with an eye, not a tick).
export const isReading = (call: ChatCall, words: RowWords): boolean => isReadingCall(words.tools, asCall(call));
