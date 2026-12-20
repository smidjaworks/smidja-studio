// "Add to the catalog…" (catalog canvas 2026-10-28, C4): pictures chosen in the gallery, the library
// or on the board become a character, an asset of a type or a background. One dialog laid out as
// settings is: the kinds in a side list on the left (a search at its top, a head per group), the
// kind's form beside it, the pictures in it as make character had them. Describe reads the portrait
// and says which kind it looks like; the list marks that kind and moves to it until one is picked by
// hand. A character links every picture (one the portrait, the rest its references); an asset or a
// background links one, its source, so the others are left. Renders and board pictures are kept in
// the library first (one already kept there is reused), so what is made outlives them.
//
// What it works out is make_model.ts's; the form's parts are make_parts.tsx's.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { tabPanel, usePanelId } from "../ui/tabs.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAnswer } from "../lib/hooks.js";
import { useProgress } from "../state/progress.js";
import { MatchField, useMatchCheck } from "./handoff_match.js";
import { describeBody, describedText, kindsOf, picturesBody, readKind, sizeBody } from "./make_model.js";
import type { KindGroup, MakePicture } from "./make_model.js";
import { KindNav, KindHead, LookField, MakeTop, PicturesField } from "./make_parts.js";

export { fromLibrary, fromRenders, readKind } from "./make_model.js";
export type { MakePicture } from "./make_model.js";

// The kind chosen in the side list, the one describe suggested, and the search over the list. While
// the catalog is read only a character is offered, and the list says the rest are on their way.
function useKindChoice(catalog: Answer<"getCatalog"> | null, isLoading: boolean, firstKind: string) {
  const [kind, setKind] = useState(firstKind);
  const [isByHand, setByHand] = useState(false);
  const [suggested, setSuggested] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const kinds = isLoading ? kindsOf(null).slice(0, 1) : kindsOf(catalog);
  const picked = kinds.find((one) => one.id === kind) || kinds[0];
  const choose = (id: string) => { setKind(id); setByHand(true); };
  // Describe moves the list to the kind it named, until one is picked by hand.
  const suggest = (id: string | null) => { setSuggested(id); if (id && !isByHand) setKind(id); };
  return { kinds, picked, group: picked.group, choose, suggested, suggest, query, setQuery, isLoading };
}

// The pictures still in, and the one that is the portrait (an asset's or a background's source).
function useChosenPictures(pictures: MakePicture[]) {
  const [chosen, setChosen] = useState(pictures);
  const [portrait, setPortrait] = useState(pictures[0].id);
  const leave = (id: string) => {
    const rest = chosen.filter((picture) => picture.id !== id);
    setChosen(rest);
    if (id === portrait) setPortrait(rest[0].id);
  };
  return { chosen, setPortrait, leave, portraitOf: chosen.find((picture) => picture.id === portrait) || chosen[0] };
}

// The words of the form: the name, a character's role, the look or notes, an asset's size and
// priority, a background's area and whether it tiles.
function useMakeFields(firstName: string, firstWords: string) {
  const [name, setName] = useState(firstName);
  const [role, setRole] = useState("other");
  const [words, setWords] = useState(firstWords);
  const [size, setSize] = useState({ w: "", h: "" });
  const [priority, setPriority] = useState("must");
  const [area, setArea] = useState("");
  const [areaName, setAreaName] = useState("");
  const [isTileable, setTileable] = useState(false);
  return { name, setName, role, setRole, words, setWords, size, setSize, priority, setPriority, area, setArea, areaName, setAreaName, isTileable, setTileable };
}

type UseDescribeOptions = { portrait: MakePicture; kind: ReturnType<typeof useKindChoice>; workflow: string | null; onLook: (look: string) => void };

// Describe the portrait: its look into the words, and the kind it named into the side list.
function useDescribe({ portrait, kind, workflow, onLook }: UseDescribeOptions) {
  const showBanner = useBanner();
  const track = useProgress();
  const [isDescribing, setDescribing] = useState(false);
  const describe = () => {
    setDescribing(true);
    const body = describeBody(portrait, kind.kinds, workflow || null);
    track(t("describing the portrait"), (progressId) => api.describe.run(body, progressId), { stage: "describe-character" })
      .then((answer) => {
        if ("cancelled" in answer && answer.cancelled) return;
        const read = readKind(describedText(answer as { items?: { text?: string }[]; raw?: unknown }), kind.kinds);
        onLook(read.look);
        kind.suggest(read.kind);
      })
      .catch((error: Error & { cancelled?: boolean }) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => setDescribing(false));
  };
  return { isDescribing, describe };
}

