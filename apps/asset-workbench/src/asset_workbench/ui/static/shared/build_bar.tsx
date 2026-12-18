// A frame set from the selected pictures, in the bar (dialog review 2026-12-17, *a frame set from
// selected pictures*): the selection bar asks for the set's name and where to go next, and builds.
// The frames arrive in the order the pictures were selected, which the numbers on their tiles say;
// selecting another adds it at the end. What the bar leaves out (another order, the check that
// they match, the frames listed) is in the dialog, *other ways…* (handoff.tsx). A taken name is
// asked about only when it is taken: the chips stand in the bar until it is free again.

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { t, tn, tw } from "../lib/i18n.js";
import { useAction } from "../ui/action.js";
import { TextField } from "../ui/fields.js";
import { Segmented } from "../ui/toggles.js";
import { AskFrame } from "./ask_bar.js";
import type { EditPicture } from "./edit_modes.js";
import { THEN } from "./handoff_model.js";
import { TakenChips, TakenHint, freeName, useSetName } from "./replace_set.js";

type Built = Answer<"buildFrameSet">;

// `renders`: the render ids, in the order the frames arrive; `pictures`: the same, as the bar draws them.
type BuildBarProps = {
  renders: string[]; pictures: EditPicture[]; onBack: () => void; onBuilt: (result: Built, then: string) => void; onOtherWays: () => void;
};

function useBuildBar(renders: string[], onBuilt: BuildBarProps["onBuilt"]) {
  const setName = useSetName({ suggest: (taken) => freeName("frames", taken) });
  const [then, setThen] = usePref("handoff.then", "pick", { valid: (id: unknown) => THEN.some((one) => one.id === id) });
  const action = useAction();
  const build = () => action.run(() => api.build.make({ render_ids: renders, name: setName.clean, order: "given", mode: setName.sent }),
    { onDone: (result: Built) => onBuilt(result, then) });
  const isBlocked = action.busy || !setName.clean || setName.needsChoice || renders.length === 0;
  return { setName, then, setThen, build, isBlocked, isBusy: action.busy };
}

export function BuildBar({ renders, pictures, onBack, onBuilt, onOtherWays }: BuildBarProps): JSX.Element {
  const { setName, then, setThen, build, isBlocked, isBusy } = useBuildBar(renders, onBuilt);
  const steps = THEN.map((one) => ({ value: one.id, label: tw(one.step), title: tw(one.title) }));
  return (
    <AskFrame pictures={pictures} onBack={onBack} label={t("a frame set from the selection")}>
      <span class="ask-what">{tn(renders.length, "a frame set from {n} picture", "a frame set from {n} pictures")}</span>
      <TextField bare className="select text ask-field" label={t("frame set name")} placeholder={t("frame set name")} value={setName.name}
        maxLength={64} autoFocus onInput={(event) => setName.type(event.currentTarget.value)} onEnter={() => { if (!isBlocked) build(); }} />
      <TakenHint set={setName} />
      {setName.isTaken && <TakenChips set={setName} />}
      <span class="grow"></span>
      <Segmented label={t("then open")} value={then} options={steps} onChange={setThen} />
      <button type="button" class="btn text" onClick={onOtherWays}>{t("other ways…")}</button>
      <button type="button" class="btn filled" disabled={isBlocked} onClick={build}>{isBusy ? t("building…") : t("build the set")}</button>
    </AskFrame>
  );
}
