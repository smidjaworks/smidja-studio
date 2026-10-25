"use strict";

// A picture for the level (canvas 2026-10-25, board 3): the shared PicturePicker (renders, library,
// disk) in a dialog. *place it* sends the choice to /levels/picture, which answers it as a library
// entry (a render or a file is kept as a new one); the editor then places it as a prop or a layer.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { PicturePicker, rememberPicture } from "../shared/picturepicker.js";
import { isSendable, sourceOf } from "../shared/sources.js";

// `onPlaced({entry_id, w, h, name})` once the picture is in the library.
export function LevelPictureDialog({ areaId, title, step, onPlaced, onClose }) {
  const showBanner = useBanner();
  const [picked, setPicked] = useState(null);
  const [busy, setBusy] = useState(false);

  const place = (choice) => {
    if (!choice || busy) return;
    setBusy(true);
    const body = {
      area_id: areaId,
      ...(isSendable(choice.kind) ? { [sourceOf(choice).field]: choice.id } : { upload: { name: choice.name, data: choice.data } }),
    };
    api.levels.picture(body)
      .then((answer) => { rememberPicture(choice); onPlaced(answer); })
      .catch((e) => { showBanner.error(e); setBusy(false); });
  };

  return html`<${Dialog} size="large" className="lv-picture" label=${title} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} step=${step} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${PicturePicker} picked=${picked} onPick=${setPicked} onUse=${(p) => { setPicked(p); place(p); }} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${!picked || busy} onClick=${() => place(picked)}>
        ${busy ? "placing…" : "place it"}</button>
    </div>
  <//>`;
}
