// A hidden file chooser and the way to open it, for a button or a menu item that says "choose
// files…": `input` goes anywhere in the markup, `choose()` opens the system's dialog, and
// `onFiles` hears what was chosen.

import type { JSX, TargetedEvent } from "preact";
import { useRef } from "../vendor/hooks.module.js";

export type FileInputOptions = { accept: string; label: string; multiple?: boolean };
export type FileInput = { input: JSX.Element; choose: () => void };

// `onFiles` hears the files chosen, in order, and only when there are any; the input is emptied
// after, so the same file can be chosen again. `label` names the hidden input for a screen reader.
export function useFileInput(onFiles: (files: File[]) => void, { accept, label, multiple = false }: FileInputOptions): FileInput {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const handleChange = (event: TargetedEvent<HTMLInputElement>): void => {
    const files = [...(event.currentTarget.files || [])];
    event.currentTarget.value = "";
    if (files.length) onFiles(files);
  };
  const input = <input ref={inputRef} type="file" accept={accept} multiple={multiple} hidden aria-label={label} onChange={handleChange} />;
  return { input, choose: () => inputRef.current?.click() };
}
