// A sound's takes, in its pane: each heard, used or put aside (../take_parts.tsx), several of them in
// use for the game to vary between; then the files chosen on the same action, which the catalog keeps.

import type { JSX } from "preact";
import * as api from "../../../lib/api.js";
import { t } from "../../../lib/i18n.js";
import { openInAssets } from "../../../shared/open_assets.js";
import { IconMore } from "../../../ui/icons.js";
import { MenuButton, tidyMenu } from "../../../ui/menus.js";
import { TakeAct, TakeRow } from "../take_parts.js";
import { madeAs, srcOf } from "./model.js";
import type { Effect, Take, Track } from "./model.js";
import { levelText, stopsAt } from "./processing.js";
import type { Effects } from "./use_effects.js";

type EffectTakeProps = { effect: Effect; take: Take; effects: Effects };

function TakeMenu({ effect, take, effects }: EffectTakeProps): JSX.Element {
  const { library_id: library } = take;
  const ways: Record<string, () => void> = {
    words: () => { void effects.write([{ effect, change: { description: take.description, seconds: take.asked_seconds } }]); },
    unuse: () => { void effects.mark({ unuse: [take.id] }); },
    assets: () => { if (library) openInAssets(library); },
    drop: () => { void effects.mark({ drop: [take.id] }); },
  };
  const items = tidyMenu<Exclude<MenuItem, "divider">>([
    !!madeAs(take, effect) && { id: "words", label: t("ask for it as this take was") },
    take.in_use && { id: "unuse", label: t("stop using it") },
    !!library && { id: "assets", label: t("in assets →") },
    "divider",
    { id: "drop", label: t("drop"), danger: true },
  ]);
  return <MenuButton label={t("more for this take")} icon={<IconMore size="md" />} items={items} onPick={(id) => ways[id]?.()} />;
}

function EffectTake({ effect, take, effects }: EffectTakeProps): JSX.Element {
  const how = madeAs(take, effect);
  const stops = stopsAt(take, effect);
  return (
    <TakeRow id={"sound-take:" + take.id} src={srcOf(take)} loops={!!take.processing.loop} isDropped={take.dropped} menu={!take.dropped && <TakeMenu effect={effect} take={take} effects={effects} />}
      act={<TakeAct isDropped={take.dropped} isUsed={take.in_use} title={t("the game varies between the takes in use")}
        onUse={() => { void effects.mark({ use: [{ take: take.id }] }); }} onRestore={() => { void effects.mark({ undrop: [take.id] }); }} />}>
      {(how || stops !== null) && <>{how && <span class="one-line" title={how}>{how}</span>}{stops !== null && <span class="mono">{levelText(stops)}</span>}</>}</TakeRow>
  );
}

function FileTake({ track }: { track: Track }): JSX.Element {
  const { library_id: library } = track;
  return (
    <TakeRow id={"sound-file:" + library} src={api.library.imageUrl(library)} act={<span class="chip ok">{t("in use")}</span>}
      menu={<MenuButton label={t("more for this file")} icon={<IconMore size="md" />} items={[{ id: "assets", label: t("in assets →") }]} onPick={() => openInAssets(library)} />}>
      <span>{track.name} · {t("from a file")}</span></TakeRow>
  );
}

// The takes, newest last, those put aside at the foot.
export function Takes({ effect, effects }: { effect: Effect; effects: Effects }): JSX.Element {
  const kept = effect.takes.filter((take) => !take.dropped);
  const dropped = effect.takes.filter((take) => take.dropped);
  const row = (take: Take): JSX.Element => <EffectTake key={take.id} effect={effect} take={take} effects={effects} />;
  return <div>{kept.map(row)}{effect.tracks.map((track) => <FileTake key={track.library_id} track={track} />)}{dropped.map(row)}</div>;
}
