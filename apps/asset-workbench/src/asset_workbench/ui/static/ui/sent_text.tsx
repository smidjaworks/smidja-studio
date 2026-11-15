// Sent text (`.sent-text`): the whole text a model is sent, shown where a form builds it out of
// parts. While nobody has touched it, it is `composed` and follows the parts; a change makes it
// the person's own (`own` a string, the mark *yours*), which the parts no longer rewrite, until
// *back to the parts* gives it up (`onOwn(null)`). The form keeps `own`; this draws it.

import type { JSX } from "preact";
import { TextArea } from "./fields.js";
import { t } from "../lib/i18n.js";

type SentTextProps = {
  title: string;
  composed: string;
  own: string | null | undefined;
  onOwn: (text: string | null) => void;
  hint?: string;
  rows?: number;
  maxLength?: number;
};

export function SentText({ title, composed, own, onOwn, hint, rows = 4, maxLength }: SentTextProps): JSX.Element {
  const isOwn = own !== null && own !== undefined;
  return (
    <div class={"sent-text" + (isOwn ? " own" : "")}>
      <div class="sent-text-head">
        <span class="sent-text-cap">{title}</span>
        {isOwn && <span class="chip info" title={t("changed by hand; the parts no longer rewrite it")}>{t("yours")}</span>}
      </div>
      <TextArea bare rows={rows} label={title} value={isOwn ? own : composed} maxLength={maxLength}
        onInput={(e) => onOwn(e.currentTarget.value)} />
      <div class="sent-text-foot">
        <span class="hint grow">{hint || t("put together from the parts · yours once you change it")}</span>
        <button type="button" class="btn text small" disabled={!isOwn} onClick={() => onOwn(null)}>{t("back to the parts")}</button>
      </div>
    </div>
  );
}
