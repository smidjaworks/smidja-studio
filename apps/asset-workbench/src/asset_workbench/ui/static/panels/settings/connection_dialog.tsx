// The dialog that adds an LLM connection or edits one (connection_list.tsx), rows of the one set
// (approved 2026-12-19): its name, the provider as a select with one hint
// (whether it needs a key, whether one is stored and whether its connection's last test passed),
// the base URL, the model, the provider's key when it needs or takes one, and a small *test* (the values
// typed, before they are kept) with its answer beside it; then *add the connection* or *save*. Picking a known
// provider fills its base URL and default model, both still editable; *custom* leaves them. A key is
// the provider's, shared by its connections, or the address's for a provider that only takes one
// (Custom); stored, it says so with replace… and remove…. Closed before it is saved, what was typed
// stays for the next time (`connectionDrafts`), the key too: in this page's memory only.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { joined, msText } from "../../lib/format.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { FormRow, FormRows } from "../../ui/form_rows.js";
import { TextField } from "../../ui/fields.js";
import { SelectBox } from "../../ui/select.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { sameUrl } from "../../state/llm.js";
import { t } from "../../lib/i18n.js";
import { createDrafts, useDraft } from "../../lib/unsaved.js";
import { Status, StoredKey } from "./controls.js";
import { failedTest, llmTestOf, useKeyField } from "./services.js";
import type { Test } from "./services.js";
import type { LlmConnection } from "./saved_lists.js";
import type { SettingsState } from "./state.js";

type ConnectionDraft = { name: string; provider: string; base_url: string; model: string; key: string };
// By the connection's id, or "new".
export const connectionDrafts = createDrafts<ConnectionDraft>();

// The draft's fields, and picking a provider: its URL and model filled, and its name while the
// name is still the last provider's (or none).
function useConnectionDraft(state: SettingsState, connection: LlmConnection | null) {
  const providers = state.settings?.providers ?? [];
  const first = providers[0];
  const { draft, set: change, forget } = useDraft(connectionDrafts, connection?.id ?? "new", connection
    ? { name: connection.name, provider: connection.provider, base_url: connection.base_url, model: connection.model, key: "" }
    : { name: first?.label ?? "", provider: first?.id ?? "local", base_url: first?.base_url ?? "", model: first?.default_model ?? "", key: "" });
  const set = (field: keyof ConnectionDraft, value: string): void => change((now) => ({ ...now, [field]: value }));
  const pick = (id: string): void => change((now) => {
    const preset = providers.find((each) => each.id === id);
    const was = providers.find((each) => each.id === now.provider);
    const name = !now.name || now.name === was?.label ? preset?.label ?? id : now.name;
    if (!preset || id === "custom") return { ...now, provider: id, name };
    return { ...now, provider: id, name, base_url: preset.base_url, model: preset.default_model || now.model };
  });
  return { draft, set, pick, providers, forget };
}

type DraftState = ReturnType<typeof useConnectionDraft>;

// Whether the server holds the key a connection of this provider at this address is asked with.
function isKeyStored(state: SettingsState, provider: Schema<"Provider">, baseUrl: string): boolean {
  if (!provider.takes_key) return !!state.settings?.keys_set?.[provider.id];
  return (state.settings?.llm_connections ?? []).some((each) => each.provider === provider.id && each.key_set && sameUrl(each.base_url, baseUrl));
}

// What the hint under the provider says: its key, and whether a connection of it was tested.
function providerWords(state: SettingsState, provider: Schema<"Provider">, baseUrl: string): string {
  const missing = provider.needs_key ? t("needs a key") : t("a key only if the address asks for one");
  const keyWord = !provider.needs_key && !provider.takes_key ? t("no key needed") : isKeyStored(state, provider, baseUrl) ? t("key stored") : missing;
  const tested = (state.settings?.llm_connections ?? []).filter((each) => each.provider === provider.id)
    .map((each) => state.settings?.llm_tested?.[each.id]).filter(Boolean);
  const testWord = !tested.length ? t("not tested") : tested.some((record) => record?.ok) ? t("works") : t("test failed");
  return `${keyWord} · ${testWord}`;
}

// The providers, one line each, and under them what the chosen one needs and how its test went.
function ProviderSelect({ state, drafted }: { state: SettingsState; drafted: DraftState }): JSX.Element {
  const chosen = drafted.providers.find((each) => each.id === drafted.draft.provider);
  return (
    <FormRow label={t("provider")} hint={chosen && <span class="set-providers">{providerWords(state, chosen, drafted.draft.base_url)}</span>}>
      <SelectBox label={t("LLM provider")} value={drafted.draft.provider}
        options={drafted.providers.map((provider) => ({ value: provider.id, label: provider.label }))}
        onChange={(e) => drafted.pick(e.currentTarget.value)} />
    </FormRow>
  );
}

