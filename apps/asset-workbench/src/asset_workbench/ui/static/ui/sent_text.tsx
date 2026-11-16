// Sent text (`.sent-text`): the whole text a model is sent, shown where a form builds it out of
// parts. While nobody has touched it, it is `composed` and follows the parts; a change makes it
// the person's own (`own` a string, the mark *yours*), which the parts no longer rewrite, until
// *back to the parts* gives it up (`onOwn(null)`). The form keeps `own`; this draws it.
// A text no parts put together (a writer's document) is `mono`; the caption can say what the text
// is (`aside`), the foot's way back can be named and led elsewhere (`back`), and the form's own
// buttons follow it (`actions`).

import type { ComponentChildren, JSX } from "preact";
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
  aside?: string;
  mono?: boolean;
  // The foot's way back when it is not to the parts: its words and what it does (always offered).
  back?: { label: string; onBack: () => void };
  actions?: ComponentChildren;
};

export function SentText({ title, composed, own, onOwn, hint, rows = 4, maxLength, aside, mono = false, back, actions }: SentTextProps): JSX.Element {
  const isOwn = own !== null && own !== undefined;
  return (
    <div class={"sent-text" + (isOwn ? " own" : "") + (mono ? " mono" : "")}>
      <div class="sent-text-head">
        <span class="sent-text-cap">{aside ? `${title} · ${aside}` : title}</span>
        {isOwn && <span class="chip info" title={t("changed by hand; the parts no longer rewrite it")}>{t("yours")}</span>}
      </div>
      <TextArea bare rows={rows} label={title} value={isOwn ? own : composed} maxLength={maxLength}
        onInput={(e) => onOwn(e.currentTarget.value)} />
      <div class="sent-text-foot">
        <span class="hint grow">{hint || t("put together from the parts · yours once you change it")}</span>
        {back ? <button type="button" class="btn text small" onClick={back.onBack}>{back.label}</button>
          : <button type="button" class="btn text small" disabled={!isOwn} onClick={() => onOwn(null)}>{t("back to the parts")}</button>}
        {actions}
      </div>
    </div>
  );
}
