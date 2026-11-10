// The model a board's chat asks (TODO canvas 2026-11-06, M2): a chip in the compose row that
// opens the models of each provider that works and answers, grouped by provider
// (GET /llm/models lists the working ones: the settings' provider or one with a stored key,
// whose connection test in settings › LLM passed); one whose listing failed now is left out, as
// if absent. Each model says whether it calls tools or writes its calls. "the settings' model"
// is the first row; the last asks the providers again. The choice is kept with the board's
// chat (PUT …/chat/model). With nothing to choose between (one model in all) the chip is not
// drawn, and the row reads as before; with no provider tested it says so, in one row that
// cannot be picked.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { SelectBox } from "../../ui/select.js";

type Models = Schema<"LlmModels">;
type ChatModel = Schema<"BoardChatModel">;

const REFRESH = "\u0001refresh";
const NONE = "\u0001none";
const SEP = "\u0000";

export const valueOfModel = (model: ChatModel | null | undefined): string => (model ? model.provider + SEP + model.id : "");

function modelOfValue(value: string): ChatModel | null {
  const [provider, id] = value.split(SEP);
  return provider && id ? { provider, id } : null;
}

// Every provider's models, read when the compose row first shows; asked again on request. A read
// that fails says so (`failed`) rather than looking like no model to choose; one that answers after
// the row is gone is dropped.
export function useChatModels(): { models: Models | null; failed: boolean; refresh: () => void } {
  const [models, setModels] = useState<Models | null>(null);
  const [failed, setFailed] = useState(false);
  const isLive = useRef(true);
  useEffect(() => () => { isLive.current = false; }, []);
  const read = (refresh: boolean): void => {
    api.llmModels(refresh).then(
      (answer) => { if (isLive.current) { setModels(answer); setFailed(false); } },
      () => { if (isLive.current) setFailed(true); },
    );
  };
  useEffect(() => read(false), []);
  return { models, failed, refresh: () => read(true) };
}

// The chip's rows when the models could not be read: that, and ask again.
const failedChoices = (): Choice[] => [
  { value: NONE, label: t("the models could not be read"), disabled: true },
  { value: REFRESH, label: t("ask the providers again"), action: true },
];

const toolsWord = (tools: string): string =>
  tools === "yes" ? t("calls tools") : tools === "no" ? t("writes its calls") : "";

// The providers that answered: configured (the server lists only those) and listed just now.
const working = (models: Models): Models["providers"] => models.providers.filter((provider) => !provider.problem);

// The rows: the settings' model, each working provider's models, then ask again.
export function modelChoices(models: Models, chosen: ChatModel | null): Choice[] {
  const current = models.current;
  const rows: Choice[] = [{ value: "", label: current.id || t("the settings' model"), detail: t("the settings' model") }];
  for (const provider of working(models)) {
    for (const model of provider.models) {
      rows.push({ value: valueOfModel({ provider: provider.id, id: model.id }), label: model.label || model.id, detail: toolsWord(model.tools), group: provider.label });
    }
  }
  if (!working(models).length) rows.push({ value: NONE, label: t("test a provider in settings › LLM to choose its models"), disabled: true });
  const isListed = working(models).some((provider) => provider.id === chosen?.provider && provider.models.some((model) => model.id === chosen.id));
  if (chosen && !isListed) {
    rows.push({ value: valueOfModel(chosen), label: chosen.id, detail: t("chosen, not listed now"), group: chosen.provider });
  }
  rows.push({ value: REFRESH, label: t("ask the providers again"), action: true });
  return rows;
}

// Whether there is a model to choose other than the one the chat asks, or no provider to choose
// from at all (the chip then says what to do).
const hasChoice = (models: Models, chosen: ChatModel | null): boolean =>
  !!chosen || !working(models).length || working(models).reduce((count, provider) => count + provider.models.length, 0) > 1;

type ChatModelChipProps = { chosen: ChatModel | null; disabled: boolean; onChoose: (model: ChatModel | null) => void };

export function ChatModelChip({ chosen, disabled, onChoose }: ChatModelChipProps): JSX.Element | null {
  const { models, failed, refresh } = useChatModels();
  if (!failed && (!models || !hasChoice(models, chosen))) return null;
  const handleChange = (event: { currentTarget: { value: string } }): void => {
    const value = event.currentTarget.value;
    if (value === NONE) return;
    if (value === REFRESH) refresh();
    else onChoose(modelOfValue(value));
  };
  const options = failed || !models ? failedChoices() : modelChoices(models, chosen);
  return (
    <SelectBox variant="chip" label={t("the model this chat asks")} value={failed ? NONE : valueOfModel(chosen)}
      options={options} onChange={handleChange} disabled={disabled} searchable />
  );
}
