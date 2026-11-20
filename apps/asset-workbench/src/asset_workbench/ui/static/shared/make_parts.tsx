// The parts of "add to the catalog…" (make_dialog.tsx): the kinds' side list and the kind's head,
// the portrait beside the name and the kind's own fields, the look with describe, the pictures,
// and the likeness check of a character's renders.

import type { JSX } from "preact";
import { t, tn, tw, w } from "../lib/i18n.js";
import { useComfyDown } from "../state/comfy.js";
import { ComfyNotice } from "./comfy_status.js";
import { Check, Segmented } from "../ui/toggles.js";
import { Tabs } from "../ui/tabs.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextArea, TextField } from "../ui/fields.js";
import { IconBox, IconImage, IconSearch, IconUser, IconX } from "../ui/icons.js";
import { PRIORITIES, ROLES } from "./catalog_status.js";
import { CHECK_MIN, MatchSummary } from "./handoff_match.js";
import type { MatchCheck } from "./handoff_match.js";
import { DescribePipelineSelect } from "./describe_pick.js";
import { ImageTile } from "./imagetile.js";
import { libraryRef, renderRef } from "./thumb.js";
import { Thumb } from "./thumb.js";
import type { KindGroup, MakePicture } from "./make_model.js";
import type { MakeState } from "./make_dialog.js";

type KindChoice = MakeState["kind"];

const GROUPS: Record<KindGroup, { head: string; about: string; icon: typeof IconUser }> = {
  character: { head: w("character"), about: w("a character · its pictures, one the portrait"), icon: IconUser },
  asset: { head: w("asset"), about: w("an asset · one picture, its source"), icon: IconBox },
  background: { head: w("background"), about: w("a background · one picture, its source"), icon: IconImage },
};

// A picture drawn by its ref, or a board picture by its `src`.
const PictureThumb = ({ picture, w: width, alt, lazy }: { picture: MakePicture; w?: number; alt: string; lazy?: boolean }): JSX.Element => (
  <Thumb item={picture.src ? null : (picture.kind === "library" ? libraryRef : renderRef)(picture.ref, picture.media)}
    src={picture.src || null} w={width} alt={alt} lazy={lazy} />
);

// The kinds as a side list under a search: Enter takes the first shown, Esc clears the search.
export function KindNav({ kind }: { kind: KindChoice }): JSX.Element {
  const { kinds, picked, choose, suggested, query, setQuery } = kind;
  const needle = query.trim().toLowerCase();
  const shown = kinds.filter((one) => !needle || one.name.toLowerCase().includes(needle));
  const nav = (Object.keys(GROUPS) as KindGroup[]).flatMap((group) => {
    const mine = shown.filter((one) => one.group === group);
    const Icon = GROUPS[group].icon;
    return mine.length ? [tw(GROUPS[group].head), ...mine.map((one) => [one.id, <span class="set-nav-it" style={one.depth ? `padding-left: ${one.depth * 14}px` : ""}>
      <Icon size="md" /><span class="set-nav-name">{one.name}</span>
      {one.id === suggested && <span class="set-nav-dot testing" title={t("what describe says it is")}></span>}
    </span>] as const)] : [];
  });
  const handleSearchKey = (event: KeyboardEvent) => {
    if (event.key === "Enter" && shown.length) { event.preventDefault(); choose(shown[0].id); }
    else if (event.key === "Escape" && query) { event.preventDefault(); event.stopPropagation(); setQuery(""); }
  };
  return (
    <nav class="settings-nav" aria-label={t("what it is")}>
      <label class="settings-search">
        <IconSearch size="sm" />
        <TextField bare className="" type="search" label={t("search kinds")} placeholder={t("search kinds")}
          value={query} onInput={(event) => setQuery(event.currentTarget.value)} onKeyDown={handleSearchKey} />
      </label>
      <Tabs vertical label={t("what it is")} value={picked.id} onChange={choose} tabs={nav} />
    </nav>
  );
}

