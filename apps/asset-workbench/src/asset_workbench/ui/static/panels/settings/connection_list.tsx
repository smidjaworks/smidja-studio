// Settings › LLM's connections (canvas Fn4GGNfo, H1-llm): every LLM connection kept, one row each
// (its name, "provider · model · address" in mono, its last test, *in use* or *use this*, and ⋯
// with edit…, test and remove…), and "+ add a connection…" under them, which opens the dialog
// holding the provider, base URL, model and key (connection_dialog.tsx). The one in use
// writes every prompt; it cannot be removed until another is in use. The hooks are saved_lists.ts.

import type { JSX } from "preact";
import { SettingGroup, SettingRow } from "../../ui/setting_row.js";
import { IconPlus } from "../../ui/icons.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { joined, msText } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { Status } from "./controls.js";
import { SavedRow } from "./saved_row.js";
import { ConnectionDialog, connectionDrafts } from "./connection_dialog.js";
import type { LlmConnection } from "./saved_lists.js";
import type { SettingsState } from "./state.js";

type ConnectionProps = { state: SettingsState; connection: LlmConnection };

// "local · qwen3-14b · http://127.0.0.1:1234/v1": the address only when it is not the provider's own.
function whereWords(state: SettingsState, connection: LlmConnection): string {
  const own = (state.settings?.providers ?? []).find((each) => each.id === connection.provider)?.base_url;
  const address = own && own.replace(/\/+$/, "") === connection.base_url.replace(/\/+$/, "") ? "" : connection.base_url;
  return joined(connection.provider, connection.model, address);
}

function ConnectionRow({ state, connection }: ConnectionProps): JSX.Element {
  const { connections } = state;
  const isInUse = connection.id === connections.inUse;
  const test = connections.testOf(connection.id);
  return (
    <SavedRow name={connection.name} where={whereWords(state, connection)} isInUse={isInUse} useAnother={t("use another connection first")}
      error={test.status === "err" && !test.remembered ? test.error : null} onUse={() => connections.use(connection.id)}
      onEdit={() => connections.setEditing(connection.id)} onTest={() => connections.test(connection.id)} onRemove={() => connections.setRemoving(connection.id)}>
      <Status test={test} ok={test.remembered ? "" : msText(test.ms)} testing={t("testing…")}
        err={t("test failed")} answered={test.remembered ? t("tested") : t("responds")} idle={t("not tested")} />
    </SavedRow>
  );
}

export function ConnectionList({ state }: { state: SettingsState }): JSX.Element {
  const { connections } = state;
  const removing = connections.connections.find((each) => each.id === connections.removing);
  const editing = connections.connections.find((each) => each.id === connections.editing) ?? null;
  return (
    <>
      <SettingGroup label={t("LLM connections")}>
        {connections.connections.map((each) => <ConnectionRow key={each.id} state={state} connection={each} />)}
        <SettingRow label={null} hint={t("a connection is a provider, its address, a model and its key; the one in use writes every prompt")}>
          <button type="button" class="btn tonal" onClick={() => connections.setEditing("new")}><IconPlus size="sm" /> {t("add a connection…")}</button>
        </SettingRow>
      </SettingGroup>
      {connections.editing && <ConnectionDialog state={state} connection={editing} />}
      {removing && <RemoveDialog what={removing.name} kind={t("connection")}
        stays={t("Its provider's key stays in the keyring, for any other connection of that provider.")}
        onConfirm={() => connections.remove(removing.id).then(() => connectionDrafts.forget(removing.id))} onClose={() => connections.setRemoving(null)} />}
    </>
  );
}
