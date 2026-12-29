// The sounds tab of the game export (sounds in the game export canvas 2026-12-29, A): the sounds in use
// and the recorded lines in the sheets' own table, grouped by whose they are or their dialog, each group
// a folder of the game's. What has takes and none picked is no row: the bar counts it and leads there.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { toggled } from "../../lib/collections.js";
import { t, tn } from "../../lib/i18n.js";
import { EmptyState } from "../../ui/empty.js";
import { IconAudio } from "../../ui/icons.js";
import { TableGroup } from "../../ui/table_group.js";
import { PaneBar } from "../../ui/two_pane.js";
import { Check, checkedOf } from "../../ui/toggles.js";
import { Avatar } from "../catalog_status.js";
import { noteOf } from "../game_words.js";
import type { SheetRow, SoundRow, SoundsPlan } from "./options.js";
import { HeldLine, inGameOf, ListWaits, readyLine } from "./rows.js";
import { filesText, groupCount, isLine, pickHref, playsText, soundGroups, soundName, soundState } from "./sound_model.js";
import type { SoundGroup } from "./sound_model.js";
import type { Exporting } from "./use_export.js";

const COLUMNS = 7;

// `isAlone`: the one thing to do on an empty list, else a quiet link in the bar.
type PickLinkProps = { sounds: SoundsPlan; isAlone?: boolean; onGo: () => void };

// To where takes are picked, the dialog shut: it may stand over that very place.
function PickLink({ sounds, isAlone = false, onGo }: PickLinkProps): JSX.Element | null {
  const href = pickHref(sounds);
  return href ? <a class={"btn " + (isAlone ? "tonal" : "text small")} href={href} onClick={onGo}>{t("pick in sound")} →</a> : null;
}

function SoundsBar({ sounds, onGo }: { sounds: SoundsPlan; onGo: () => void }): JSX.Element {
  const waiting = sounds.to_pick.sounds + sounds.to_pick.lines;
  return (
    <PaneBar>
      <span class="hint">{readyLine(sounds.rows)}</span>
      <span class="grow"></span>
      {waiting > 0 && <><span class="hint">{tn(waiting, "{n} with takes and none picked", "{n} with takes and none picked")}</span>
        <PickLink sounds={sounds} onGo={onGo} /></>}
    </PaneBar>
  );
}

function NoSounds({ sounds, onGo }: { sounds: SoundsPlan; onGo: () => void }): JSX.Element {
  const waiting = sounds.to_pick.sounds + sounds.to_pick.lines;
  return (
    <div class="game-list-empty">{waiting > 0
      ? <EmptyState inline icon={IconAudio} title={t("nothing is picked yet")} action={<PickLink sounds={sounds} isAlone onGo={onGo} />}>
        {tn(waiting, "{n} has takes, and none of them is in use. The game gets the takes in use.", "{n} have takes, and none of them is in use. The game gets the takes in use.")}</EmptyState>
      : <EmptyState inline icon={IconAudio} title={t("nothing to hear yet")}>{t("The game gets the sounds and the lines whose takes are in use.")}</EmptyState>}</div>
  );
}

export function SoundsTab({ exporting }: { exporting: Exporting }): JSX.Element {
  const { plan, ticks, onClose } = exporting;
  const sounds = plan?.sounds;
  if (!plan || !sounds) return <ListWaits />;
  if (sounds.rows.length === 0) return <NoSounds sounds={sounds} onGo={onClose} />;
  const held = sounds.rows.filter((row) => !row.on && row.exportable && !(row.id in ticks));
  return (
    <>
      <SoundsBar sounds={sounds} onGo={onClose} />
      <SoundTable groups={soundGroups(sounds.rows)} faces={facesOf(plan.rows)} exporting={exporting} />
      <HeldLine held={held.map((row) => ({ name: isLine(row) ? t("“{words}”", { words: soundName(row) }) : row.name, why: noteOf(row) }))} />
    </>
  );
}

type Faces = ReadonlyMap<string, string>;
// The portraits of those who have a sheet in the other list, by name; the others are their initials.
const facesOf = (rows: ReadonlyArray<SheetRow>): Faces => new Map(rows.flatMap(({ owner, portrait }) => (owner && portrait ? [[owner, portrait] as const] : [])));

type SoundTableProps = { groups: SoundGroup[]; faces: Faces; exporting: Exporting };

function SoundTable({ groups, faces, exporting }: SoundTableProps): JSX.Element {
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  return (
    <div class="game-table-wrap"><table class="game-table game-sounds" aria-label={t("sounds and lines to export")}>
      <thead><tr><th></th><th></th><th>{t("sound")}</th><th>{t("files")}</th><th>{t("plays")}</th><th>{t("in the game")}</th><th>{t("state")}</th></tr></thead>
      <tbody>{groups.map((group) => (
        <GroupRows key={group.folder} group={group} faces={faces} exporting={exporting}
          isOpen={!folded.has(group.folder)} onFold={() => setFolded(toggled(folded, group.folder))} />
      ))}</tbody>
    </table></div>
  );
}

type GroupRowsProps = { group: SoundGroup; faces: Faces; exporting: Exporting; isOpen: boolean; onFold: () => void };

function GroupRows({ group: { folder, name, rows }, faces, exporting, isOpen, onFold }: GroupRowsProps): JSX.Element {
  const { isTicked, tick } = exporting;
  return (
    <>
      <TableGroup name={name} where={folder} count={groupCount(rows, rows.filter(isTicked).length)} span={COLUMNS} open={isOpen} onFold={onFold} />
      {isOpen && rows.map((row) => (
        <SoundLine key={row.id} row={row} face={faces.get(row.owner)} isTicked={isTicked(row)} onTick={(isOn) => tick(row, isOn)} />
      ))}
    </>
  );
}

type SoundLineProps = { row: SoundRow; face: string | undefined; isTicked: boolean; onTick: (isOn: boolean) => void };

function SoundLine({ row, face, isTicked, onTick }: SoundLineProps): JSX.Element {
  const name = soundName(row);
  const { word, tone, note } = soundState(row);
  return (
    <tr>
      <td><Check ariaLabel={t("export {id}", { id: name })} checked={isTicked} disabled={!row.exportable} onChange={(event) => onTick(checkedOf(event))} /></td>
      <td>{row.owner
        ? <Avatar size="s" name={row.owner} src={face && api.library.thumbUrl(face, 64)} />
        : <span class="av s line-glyph" aria-hidden="true"><IconAudio size="md" /></span>}</td>
      {isLine(row)
        ? <td class="game-said" colSpan={2} title={name}>{name}</td>
        : <><td class="mono">{name}</td><td class="mono dim">{filesText(row)}</td></>}
      <td class="dim">{playsText(row)}</td>
      <td class="dim game-in">{inGameOf(row)}</td>
      <td><span class={"badge " + tone} title={note}>{word}</span></td>
    </tr>
  );
}
