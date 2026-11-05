// The agent tools as the server describes them (GET /agent/tools, docs/spec/agent-tools.md), and
// what a call to one is called where a person watches it: a row of a chat. The page knows no
// tool by name. A tool's `says` is its sentence in English (workbench-api's agent-tools/tools.yaml
// says how it is written), translated here like any word a list keeps; a place gives the names
// of its things by id. A tool the server does not describe (an older chat) reads as its name.

import * as api from "./api.js";
import { t, tn, tw } from "./i18n.js";

export type AgentTool = Schema<"AgentTool">;
export type AgentTools = ReadonlyMap<string, AgentTool>;
type Line = Schema<"AgentToolLine">;
type Fill = Schema<"AgentToolFill">;
// A call as a chat keeps it: the tool's name and the arguments it was given.
export type ToolCall = { tool: string; args: Record<string, unknown> };
// A place's things by id, as the place names them.
export type Names = ReadonlyMap<string, string>;

export const NO_TOOLS: AgentTools = new Map();
let asked: Promise<AgentTools> | null = null;

// The tools, read once; asked again after a failure.
export function agentTools(): Promise<AgentTools> {
  asked ??= api.agent.tools()
    .then((listed): AgentTools => new Map(listed.tools.map((tool) => [tool.name, tool])))
    .catch((error) => { asked = null; throw error; });
  return asked;
}

const text = (value: unknown): string => (typeof value === "string" || typeof value === "number" ? String(value) : "");
const listOf = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);
const isGiven = (value: unknown): boolean => (Array.isArray(value) ? value.length > 0 : value != null && value !== "" && value !== false);
const nameOf = (names: Names, id: unknown): string => names.get(text(id)) || text(id);

// A text's title: its first line without a heading's #.
const titleOf = (value: unknown): string => text(value).split("\n")[0].replace(/^#+\s*/, "").trim();

// The things a list of ids names: one, two joined, or how many.
function listed(names: Names, value: unknown): string {
  const all = listOf(value).map((id) => nameOf(names, id));
  if (all.length > 2) return tn(all.length, "{n} thing", "{n} things");
  return all.length === 2 ? t("{one} and {other}", { one: all[0], other: all[1] }) : all[0] ?? "";
}

// What one {name} of a sentence is filled with.
function filled(fill: Fill | undefined, name: string, call: ToolCall, names: Names): string | number {
  if (!fill) return text(call.args[name]);
  const value = call.args[fill.arg];
  if (fill.as === "count") return listOf(value).length;
  if (fill.as === "names") return listed(names, value);
  return fill.as === "name" ? nameOf(names, value) : titleOf(value);
}

// The {names} of `sentence`, each filled from the call.
function paramsOf(sentence: string, tool: AgentTool, call: ToolCall, names: Names): Record<string, string | number> {
  const wanted = [...sentence.matchAll(/\{(\w+)\}/g)].map((match) => match[1]);
  return Object.fromEntries(wanted.map((name) => [name, filled(tool.says.fills[name], name, call, names)]));
}

// The line said of a call: the first whose `when` argument was given, else the last.
function lineOf(tool: AgentTool, call: ToolCall): Line {
  const lines = tool.says.lines;
  return lines.find((line) => !line.when || isGiven(call.args[line.when])) ?? lines[lines.length - 1];
}

// What a call is called: its tool's sentence, with the things it names by their names.
export function callSays(tools: AgentTools, call: ToolCall, names: Names): string {
  const tool = tools.get(call.tool);
  if (!tool) return call.tool;
  const line = lineOf(tool, call);
  const params = paramsOf(line.say + (line.one ?? ""), tool, call, names);
  return line.one ? tn(Number(params.n), line.one, line.say, params) : tw(line.say, params);
}

// The call's small line, when its tool has one and the arguments it names were given.
export function callDetail(tools: AgentTools, call: ToolCall): string {
  const tool = tools.get(call.tool);
  const detail = tool?.says.detail;
  if (!tool || !detail) return "";
  const params = paramsOf(detail, tool, call, NO_NAMES);
  return Object.values(params).every(isGiven) ? tw(detail, params) : "";
}

const NO_NAMES: Names = new Map();

// Whether a call only reads; a tool not described is taken to change something.
export const isReading = (tools: AgentTools, call: ToolCall): boolean => !!tools.get(call.tool)?.annotations.readOnlyHint;
