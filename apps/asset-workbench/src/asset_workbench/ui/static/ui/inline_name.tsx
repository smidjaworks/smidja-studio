// A name renamed where it stands (duplication scan 2026-11-03, cluster 12): a dialog's or a
// quest's title, a look's tag. Imported through ui/fields.js, beside the TextField it becomes.

import type { ComponentChildren, JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { TextField } from "./fields.js";

// Whether an InlineName is being typed in: the caller's (`editing`, `onEditing`) when given, so a
// menu's "rename…" can start it too, else its own.
function useEditing(editing: boolean | undefined, onEditing: ((isEditing: boolean) => void) | undefined) {
  const [isOwnEditing, setOwnEditing] = useState(false);
  const setEditing = (isEditing: boolean) => {
    setOwnEditing(isEditing);
    if (onEditing) onEditing(isEditing);
  };
  return [editing ?? isOwnEditing, setEditing] as const;
}

type InlineNameProps = {
  name: string;
  onRename: (name: string) => void;
  label: string;
  title?: string;
  ariaLabel?: string;
  className?: string;
  inputClassName?: string;
  maxLength?: number;
  blurKeeps?: boolean;
  editing?: boolean;
  onEditing?: (isEditing: boolean) => void;
  children?: ComponentChildren;
};

// A name renamed where it stands: a button (showing `children`, else the name) that becomes a
// bare TextField with the name in it, selected. Enter or leaving the field keeps it (`blurKeeps`
// false: leaving gives up, as a tag chip does); Esc gives up. `onRename` hears only a name that
// is not empty and not the one there was, trimmed. `label` names the field; `title`, `ariaLabel`
// and `className` are the button's, `inputClassName` the field's look.
export function InlineName({
  name, onRename, label, title, ariaLabel, className, inputClassName = "select text", maxLength,
  blurKeeps = true, editing, onEditing, children,
}: InlineNameProps): JSX.Element {
  const [isEditing, setEditing] = useEditing(editing, onEditing);
  const [draft, setDraft] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  // Set once the typing ends, so the blur as the field goes does not end it a second time.
  const isDone = useRef(false);
  useEffect(() => {
    if (!isEditing || !inputRef.current) return;
    isDone.current = false;
    inputRef.current.focus();
    inputRef.current.select();
  }, [isEditing]);
  const finish = (isKept: boolean) => {
    if (isDone.current) return;
    isDone.current = true;
    const typed = (draft ?? name).trim();
    setDraft(null);
    setEditing(false);
    if (isKept && typed && typed !== name) onRename(typed);
  };
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    finish(false);
  };
  if (!isEditing) {
    return <button type="button" class={className} title={title} aria-label={ariaLabel} onClick={() => setEditing(true)}>{children ?? name}</button>;
  }
  return (
    <TextField bare className={inputClassName} label={label} value={draft ?? name} maxLength={maxLength} inputRef={inputRef}
      onInput={(event) => setDraft(event.currentTarget.value)} onEnter={() => finish(true)} onBlur={() => finish(blurKeeps)}
      onKeyDown={handleKeyDown} />
  );
}
