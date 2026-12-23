// Settings › ComfyUI's hosts (canvas Fn4GGNfo, H1-hosts): every ComfyUI kept, one row each
// (its name, its address in mono, whether it answers, *in use* or *use this*, and ⋯ with edit…,
// test and remove…), "+ add a host…" under them, and the dialog that adds or edits one: a name,
// an address and, while Comfy Cloud is on, the key a hosted one asks for. One host is in use at a
// time; the title bar's status switches it too. The hooks are saved_lists.ts.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SettingGroup, SettingRow } from "../../ui/setting_row.js";
import { MenuButton } from "../../ui/menus.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { FormRow, FormRows } from "../../ui/form_rows.js";
import { TextField } from "../../ui/fields.js";
import { useAction } from "../../ui/action.js";
import { IconMore, IconPlus } from "../../ui/icons.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { downWord } from "../../state/comfy.js";
import { joined } from "../../lib/format.js";
import { t, tw } from "../../lib/i18n.js";
import { Status } from "./controls.js";
import type { Test } from "./services.js";
import type { ComfyHost } from "./saved_lists.js";
import type { SettingsState } from "./state.js";

type HostProps = { state: SettingsState; host: ComfyHost };

// What a host's test answered, in the words its status says: its version and how long it took.
const answeredWords = (test: Test): string => joined(test.version, test.ms != null ? `${test.ms} ms` : "");

// Where a host stands: the one in use as the page knows it (its health), another as its last
// test here said, or *not tested*.
function HostStatus({ state, host }: HostProps): JSX.Element | null {
  const isInUse = host.id === state.hosts.inUse;
  const test = isInUse ? state.comfy : state.hosts.tests[host.id] ?? { status: "idle" };
  return <Status test={test} ok={answeredWords(test)} testing={t("asking…")} err={downWord(test.code, t("not reachable"))}
    answered={isInUse ? undefined : t("responds")} idle={t("not tested")} />;
}

function HostRow({ state, host }: HostProps): JSX.Element {
  const { hosts } = state;
  const isInUse = host.id === hosts.inUse;
  const items = [
    { id: "edit", label: t("edit…") },
    { id: "test", label: t("test") },
    { id: "remove", label: t("remove…"), danger: true, disabled: isInUse, desc: isInUse ? t("use another host first") : undefined },
  ];
  const pick = (id: string): void => {
    if (id === "edit") hosts.setEditing(host.id);
    else if (id === "test") (isInUse ? state.runComfyTest() : hosts.test(host.id));
    else hosts.setRemoving(host.id);
  };
  const error = isInUse ? (state.comfyTest.status === "err" ? state.comfyTest.error : null) : hosts.tests[host.id]?.error;
  return (
    <SettingRow label={host.name} hint={<span class="mono">{host.url}</span>} error={error}>
      <HostStatus state={state} host={host} />
      {isInUse ? <span class="chip info">{t("in use")}</span>
        : <button type="button" class="btn tonal small" onClick={() => hosts.use(host.id)}>{t("use this")}</button>}
      <MenuButton icon={<IconMore size="md" />} label={t("more for {name}", { name: host.name })} title={t("edit, test, remove")}
        items={items} onPick={pick} />
    </SettingRow>
  );
}

export function HostList({ state }: { state: SettingsState }): JSX.Element {
  const { hosts } = state;
  const removing = hosts.hosts.find((host) => host.id === hosts.removing);
  return (
    <>
      <SettingGroup label={t("ComfyUI hosts")}>
        {hosts.hosts.map((host) => <HostRow key={host.id} state={state} host={host} />)}
        <SettingRow label={null} hint={t("renders go to the host in use; switch here or from the title bar's status")}>
          <button type="button" class="btn tonal" onClick={() => hosts.setEditing("new")}><IconPlus size="sm" /> {t("add a host…")}</button>
        </SettingRow>
      </SettingGroup>
      {hosts.editing && <HostDialog state={state} host={hosts.hosts.find((host) => host.id === hosts.editing) ?? null} />}
      {removing && <RemoveDialog what={removing.name} kind={t("host")} stays={t("Its stored key goes with it; your renders stay.")}
        onConfirm={() => hosts.remove(removing.id)} onClose={() => hosts.setRemoving(null)} />}
    </>
  );
}

// ComfyUI's own address on this PC (settings_registry.py's default host), as the address's example.
const LOCAL_COMFY = "http://127.0.0.1:8188";

type HostDialogProps = { state: SettingsState; host: ComfyHost | null };

// Adding a host (`host` null) or editing one, as rows: kept on "add the host" or "save", Enter too
// (the dialog presses the foot's filled button).
function HostDialog({ state, host }: HostDialogProps): JSX.Element {
  const { hosts, rowById } = state;
  const [name, setName] = useState(host?.name ?? "");
  const [url, setUrl] = useState(host?.url ?? "");
  const [key, setKey] = useState("");
  const { busy, problem, run } = useAction({ inline: true });
  const title = host ? t("edit {name}", { name: host.name }) : t("add a ComfyUI host");
  const save = (): void => { run(() => hosts.save({ name, url, key: key || null }), { onDone: () => hosts.setEditing(null) }); };
  // The key's row is sent only while Comfy Cloud is on (settings_registry.py); off, there is no key.
  const keyRow = rowById.comfy_api_key;
  const close = (): void => hosts.setEditing(null);
  return (
    <Dialog label={title} size="rows" onClose={close} locked={busy}>
      <DialogHeader title={title} onClose={close} />
      <FormRows>
        <FormRow label={t("name")}>
          <TextField bare label={t("name")} value={name} placeholder={t("this PC, the 4090 box…")} onInput={(e) => setName(e.currentTarget.value)} autoFocus />
        </FormRow>
        <FormRow label={t("address")} hint={tw(rowById.comfy_host?.hint ?? "")}>
          <TextField bare label={t("address")} value={url} placeholder={LOCAL_COMFY} onInput={(e) => setUrl(e.currentTarget.value)} />
        </FormRow>
        {keyRow && <FormRow label={tw(keyRow.label)}>
          <TextField bare type="password" label={tw(keyRow.label)} value={key} placeholder={host ? t("blank keeps the stored key") : t("only for a hosted ComfyUI such as Comfy Cloud")}
            onInput={(e) => setKey(e.currentTarget.value)} />
        </FormRow>}
        <DialogError error={problem} />
      </FormRows>
      <DialogFoot onCancel={close} commit={host ? t("save") : t("add the host")} disabled={!name.trim() || !url.trim()} busy={busy} onCommit={save} />
    </Dialog>
  );
}