type KeyProps = { state: SettingsState; provider: Schema<"Provider"> | undefined; baseUrl: string; keyField: ReturnType<typeof useKeyField> };

// The provider's key when it needs or takes one: stored (replace… or remove…), or a field sent with the save.
function ProviderKey({ state, provider, baseUrl, keyField }: KeyProps): JSX.Element | null {
  const showBanner = useBanner();
  if (!provider || !(provider.needs_key || provider.takes_key)) return null;
  const forget = (): Promise<void> => api.settings.clearKey(provider.id, baseUrl)
    .then((answer) => { showBanner.done(t("key removed")); state.connections.handBack(answer); });
  if (isKeyStored(state, provider, baseUrl) && !keyField.isReplacing) {
    return (
      <FormRow label={t("API key")}>
        <StoredKey keyState={keyField} isInDialog />
        {keyField.isForgetting && <RemoveDialog what={t("the stored {provider} key", { provider: provider.label })} kind={t("key")}
          stays={t("It is deleted from the system keyring; to use {provider} again, paste the key in once more.", { provider: provider.label })}
          onConfirm={forget} onClose={() => keyField.setForgetting(false)} />}
      </FormRow>
    );
  }
  return (
    <FormRow label={t("API key")}>
      <TextField bare type="password" label={t("API key")} value={keyField.key} placeholder={t("paste a {provider} key", { provider: provider.label })}
        onInput={(e) => keyField.setKey(e.currentTarget.value)} />
    </FormRow>
  );
}

// The values typed, tried before they are kept; an edited connection's test is kept as its own.
function useDraftTest(connection: LlmConnection | null, draft: ConnectionDraft) {
  const [test, setTest] = useState<Test>({ status: "idle" });
  const run = (): void => {
    setTest({ status: "testing" });
    const body: BodyOf<"testWriter"> = { llm_provider: draft.provider, llm_base_url: draft.base_url, llm_model: draft.model };
    if (connection) body.llm_connection = connection.id;
    if (draft.key) body.llm_api_key = draft.key;
    api.settings.test(body)
      .then((answer) => setTest(llmTestOf(answer)))
      .catch((e) => setTest(failedTest(e)));
  };
  return { test, run };
}

type TestRowProps = { tried: ReturnType<typeof useDraftTest> };

// *test* small, its answer beside it: the model and how long it took, or that it failed.
function TestRow({ tried }: TestRowProps): JSX.Element {
  const { test } = tried;
  return (
    <FormRow label={t("test")} hint={t("sends one tiny completion to this endpoint")}>
      <Status test={test} ok={joined(test.model, msText(test.ms))} testing={t("testing…")} err={t("failed")} />
      <button type="button" class="btn small tonal" aria-label={t("test connection")} title={t("sends one tiny completion to this endpoint")}
        disabled={test.status === "testing"} onClick={tried.run}>{t("test")}</button>
    </FormRow>
  );
}

type ConnectionDialogProps = { state: SettingsState; connection: LlmConnection | null };

export function ConnectionDialog({ state, connection }: ConnectionDialogProps): JSX.Element {
  const drafted = useConnectionDraft(state, connection);
  const { draft, set } = drafted;
  const keyField = useKeyField({ key: draft.key, setKey: (key) => set("key", key) });
  const tried = useDraftTest(connection, draft);
  const { busy, problem, run } = useAction({ inline: true });
  const close = (): void => state.connections.setEditing(null);
  const save = (): void => { run(() => state.connections.save({ ...draft, key: draft.key || null }), { onDone: () => { drafted.forget(); close(); } }); };
  const title = connection ? t("edit {name}", { name: connection.name }) : t("add an LLM connection");
  return (
    <Dialog label={title} size="rows" onClose={close} locked={busy}>
      <DialogHeader title={title} onClose={close} />
      <FormRows>
        <FormRow label={t("name")}><TextField bare label={t("name")} value={draft.name} onInput={(e) => set("name", e.currentTarget.value)} autoFocus /></FormRow>
        <ProviderSelect state={state} drafted={drafted} />
        <FormRow label={t("base URL")}><TextField bare label={t("base URL")} value={draft.base_url} onInput={(e) => set("base_url", e.currentTarget.value)} /></FormRow>
        <FormRow label={t("model")}><TextField bare label={t("model")} value={draft.model} onInput={(e) => set("model", e.currentTarget.value)} /></FormRow>
        <ProviderKey state={state} provider={drafted.providers.find((each) => each.id === draft.provider)} baseUrl={draft.base_url} keyField={keyField} />
        <TestRow tried={tried} />
        <DialogError error={problem || (tried.test.status === "err" ? [tried.test.error, tried.test.hint].filter(Boolean).join(" ") : null)} />
      </FormRows>
      <DialogFoot onCancel={close} commit={connection ? t("save") : t("add the connection")}
        disabled={!draft.name.trim() || !draft.base_url.trim()} busy={busy} onCommit={save} />
    </Dialog>
  );
}
