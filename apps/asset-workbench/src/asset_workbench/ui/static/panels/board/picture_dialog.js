"use strict";

// The board's "a picture" (board.js): the shared picture picker in a dialog, which puts the
// picture chosen on the board's server side before the board places it.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { PicturePicker, rememberPicture } from "../../shared/picturepicker.js";
import { isSendable, sourceOf } from "../../shared/sources.js";
import { t } from "../../lib/i18n.js";

// The picture dialog: the shared picker; `onPicked(answer)` once the board has the picture.
export function BoardPictureDialog({ onPicked, onClose }) {
  const showBanner = useBanner();
  const [picked, setPicked] = useState(null);
  const [busy, setBusy] = useState(false);
  const put = (choice) => {
    if (!choice || busy) return;
    setBusy(true);
    const body = isSendable(choice.kind) ? { [sourceOf(choice).field]: choice.id } : { upload: { name: choice.name, data: choice.data } };
    api.board.picture(body)
      .then((answer) => { rememberPicture(choice); onPicked(answer); })
      .catch((e) => { showBanner.error(e); setBusy(false); });
  };
  return html`<${Dialog} size="large" className="bd-picture" label=${t("a picture for the board")} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${t("a picture for the board")} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${PicturePicker} picked=${picked} onPick=${setPicked} onUse=${(p) => { setPicked(p); put(p); }} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${!picked || busy} onClick=${() => put(picked)}>
        ${busy ? t("putting it on…") : t("put it on the board")}</button>
    </div>
  <//>`;
}
