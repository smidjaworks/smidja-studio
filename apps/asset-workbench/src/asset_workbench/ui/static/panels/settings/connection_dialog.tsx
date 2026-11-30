// The dialog that adds an LLM connection or edits one (connection_list.tsx): its name, the
// providers as cards (each saying whether it needs a key, whether one is stored and whether its
// connection's last test passed), the base URL, the model, and the provider's key, then *test*
// (the values typed, before they are kept) and *add the connection* or *save*. Picking a known
// provider fills its base URL and default model, both still editable; *custom* leaves them. A key is
// the provider's, shared by its connections: stored, it says so with replace… and remove….

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { TextField } from "../../ui/fields.js";
import { OptionCards } from "../../ui/options.js";
import { useAction } from "../../ui/action.js";
import { useBanner } from "../../ui/banner.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { errorText, t } from "../../lib/i18n.js";
import { Status } from "./controls.js";
import { useKeyField } from "./services.js";
import type { Test } from "./services.js";
import type { LlmConnection } from "./saved_lists.js";
import type { SettingsState } from "./state.js";

type Draft = { name: string; provider: string; base_url: string; model: string };

// The draft's fields, and picking a provider: its URL and model filled, and its name while the
// name is still the last provider's (or none).
function useDraft(state: SettingsState, connection: LlmConnection | null) {
  const providers = state.settings?.providers ?? [];
  const first = providers[0];
  const [draft, setDraft] = useState<Draft>(connection
    ? { name: connection.name, provider: connection.provider, base_url: connection.base_url, model: connection.model }
    : { name: first?.label ?? "", provider: first?.id ?? "local", base_url: first?.base_url ?? "", model: first?.default_model ?? "" });
  const set = (field: keyof Draft, value: string): void => setDraft((now) => ({ ...now, [field]: value }));
  const pick = (id: string): void => setDraft((now) => {
    const preset = providers.find((each) => each.id === id);
    const was = providers.find((each) => each.id === now.provider);
    const name = !now.name || now.name === was?.label ? preset?.label ?? id : now.name;
    if (!preset || id === "custom") return { ...now, provider: id, name };
    return { ...now, provider: id, name, base_url: preset.base_url, model: preset.default_model || now.model };
  });
  return { draft, set, pick, providers };
}

type DraftState = ReturnType<typeof useDraft>;

// What a provider's card says: its key, and whether a connection of it was tested.
function cardWords(state: SettingsState, provider: Schema<"Provider">): string {
  const keyWord = !provider.needs_key ? t("no key needed") : state.settings?.keys_set?.[provider.id] ? t("key stored") : t("needs a key");
  const tested = (state.settings?.llm_connections ?? []).filter((each) => each.provider === provider.id)
    .map((each) => state.settings?.llm_tested?.[each.id]).filter(Boolean);
  const testWord = !tested.length ? t("not tested") : tested.some((record) => record?.ok) ? t("works") : t("test failed");
  return `${keyWord} · ${testWord}`;
}

function ProviderCards({ state, drafted }: { state: SettingsState; drafted: DraftState }): JSX.Element {
  return <OptionCards label={t("LLM provider")} columns={3} className="set-providers" value={drafted.draft.provider}
    options={drafted.providers.map((provider) => ({ id: provider.id, title: provider.label, body: cardWords(state, provider) }))}
    onChange={drafted.pick} />;
}

type KeyProps = { state: SettingsState; provider: Schema<"Provider"> | undefined; keyField: ReturnType<typeof useKeyField> };

