// What an action that asks the model says while no model is known to be ready (state/llm.tsx):
// the ServiceNotice ComfyNotice is for ComfyUI (shared/comfy_status.tsx), with a button that opens
// settings › LLM, where the provider, its key and its test are. Nothing while the model's last
// test passed. A provider with no key ("key") or whose test failed ("down") is an alert; one
// never tested ("untested") is only said, a status, since it may well answer.

import type { JSX } from "preact";
import { ServiceNotice } from "../ui/service_notice.js";
import type { NoticeState } from "../ui/service_notice.js";
import { useModelReady } from "../state/llm.js";
import type { ModelReady } from "../state/llm.js";
import { openSettings } from "../lib/settings_link.js";
import { t } from "../lib/i18n.js";

function sentence({ why, provider }: ModelReady, what: string): string {
  if (why === "no_key") return t("{provider} needs an API key and none is stored, so {what} will fail. Store one in settings.", { provider, what });
  if (why === "failed") return t("{provider} did not answer when it was last tested, so {what} may fail. Test it again in settings.", { provider, what });
  return t("The model ({provider}) has not been tested yet, so {what} may fail. Test it in settings.", { provider, what });
}

const stateOf = (why: ModelReady["why"]): NoticeState => (why === "no_key" ? "key" : why === "failed" ? "down" : "untested");

type ModelNoticeProps = { what?: string };

// `what` is what would fail, as ComfyNotice's: "writing steps", "checking likeness".
export function ModelNotice({ what = t("asking the model") }: ModelNoticeProps): JSX.Element | null {
  const ready = useModelReady();
  if (ready.ok === true || !ready.why) return null;
  return <ServiceNotice state={stateOf(ready.why)} className="model"
    actions={<button type="button" class="btn tonal small" onClick={() => openSettings("llm")}>{t("settings › LLM…")}</button>}>
    {sentence(ready, what)}
  </ServiceNotice>;
}
