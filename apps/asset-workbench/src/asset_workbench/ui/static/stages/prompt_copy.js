"use strict";

// The prompts step's "copy to tab" (prompts.js): its kept prompts copied to another generate tab,
// or to a new one.

import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton } from "../ui/menus.js";
import { IconChevronDown } from "../ui/icons.js";
import { PipelineIcon } from "../shared/pipeline_kind.js";
import { tabNames } from "./generate_tabs.js";

// What a pipeline of each kind wants of a prompt copied to it, beside the tab's name.
const WANTS = { image: "", video: "needs a start picture each", audio: "needs lyrics" };

// "copy to tab ▾" (canvas 2026-10-24, D): this tab's kept prompts go after another tab's own,
// or start a new tab, which opens on its pipeline step. The prompts stay here too.
export function CopyToTab({ tabs, workflows, prompts, onDone }) {
  const showBanner = useBanner();
  const names = tabNames(tabs.tabs, workflows);
  const others = tabs.tabs.filter((t) => t.id !== tabs.active);
  const n = prompts.length;
  const items = [
    ...others.map((t) => ({
      id: t.id, label: names[t.id].name, desc: WANTS[names[t.id].kind] || plural(t.prompts, "prompt"),
      icon: names[t.id].kind && html`<span class=${"k-icon k-" + names[t.id].kind}><${PipelineIcon} type=${names[t.id].kind} size="sm" /></span>`,
    })),
    ...(others.length ? ["divider"] : []),
    { id: "new", label: "a new tab with these prompts…", desc: "choose its pipeline next" },
  ];
  const copy = (prompts) => prompts.map(({ prompt, label, axes, lyrics, source }) => ({ prompt, label, axes, lyrics, source }));
  const pick = (id) => {
    if (id === "new") {
      api.generate.newTab("blank", { prompts: copy(prompts) }).then((d) => onDone(d, "pipeline")).catch((e) => showBanner.error(e));
      return;
    }
    api.generate.copyPrompts(id, copy(prompts))
      .then((d) => { onDone(d); showBanner.done(`copied ${plural(n, "prompt")} to ${names[id].name}`); })
      .catch((e) => showBanner.error(e));
  };
  return html`<${MenuButton} title=${`copy ${n < 1 ? "the" : "these " + n} prompts to another tab`} disabled=${n === 0}
    label=${html`copy to tab <${IconChevronDown} size="sm" />`} items=${items} onPick=${pick} />`;
}
