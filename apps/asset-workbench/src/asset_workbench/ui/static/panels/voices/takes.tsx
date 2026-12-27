// A line's takes, in its pane (voices canvas 2026-12-27): *TakeRow*, one take, heard, used or put
// aside; under it how it was recorded and what the voice server found in it. A named line may use
// several (the game plays one of them at random), a line of the story one.

import type { JSX } from "preact";
import * as api from "../../lib/api.js";
import { classes } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { openInAssets } from "../../shared/open_assets.js";
import { TrackLine } from "../../shared/track_player.js";
import { IconCheck, IconMore } from "../../ui/icons.js";
import { MenuButton, tidyMenu } from "../../ui/menus.js";
import { checkOf, directionWords, isNamed, recordedAs } from "./model.js";
import type { Line, Take } from "./model.js";
import type { Voices } from "./use_voices.js";

// "checked", or what is wrong with it.
function CheckMark({ take }: { take: Take }): JSX.Element | null {
  const check = checkOf(take);
  if (!check) return null;
  return check.isGood
    ? <span class="rot-ok" title={check.title}><IconCheck size="xs" /> {check.words}</span>
    : <span class="chip warn" title={check.title}>{check.words}</span>;
}

type TakeRowProps = { line: Line; take: Take; voices: Voices };

function TakeMenu({ line, take, voices }: TakeRowProps): JSX.Element {
  const isAsSaid = directionWords(take) === directionWords(line);
  const { library_id: library } = take;
  const ways: Record<string, () => void> = {
    direct: () => { void voices.write([{ id: line.id, emotion: take.emotion, intent: take.intent }]); },
    unpick: () => { void voices.mark({ unpick: [take.id] }); },
    assets: () => { if (library) openInAssets(library); },
    drop: () => { void voices.mark({ drop: [take.id] }); },
  };
  const items = tidyMenu<Exclude<MenuItem, "divider">>([
    !isAsSaid && { id: "direct", label: t("direct it as this take was") },
    take.picked && { id: "unpick", label: t("stop using it") },
    !!library && { id: "assets", label: t("in assets →") },
    "divider",
    { id: "drop", label: t("drop"), danger: true },
  ]);
  return <MenuButton label={t("more for this take")} icon={<IconMore size="md" />} items={items} onPick={(id) => ways[id]?.()} />;
}

export function TakeRow({ line, take, voices }: TakeRowProps): JSX.Element {
  const isAnotherVoice = line.why.includes("voice") && take.picked;
  const act = take.dropped
    ? <button type="button" class="btn text small" onClick={() => { void voices.mark({ undrop: [take.id] }); }}>{t("take it back")}</button>
    : take.picked ? <span class="chip ok">{t("in use")}</span>
    : <button type="button" class="btn tonal small" title={isNamed(line) ? t("the game plays one of the takes in use at random") : undefined}
        disabled={voices.busy} onClick={() => { void voices.mark({ pick: [take.id] }); }}>{t("use this")}</button>;
  return (
    <div class={classes("take-row stack gap-4", take.dropped && "dropped")}>
      <div class="take-top"><TrackLine id={"take:" + take.id} src={api.voices.takeUrl(take.id)} label={t("this take")} grow />{act}
        {!take.dropped && <TakeMenu line={line} take={take} voices={voices} />}</div>
      <div class="take-under"><span>{recordedAs(take, line)}{isAnotherVoice && ` · ${t("the voice before")}`}</span><CheckMark take={take} /></div>
    </div>
  );
}

// The takes, newest last, those put aside at the foot.
export function Takes({ line, voices }: { line: Line; voices: Voices }): JSX.Element {
  const kept = line.takes.filter((take) => !take.dropped);
  const dropped = line.takes.filter((take) => take.dropped);
  return <div>{[...kept, ...dropped].map((take) => <TakeRow key={take.id} line={line} take={take} voices={voices} />)}</div>;
}
