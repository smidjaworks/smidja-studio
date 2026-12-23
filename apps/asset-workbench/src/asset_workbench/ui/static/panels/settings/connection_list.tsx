// Settings › LLM's connections (canvas Fn4GGNfo, H1-llm): every LLM connection kept, one row each
// (its name, "provider · model · address" in mono, its last test, *in use* or *use this*, and ⋯
// with edit…, test and remove…), and "+ add a connection…" under them, which opens the dialog
// holding the provider cards, base URL, model and key (connection_dialog.tsx). The one in use
// writes every prompt; it cannot be removed until another is in use. The hooks are saved_lists.ts.

import type { JSX } from "preact";
import { SettingGroup, SettingRow } from "../../ui/setting_row.js";
import { MenuButton } from "../../ui/menus.js";
import { IconMore, IconPlus } from "../../ui/icons.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { joined } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { Status } from "./controls.js";
import { ConnectionDialog } from "./connection_dialog.js";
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
  const items = [
    { id: "edit", label: t("edit…") },
    { id: "test", label: t("test") },
    { id: "remove", label: t("remove…"), danger: true, disabled: isInUse, desc: isInUse ? t("use another connection first") : undefined },
  ];
  const pick = (id: string): void => {
    if (id === "edit") connections.setEditing(connection.id);
    else if (id === "test") connections.test(connection.id);
    else connections.setRemoving(connection.id);
  };
  return (
    <SettingRow label={connection.name} hint={<span class="mono">{whereWords(state, connection)}</span>}
      error={test.status === "err" && !test.remembered ? test.error : null}>
      <Status test={test} ok={test.remembered ? "" : test.ms != null ? `${test.ms} ms` : ""} testing={t("testing…")}
        err={t("test failed")} answered={test.remembered ? t("tested") : t("responds")} idle={t("not tested")} />
      {isInUse ? <span class="chip info">{t("in use")}</span>
        : <button type="button" class="btn tonal small" onClick={() => connections.use(connection.id)}>{t("use this")}</button>}
      <MenuButton icon={<IconMore size="md" />} label={t("more for {name}", { name: connection.name })} title={t("edit, test, remove")}
        items={items} onPick={pick} />
    </SettingRow>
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
        onConfirm={() => connections.remove(removing.id)} onClose={() => connections.setRemoving(null)} />}
    </>
  );
}
