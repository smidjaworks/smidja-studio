// The offer, once, to fold a set made the old way into the set it came from (sets and characters
// canvas 2026-11-22, A1): a remove-background, resize or normalise used to make a new set
// ("fox-nobg"); now it is the set's next version. The band stands under the set bar while such a
// set is open: *fold into fox as v7* copies its frames in as that version, moves what named it (the
// catalog's links, its sheets) to fox and that version, and removes it; *keep it as a set* is
// remembered, and the band is not offered again. The offer is the server's (`fold` on the set's row).

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { useAction } from "../../ui/action.js";
import { tx, t } from "../../lib/i18n.js";
import type { SetRow } from "./build_setbar.js";

type FoldBandProps = { set: SetRow; onDone: () => void };

export function FoldBand({ set, onDone }: FoldBandProps): JSX.Element | null {
  const action = useAction();
  const offer = set.fold;
  if (!offer) return null;
  const answer = (said: "fold" | "keep") => action.run(() => api.build.fold(set.name, said), {
    say: said === "fold" ? t("{name} is v{n} of {into} now", { name: set.name, n: offer.version, into: offer.into }) : null,
    onDone,
  });
  return (
    <div class="clip-band fold-band" role="status">
      <span class="clip-band-text">{tx("{name} was made from {into} as a set of its own. Fold it into {into} as {version}?",
        { name: <b>{set.name}</b>, into: <b>{offer.into}</b>, version: <span class="mono">v{offer.version}</span> })}</span>
      <button type="button" class="btn tonal small" disabled={action.busy}
        title={t("its frames become v{n} of {into}; its links and sheets follow, and it is removed", { n: offer.version, into: offer.into })}
        onClick={() => answer("fold")}>{t("fold into {into} as v{n}", { into: offer.into, n: offer.version })}</button>
      <button type="button" class="btn text small" disabled={action.busy} title={t("not asked again for this set")}
        onClick={() => answer("keep")}>{t("keep it as a set")}</button>
    </div>
  );
}