// The kind's name and what it makes, marked when it is what describe said.
export function KindHead({ kind }: { kind: KindChoice }): JSX.Element {
  const { group, picked, suggested } = kind;
  const Icon = GROUPS[group].icon;
  return (
    <div class="set-head">
      <span class="set-head-icon" aria-hidden="true"><Icon size="lg" /></span>
      <span class="set-head-words"><h3>{picked.name}</h3>
        <span>{tw(GROUPS[group].about)}{picked.id === suggested ? <> · <span class="make-said">{t("what describe says it is")}</span></> : ""}</span></span>
    </div>
  );
}

// A background's area, or a new one named here.
function AreaRow({ make }: { make: MakeState }): JSX.Element {
  const { fields, catalog, isNewArea } = make;
  return (
    <div class="make-row">
      <label class="handoff-field grow"><span class="field-cap">{t("area")}</span>
        <SelectBox label={t("area")} value={fields.area} onChange={(event) => fields.setArea(event.currentTarget.value)}
          options={[...(catalog?.areas || []).map((area) => [area.id, area.name] as [string, string]), ["new", t("a new area…")]]} /></label>
      {isNewArea && <label class="handoff-field grow"><span class="field-cap">{t("new area")}</span>
        <TextField bare label={t("new area")} value={fields.areaName} maxLength={64} placeholder={t("Castle")}
          onInput={(event) => fields.setAreaName(event.currentTarget.value)} /></label>}
    </div>
  );
}

// An asset's or a background's size and priority, and whether a background tiles.
function SizeRow({ make }: { make: MakeState }): JSX.Element {
  const { fields, kind } = make;
  return (
    <div class="make-row">
      <NumberField label={t("width")} value={fields.size.w} min={1} unit="px" stepper={false} onInput={(event) => fields.setSize((size) => ({ ...size, w: event.currentTarget.value }))} />
      <NumberField label={t("height")} value={fields.size.h} min={1} unit="px" stepper={false} onInput={(event) => fields.setSize((size) => ({ ...size, h: event.currentTarget.value }))} />
      <div class="handoff-field"><span class="field-cap">{t("priority")}</span>
        <Segmented label={t("priority")} value={fields.priority} onChange={fields.setPriority} options={PRIORITIES.map((priority: { id: string; label: string }) => [priority.id, tw(priority.label)] as [string, string])} /></div>
      {kind.group === "background" && <Check label={t("tiles")} checked={fields.isTileable} onChange={() => fields.setTileable((isTileable) => !isTileable)} />}
    </div>
  );
}

// The portrait (or source) beside the name and the kind's own fields.
export function MakeTop({ make }: { make: MakeState }): JSX.Element {
  const { kind, fields, pictured } = make;
  const { group } = kind;
  const isOne = group !== "character";
  return (
    <div class="mc-top">
      <div class="handoff-field mc-portrait"><span class="field-cap">{isOne ? t("picture") : t("portrait")}</span>
        <PictureThumb picture={pictured.portraitOf} w={320} alt={t("the portrait")} lazy={false} />
      </div>
      <div class="handoff-main grow">
        <label class="handoff-field"><span class="field-cap">{t("name")}</span>
          <TextField bare label={t("name")} value={fields.name} maxLength={64} autoFocus
            placeholder={group === "character" ? t("Fox Girl") : group === "asset" ? t("Lantern") : t("Castle wall")}
            onInput={(event) => fields.setName(event.currentTarget.value)} /></label>
        {group === "character" && <div class="handoff-field"><span class="field-cap">{t("role")}</span>
          <Segmented wide label={t("role")} value={fields.role} onChange={fields.setRole} options={ROLES.map((role: string) => [role, tw(role)] as [string, string])} /></div>}
        {group === "background" && <AreaRow make={make} />}
        {isOne && <SizeRow make={make} />}
      </div>
    </div>
  );
}