// The provider's key: none needed, stored (replace… or remove…), or a field sent with the save.
function ProviderKey({ state, provider, keyField }: KeyProps): JSX.Element {
  const showBanner = useBanner();
  if (!provider?.needs_key) return <span class="hint">{t("{provider} needs no key", { provider: provider?.label ?? "" })}</span>;
  const forget = (): Promise<void> => api.settings.clearKey(provider.id)
    .then((answer) => { showBanner.done(t("key removed")); state.connections.handBack(answer); });
  if (state.settings?.keys_set?.[provider.id] && !keyField.isReplacing) {
    return (
      <span class="set-key-stored">
        <span class="set-stored">{t("stored")}</span>
        <button type="button" class="btn small tonal" onClick={() => keyField.setReplacing(true)}>{t("replace…")}</button>
        <button type="button" class="btn small text danger" onClick={() => keyField.setForgetting(true)}>{t("remove…")}</button>
        {keyField.isForgetting && <RemoveDialog what={t("the stored {provider} key", { provider: provider.label })} kind={t("key")}
          stays={t("It is deleted from the system keyring; to use {provider} again, paste the key in once more.", { provider: provider.label })}
          onConfirm={forget} onClose={() => keyField.setForgetting(false)} />}
      </span>
    );
  }
  return <TextField type="password" label={t("API key")} value={keyField.key} placeholder={t("paste a {provider} key", { provider: provider.label })}
    onInput={(e) => keyField.setKey(e.currentTarget.value)} />;
}

// The values typed, tried before they are kept; an edited connection's test is kept as its own.
function useDraftTest(connection: LlmConnection | null, draft: Draft, key: string) {
  const [test, setTest] = useState<Test>({ status: "idle" });
  const run = (): void => {
    setTest({ status: "testing" });
    const body: BodyOf<"testWriter"> = { llm_provider: draft.provider, llm_base_url: draft.base_url, llm_model: draft.model };
    if (connection) body.llm_connection = connection.id;
    if (key) body.llm_api_key = key;
    api.settings.test(body)
      .then((answer) => setTest(answer.ok ? { status: "ok", model: answer.model, ms: answer.ms } : { status: "err", error: errorText(answer.error), hint: answer.hint }))
      .catch((e) => setTest({ status: "err", error: errorText(e) }));
  };
  return { test, run };
}

type ConnectionDialogProps = { state: SettingsState; connection: LlmConnection | null };

export function ConnectionDialog({ state, connection }: ConnectionDialogProps): JSX.Element {
  const drafted = useDraft(state, connection);
  const { draft, set } = drafted;
  const keyField = useKeyField();
  const tried = useDraftTest(connection, draft, keyField.key);
  const { busy, problem, run } = useAction({ inline: true });
  const close = (): void => state.connections.setEditing(null);
  const canSave = !!draft.name.trim() && !!draft.base_url.trim() && !busy;
  const save = (): void => {
    if (canSave) run(() => state.connections.save({ ...draft, key: keyField.key || null }), { onDone: close });
  };
  const title = connection ? t("edit {name}", { name: connection.name }) : t("add an LLM connection");
  return (
    <Dialog label={title} size="medium" onClose={close} locked={busy}>
      <DialogHeader title={title} onClose={close} />
      <div class="dialog-body set-saved-form">
        <TextField label={t("name")} value={draft.name} onInput={(e) => set("name", e.currentTarget.value)} onEnter={save} autoFocus />
        <ProviderCards state={state} drafted={drafted} />
        <TextField label={t("base URL")} value={draft.base_url} onInput={(e) => set("base_url", e.currentTarget.value)} onEnter={save} />
        <TextField label={t("model")} value={draft.model} onInput={(e) => set("model", e.currentTarget.value)} onEnter={save} />
        <ProviderKey state={state} provider={drafted.providers.find((each) => each.id === draft.provider)} keyField={keyField} />
        <DialogError error={problem ?? (tried.test.status === "err" ? [tried.test.error, tried.test.hint].filter(Boolean).join(" ") : null)} />
      </div>
      <div class="dialog-footer">
        <Status pill test={tried.test} ok={[tried.test.model, tried.test.ms != null ? `${tried.test.ms} ms` : ""].filter(Boolean).join(" · ")} testing={t("testing…")} err={t("failed")} />
        <span class="grow"></span>
        <button type="button" class="btn tonal" aria-label={t("test connection")} title={t("sends one tiny completion to this endpoint")}
          disabled={tried.test.status === "testing"} onClick={tried.run}>{t("test")}</button>
        <button type="button" class="btn text" disabled={busy} onClick={close}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!canSave} onClick={save}>{connection ? t("save") : t("add the connection")}</button>
      </div>
    </Dialog>
  );
}
