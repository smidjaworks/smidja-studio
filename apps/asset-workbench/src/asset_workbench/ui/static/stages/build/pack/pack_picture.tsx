// One picture on the sheet (sheet canvas 2026-11-03, M3): "+ add › a picture…" opens the shared
// picture picker (renders, the library, a file from disk) in a dialog, and picture files dropped
// on the sets list do the same without it. Either way the picture is sent to the server, which
// keeps a copy beside the set's outputs (sprite_workbench/pack.py, keep_picture), and the page adds
// a row naming it: one cell, an animation of one frame.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../../ui/dialog.js";
import { useBanner } from "../../../ui/banner.js";
import { PicturePicker, rememberPicture } from "../../../shared/picturepicker.js";
import { isSendable, sourceOf } from "../../../shared/sources.js";
import * as api from "../api.js";

// What the server answers once it keeps a picture.
export type KeptPicture = { picture: string; width: number; height: number };

// A choice the picker hands back: a render, a library file or a file from disk (its data URL).
type Choice = { kind: string; name?: string; preview?: string; [more: string]: unknown };

// The picture picked, as the bytes the server keeps: a render or a library file is read from
// where the page shows it, a file from disk is already here (its data URL).
async function blobOf(choice: Choice): Promise<Blob> {
  const url: string = isSendable(choice.kind) ? sourceOf(choice.kind).imageUrl(choice) : choice.preview || "";
  const response = await fetch(url);
  if (!response.ok) throw new Error("the picture could not be read");
  return response.blob();
}

// A picture file dropped on the list, kept.
export const keepFile = (file: File): Promise<KeptPicture> =>
  api.pack.keepPicture(file.name || "picture.png", file);

type SheetPictureDialogProps = {
  onKept: (kept: KeptPicture) => void;
  onClose: () => void;
};

export function SheetPictureDialog({ onKept, onClose }: SheetPictureDialogProps): JSX.Element {
  const showBanner = useBanner();
  const [picked, setPicked] = useState<Choice | null>(null);
  const [busy, setBusy] = useState(false);
  const keep = async (choice: Choice | null) => {
    if (!choice || busy) return;
    setBusy(true);
    try {
      const kept: KeptPicture = await api.pack.keepPicture(choice.name || "picture.png", await blobOf(choice));
      rememberPicture(choice);
      onKept(kept);
    } catch (error) {
      showBanner.error(error as Error);
      setBusy(false);
    }
  };
  const title = "a picture on the sheet";
  return (
    <Dialog size="large" className="pack-picture" label={title} locked={busy} onClose={onClose}>
      <DialogHeader title={title} disabled={busy} onClose={onClose} />
      <div class="dialog-body">
        <PicturePicker picked={picked} onPick={setPicked} onUse={(p: Choice) => { setPicked(p); keep(p); }} />
      </div>
      <div class="dialog-footer">
        <span class="hint">one cell on the sheet, and an animation of one frame named after it</span>
        <span class="grow"></span>
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>cancel</button>
        <button type="button" class="btn filled" disabled={!picked || busy} onClick={() => keep(picked)}>
          {busy ? "keeping it…" : "put it on the sheet"}</button>
      </div>
    </Dialog>
  );
}