type MakeDialogProps = {
  pictures: MakePicture[];
  kind?: string;
  name?: string;
  words?: string;
  extra?: { character?: Record<string, unknown> } | null;
  onClose: () => void;
  onMade: (made: { kind: KindGroup; id: string; name: string }) => void;
};

// Everything the dialog holds, and the make.
function useMakeDialog({ pictures, kind: firstKind = "character", name: firstName = "", words: firstWords = "", extra = null, onMade }: MakeDialogProps) {
  const showBanner = useBanner();
  const read = useAnswer(() => api.catalog.read(), [], { onError: (error) => showBanner.error(error) });
  const catalog = read.answer;
  const kind = useKindChoice(catalog, read.loading, firstKind);
  const pictured = useChosenPictures(pictures);
  const fields = useMakeFields(firstName, firstWords);
  useEffect(() => { if (catalog) fields.setArea(catalog.areas[0]?.id || "new"); }, [catalog]);
  const action = useAction({ inline: true });
  const renders = pictured.chosen.filter((picture) => picture.kind === "render");
  const isAllRenders = renders.length === pictured.chosen.length;
  const match = useMatchCheck(isAllRenders ? renders.map((picture) => picture.ref) : []);
  const describing = useDescribe({ portrait: pictured.portraitOf, kind, workflow: match.pick.workflow, onLook: fields.setWords });
  const cleanName = fields.name.trim();
  const isNewArea = kind.group === "background" && fields.area === "new";
  const why = !cleanName ? t("name it first") : isNewArea && !fields.areaName.trim() ? t("name the new area") : "";
  const submit = () => {
    const pics = picturesBody(pictured.chosen, pictured.portraitOf);
    const made = (saved: { id: string }) => onMade({ kind: kind.group, id: saved.id, name: cleanName });
    if (kind.group === "character") {
      const body = { name: cleanName, role: fields.role, description: fields.words.trim(), ...pics, ...(extra?.character || {}) };
      return action.run(() => api.catalog.characters.fromImages(body as BodyOf<"characterFromImages">), { onDone: made });
    }
    const common = { name: cleanName, priority: fields.priority as "must", notes: fields.words.trim(), ...sizeBody(fields.size), ...pics };
    if (kind.group === "asset") return action.run(() => api.catalog.assets.fromImages({ ...common, type_id: kind.picked.typeId }), { onDone: made });
    return action.run(() => api.catalog.backgrounds.fromImages({ ...common, type: kind.picked.layer as BodyOf<"backgroundFromImages">["type"],
      tileable: fields.isTileable, ...(isNewArea ? { area_name: fields.areaName.trim() } : { area_id: fields.area }) }), { onDone: made });
  };
  return { catalog, kind, pictured, fields, ...action, match, ...describing, isNewArea, why, submit, showsMatch: kind.group === "character" && isAllRenders };
}

export type MakeState = ReturnType<typeof useMakeDialog>;

// `pictures` (make_model.ts), `kind` the one picked first, `name` and `words` what the name and the
// look start with (the board's group and notes), `extra.character` more of a character's body (the
// board it is made on); `onMade({kind, id, name})`.
export function MakeDialog(props: MakeDialogProps): JSX.Element {
  const { onClose } = props;
  const make = useMakeDialog(props);
  const panel = usePanelId();
  const { kind, pictured, busy, problem, why, catalog } = make;
  const yes = kind.group === "character" ? t("make character") : t("add {kind}", { kind: kind.picked.name.toLowerCase() });
  return (
    <Dialog size="medium" label={t("add to the catalog")} className="settings make-dialog" locked={busy} onClose={onClose}>
      <DialogHeader title={tn(pictured.chosen.length, "add to the catalog from {n} image", "add to the catalog from {n} images")} onClose={onClose} />
      <div class="settings-main">
        <KindNav kind={kind} panel={panel} />
        <div class="settings-page make-page" {...tabPanel(panel, kind.picked.id)}>
          <KindHead kind={kind} />
          <MakeTop make={make} />
          <LookField make={make} />
          <PicturesField make={make} />
          {make.showsMatch && <MatchField match={make.match} hint={t("says whether they all show the same character")} />}
          <DialogError error={problem} />
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{pictured.chosen.some((picture) => picture.kind !== "library") ? t("The pictures are kept in assets; what is made links to them.") : t("What is made links to these kept pictures.")}</span>
        <button type="button" class="btn text" disabled={busy} onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={busy || make.isDescribing || !!why || !catalog} aria-busy={busy} title={why} onClick={make.submit}>{busy ? t("adding…") : yes}</button>
      </div>
    </Dialog>
  );
}
