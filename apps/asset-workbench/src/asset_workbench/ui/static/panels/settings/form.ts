// The settings dialog's form (settings.tsx). Every setting is kept the moment it is changed: a
// text field when it is left or Enter is pressed, a choice when it is made. Beside each field a
// mark: "saved" for a moment after it was kept, or the reason it was not. A settings read does
// not wipe what was typed and not yet kept; leaving the page straight from a field keeps it.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { errorText } from "../../lib/i18n.js";
import type { SettingRowDef, SettingsAnswer, SettingsForm } from "./sections.js";

// How long "saved ✓" stays by a field.
const SAVED_MS = 1800;

type Marks = Record<string, string | null>;
export type Patch = BodyOf<"changeSettings">;

const textOf = (values: SettingsForm | SettingsAnswer | null | undefined, key: string): unknown =>
  (values as Record<string, unknown> | null | undefined)?.[key] ?? ""; // read by a row's key

// The marks beside the fields, each "saved" clearing itself a moment later.
function useMarks() {
  const [marks, setMarks] = useState<Marks>({});
  const timers = useRef<Record<string, ReturnType<typeof setTimeout>>>({});
  useEffect(() => () => Object.values(timers.current).forEach(clearTimeout), []);
  const mark = (keys: string[], value: string | null): void => {
    setMarks((now) => ({ ...now, ...Object.fromEntries(keys.map((key) => [key, value])) }));
    if (value !== "saved") return;
    for (const key of keys) {
      clearTimeout(timers.current[key]);
      timers.current[key] = setTimeout(() => setMarks((now) => (now[key] === "saved" ? { ...now, [key]: null } : now)), SAVED_MS);
    }
  };
  const isSaved = (key: string): boolean => marks[key] === "saved";
  const refused = (key: string): string | null => (marks[key] && marks[key] !== "saved" ? marks[key] : null);
  return { marks, mark, isSaved, refused };
}

type UseSettingsFormOptions = { settings: SettingsAnswer | null; rows: SettingRowDef[]; onChanged: (saved: SettingsAnswer) => void };

export function useSettingsForm({ settings, rows, onChanged }: UseSettingsFormOptions) {
  const [form, setForm] = useState<SettingsForm>(() => ({ ...(settings || {}) }));
  const { marks, mark, isSaved, refused } = useMarks();
  // The fields typed into: kept when left, or when the page is left from one.
  const textFields = rows.filter((row) => row.kind === "text" || row.kind === "folder").map((row) => row.id);
  // The text fields typed into and not yet kept (against `was`), so a settings read does not wipe them.
  const typedInto = (values: SettingsForm, was: SettingsAnswer | null): string[] => textFields.filter((key) => textOf(values, key) !== textOf(was, key));
  const pendingOf = (values: SettingsForm, was: SettingsAnswer | null): SettingsForm =>
    Object.fromEntries(typedInto(values, was).map((key) => [key, values[key]]));
  // The settings the form was last filled from: a field typed into differs from these, not from
  // the new ones (a save that answers after the page reopened changes a field nobody typed in).
  const filledFrom = useRef(settings);
  useEffect(() => {
    const was = filledFrom.current;
    filledFrom.current = settings;
    setForm((now) => ({ ...(settings || {}), ...pendingOf(now, was) }));
  }, [settings]);
  // Keep a change now. `keys` are the fields it marks as saved (or as refused).
  const keep = (patch: Patch, keys: string[] = Object.keys(patch)): Promise<boolean> =>
    api.settings.update(patch)
      .then((answer) => { mark(keys, "saved"); onChanged(answer); return true; })
      .catch((e) => { mark(keys, errorText(e)); return false; });
  const setField = (key: string, value: unknown): void => { setForm((now) => ({ ...now, [key]: value })); if (refused(key)) mark([key], null); };
  const keepField = (key: string): Promise<boolean> => {
    const value = textOf(form, key);
    // Only a text or folder row is kept this way, and its value is a string.
    return value !== textOf(settings, key) ? keep({ [key]: value } as Patch) : Promise.resolve(true);
  };
  // A choice or a switch: set and kept at once.
  const pick = (key: string, value: unknown): void => { setForm((now) => ({ ...now, [key]: value })); keep({ [key]: value } as Patch); }; // a row's key and its value
  // What was typed and not kept, for leaving the page straight from a field.
  const unkept = (): Patch => Object.fromEntries(typedInto(form, settings).map((key) => [key, textOf(form, key)])) as Patch; // text rows only
  return { form, setForm, marks, mark, isSaved, refused, keep, setField, keepField, pick, unkept };
}

export type SettingsFormState = ReturnType<typeof useSettingsForm>;
