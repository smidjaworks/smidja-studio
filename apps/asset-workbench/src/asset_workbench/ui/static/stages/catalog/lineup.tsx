// The line-up: the cast side by side, so it can be judged together. Two views of it:
// - one animation (the height check, lineup_check.tsx): every character doing one anim type on one
//   floor, each standing by its lowest opaque pixel. A character with a set standing height has a
//   dashed line at that height over its sprite and a bracket from its measured top with the
//   difference; a table beside says how tall each stands, how tall it is set, its fps and frames,
//   what is off, and sets the standing height from the file.
// - every animation (lineup_every.tsx): one floor per anim type the cast requires or has, a column
//   per character, all at one zoom, so a short walk or a fast imp stands out down a column or across a row.
// "True scale" draws every file at one zoom (a file's pixel is a game pixel); "same height" makes
// them all as tall. A click on a sprite opens the player; on an empty cell, the slot. The rules are
// lineup_model.ts's.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { t } from "../../lib/i18n.js";
import { EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { usePref } from "../../lib/prefs.js";
import { Segmented } from "../../ui/toggles.js";
import { ChipGroup } from "../../ui/chip.js";
import { fitZoom, standsOf, useAnims, usePlayback } from "../../shared/anim_play.js";
import type { Anim, AnimState } from "../../shared/anim_play.js";
import { useAssign } from "../../shared/assign_dialog.js";
import { SlotPlayer, playsOf } from "./slot_player.js";
import { PageHead } from "../../ui/page_head.js";
import { FACINGS, ORDERS, ROOM, ROW_ROOM, VIEWS, isOneOf, ordered, pick } from "./lineup_model.js";
import type { GridRow, Member } from "./lineup_model.js";
import { HeightCheck } from "./lineup_check.js";
import { EveryAnimation } from "./lineup_every.js";
import type { Act, AnimType, CatalogData, CatalogDrawer, Character, CoverageMatrix, OpenSet } from "./state.js";
import { rowOf } from "./variation_model.js";

type Playing = { character: Character; typeId: string; direction: string };

// The choices the line-up remembers: the anim type, facing, size, order and view.
function useLineupChoices(playable: AnimType[]) {
  const [chosen, setChosen] = usePref("catalog.lineup.type", "", { scope: "global" });
  const typeId = playable.some((a) => a.id === chosen) ? chosen : (playable.find((a) => a.name === "walk") || playable[0])?.id;
  const [facing, setFacing] = usePref("catalog.lineup.facing", "right", { valid: isOneOf(FACINGS), scope: "global" });
  const [size, setSize] = usePref("catalog.lineup.size", "true", { valid: isOneOf(["true", "same"]), scope: "global" });
  const [order, setOrder] = usePref("catalog.lineup.order", "height", { valid: isOneOf(ORDERS), scope: "global" });
  const [view, setView] = usePref("catalog.lineup.view", "one", { valid: isOneOf(VIEWS), scope: "global" });
  const [role, setRole] = useState("all");
  return { typeId, setChosen, facing, setFacing, size, setSize, order, setOrder, view, setView, role, setRole };
}

type Choices = ReturnType<typeof useLineupChoices>;

// Who is shown doing what, decoded, and the zoom and scale they are drawn at.
function useLineup(data: CatalogData, matrix: CoverageMatrix, choices: Choices, zoomChosen: Parameters<typeof fitZoom>[0]) {
  const { view, typeId, facing, size } = choices;
  const members = data.characters.filter((c) => choices.role === "all" || c.role === choices.role);
  const rowFor = (c: Character) => rowOf(matrix, c.id);
  // "every animation": the anim types the cast requires or has, in the matrix's order.
  const types = matrix.anim_types.filter((a) => members.some((c) => rowFor(c)?.cells[a.id]));
  const grid: GridRow[] = view === "every"
    ? types.map((a) => ({ type: a, cells: members.map((c) => ({ character: c, cell: rowFor(c)?.cells[a.id], shows: pick(data, c, a.id, facing) })) }))
    : [];
  const one: Member[] = view === "one"
    ? members.map((c) => ({ character: c, shows: typeId ? pick(data, c, typeId, facing) : null }))
    : [];
  const shown = view === "every" ? grid.flatMap((r) => r.cells) : one;
  const anims = useAnims([...new Set(shown.flatMap((c) => (c.shows ? [c.shows.ref] : [])))]);
  const animOf = (c: Member | undefined): AnimState => (c && c.shows ? anims[c.shows.ref] : undefined);
  const zoom = fitZoom(zoomChosen, Math.max(0, ...shown.map(animOf).filter((anim): anim is Anim => !!anim).map((a) => a.height)), view === "every" ? ROW_ROOM : ROOM);
  const tallest = Math.max(1, ...shown.map((c) => standsOf(animOf(c)) || 0));
  // Same height: every one scaled to the tallest at this zoom.
  const scaleOf = (anim: AnimState) => { const stands = standsOf(anim); return size === "same" && stands ? (tallest * zoom) / stands : zoom; };
  return { members, grid, one, animOf, zoom, tallest, scaleOf };
}

type LineupTabProps = {
  data: CatalogData;
  matrix: CoverageMatrix;
  act: Act;
  open: (drawer: CatalogDrawer) => void;
  onOpenSet?: OpenSet;
};

export function LineupTab({ data, matrix, act, open, onOpenSet }: LineupTabProps): JSX.Element {
  const playback = usePlayback("catalog.lineup");
  const playable = data.anim_types.filter((a) => data.animations.some((s) => s.anim_type_id === a.id && s.character_id && playsOf(s)));
  const choices = useLineupChoices(playable);
  const roles = [...new Set(data.characters.map((c) => c.role))];
  const { dialog, assign } = useAssign(act);
  const [playing, setPlaying] = useState<Playing | null>(null);
  const lineup = useLineup(data, matrix, choices, playback.zoom);
  const { grid, animOf } = lineup;
  const play = (character: Character, typeId: string, direction: string) => setPlaying({ character, typeId, direction });
  const tools = <LineupTools choices={choices} playable={playable} />;
  const extra = <LineupExtra choices={choices} roles={roles} />;
  // The columns of "every animation" in the chosen order: by the tallest a character stands on any floor.
  const heightAcross = (entry: { character: Character }) => {
    const heights = grid.map((r) => standsOf(animOf(r.cells.find((x) => x.character.id === entry.character.id))) || 0);
    return Math.max(0, ...heights) || entry.character.standing_height;
  };

  const body = choices.view === "every"
    ? <EveryAnimation grid={grid} members={ordered(lineup.members.map((c) => ({ character: c })), choices.order, heightAcross).map((c) => c.character)}
        animOf={animOf} zoom={lineup.zoom} scaleOf={lineup.scaleOf} playback={playback} onPlay={play} open={open} tools={tools} extra={extra} />
    : <HeightCheck data={data} cast={ordered(lineup.one, choices.order, (c) => standsOf(animOf(c)))} typeId={choices.typeId} facing={choices.facing}
        size={choices.size} animOf={animOf} zoom={lineup.zoom} scaleOf={lineup.scaleOf} tallest={lineup.tallest} playback={playback} onPlay={play} act={act}
        assign={assign} tools={tools} extra={extra} />;

  return (
    <div class="cat-page cat-lineup">
      {playable.length === 0
        ? <><PageHead title={t("line-up")} hint={t("does every character stand as tall as it should, and move at the same pace")} />
          <EmptyState inline icon={IconFilm} title={t("no animation files yet")}>{t("Save one from animate, or assign one from assets or a character's reel.")}</EmptyState></>
        : body}
      {dialog}
      {playing && <SlotPlayer data={data} character={playing.character} typeId={playing.typeId} direction={playing.direction}
        act={act} open={open} onOpenSet={onOpenSet} onClose={() => setPlaying(null)} />}
    </div>
  );
}

type LineupToolsProps = { choices: Choices; playable: AnimType[] };

// The head's tools: the view, the animation (one animation), the facing and the order.
function LineupTools({ choices, playable }: LineupToolsProps): JSX.Element {
  return (
    <>
      <Segmented label={t("view")} value={choices.view} onChange={choices.setView}
        options={[["one", t("one animation")], ["every", t("every animation")]]} />
      {choices.view === "one" && <ChipGroup label={t("animation")} value={choices.typeId} onChange={choices.setChosen} className="cat-chips"
        options={playable.map((a) => ({ value: a.id, label: a.name }))} />}
      <Segmented label={t("facing")} value={choices.facing} onChange={choices.setFacing}
        options={FACINGS.map((side): Segment => [side, side])} />
      <span class="hint">{t("order")}</span>
      <Segmented label={t("order")} value={choices.order} onChange={choices.setOrder}
        options={[["height", t("by height")], ["name", t("by name")], ["role", t("by role")]]} />
    </>
  );
}

type LineupExtraProps = { choices: Choices; roles: string[] };

// The play bar's extras: the size, and the role when the cast has more than one.
function LineupExtra({ choices, roles }: LineupExtraProps): JSX.Element {
  return (
    <>
      <span class="hint">{t("size")}</span>
      <Segmented label={t("size")} value={choices.size} onChange={choices.setSize} options={[["true", t("true scale")], ["same", t("same height")]]} />
      {roles.length > 1 && <Segmented label={t("role")} value={choices.role} onChange={choices.setRole}
        options={[["all", t("all")], ...roles.map((r): Segment => [r, r])]} />}
    </>
  );
}