// The look (a character's) or the notes, and describe to read them from the portrait.
export function LookField({ make }: { make: MakeState }): JSX.Element {
  const { kind, fields, match, isDescribing, busy, catalog } = make;
  const isCharacter = kind.group === "character";
  const isComfyDown = useComfyDown(); // describing runs a pipeline: off while ComfyUI is down, the notice says why
  return (
    <div class="handoff-field"><span class="field-cap">{isCharacter ? t("look") : t("notes")}</span>
      <TextArea bare className="notes-box" rows={3} label={isCharacter ? t("look description") : t("notes")} value={fields.words}
        placeholder={isCharacter ? t("what it looks like, for the prompts that will draw it") : t("what it is, where the game uses it")}
        onInput={(event) => fields.setWords(event.currentTarget.value)} />
      <div class="handoff-choices">
        <button type="button" class="btn tonal small" disabled={isDescribing || busy || match.pick.none || !catalog || isComfyDown}
          title={match.pick.none ? t("no describe pipeline is set up; add one in settings") : t("read it from the portrait, and what it is")}
          onClick={make.describe}>{isDescribing ? t("describing…") : t("describe from the portrait")}</button>
        <DescribePipelineSelect pick={match.pick} disabled={isDescribing || match.running} />
      </div>
      <ComfyNotice compact what={t("describing")} />
    </div>
  );
}

// The pictures: a click makes one the portrait (or the source), × leaves one out, an odd one is marked.
export function PicturesField({ make }: { make: MakeState }): JSX.Element {
  const { kind, pictured, match, showsMatch } = make;
  const { chosen, portraitOf } = pictured;
  const isOne = kind.group !== "character";
  return (
    <div class="handoff-field"><span class="field-cap">{isOne ? t("pictures · click one to make it the source") : t("references · click one to make it the portrait")}</span>
      <ul class="mc-refs">
        {chosen.map((picture) => {
          const odd = showsMatch && match.oddOf(picture.ref);
          return (
            <li key={picture.id} class={(picture.id === portraitOf.id ? "portrait" : "") + (odd ? " odd" : "")}>
              <ImageTile pick mini className="mc-thumb" on={picture.id === portraitOf.id} title={odd ? odd.reason : isOne ? t("make it the source") : t("make it the portrait")}
                thumb={<PictureThumb picture={picture} alt={picture.name || ""} />}
                onClick={() => pictured.setPortrait(picture.id)} />
              {chosen.length > 1 && <button type="button" class="icon-btn mc-leave" aria-label={t("leave this one out")}
                title={t("leave it out")} onClick={() => pictured.leave(picture.id)}><IconX size="xs" /></button>}
              {odd && <span class="lk-differs" title={odd.reason}>{t("differs")}</span>}
            </li>
          );
        })}
      </ul>
      {isOne && chosen.length > 1 && <span class="hint">{tn(chosen.length - 1, "the other picture is left out", "the other {n} pictures are left out")}</span>}
    </div>
  );
}

// "Do they match", for a character made from renders only.
export function MatchField({ match, count }: { match: MatchCheck; count: number }): JSX.Element {
  return (
    <div class="handoff-field lk-check" role="region" aria-label={t("do they match")}>
      <span class="field-cap">{t("do they match")}</span>
      <div class="handoff-choices">
        <button type="button" class="btn tonal small" disabled={match.running || !!match.why} title={match.why}
          onClick={match.run}>{match.result ? t("check again") : t("check they match")}</button>
        {match.running && <><span class="hint">{match.progress || t("describing the images…")}</span>
          <button type="button" class="btn text small" onClick={match.stop}>{t("stop")}</button></>}
        {!match.running && !match.result && <span class="hint">{count < CHECK_MIN
          ? t("needs at least {n} images", { n: CHECK_MIN }) : match.why || t("says whether they all show the same character")}</span>}
      </div>
      {match.result && !match.running && <MatchSummary result={match.result} />}
    </div>
  );
}
