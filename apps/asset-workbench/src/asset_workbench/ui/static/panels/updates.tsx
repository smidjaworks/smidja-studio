// Settings › updates (update check canvas 2026-10-28, A, C1, C3, D): this version, what the release
// feed last said and getting the newer one. A copy the Windows setup installed downloads the setup
// and installs it from here (the app closes, the setup runs and starts it again); a git checkout is
// told what to type; anything else is pointed at the release page. The check's own setting and
// "check now" are the dialog's rows (panels/settings/), so the search finds them. "Updated to …"
// after an install is a toast (app.js).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Markdown } from "../lib/markdown.js";
import { copyText } from "../lib/download.js";
import { useBanner } from "../ui/banner.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { offered, useUpdates } from "../state/updates.js";
import { errorText, t, tw, w } from "../lib/i18n.js";

type UpdateStatus = Schema<"UpdateStatus">;
type Release = Schema<"Release">;
type Download = Schema<"UpdateDownload">;
// What state/updates.js hands out, as its comment says; it is not typed yet, so it is said here.
type Updates = {
  status: UpdateStatus | null;
  skip: (version: string) => Promise<unknown>;
  unskip: () => Promise<unknown>;
  download: () => Promise<unknown>;
  cancel: () => Promise<unknown>;
  install: () => Promise<unknown>;
};

const HOW: Record<UpdateStatus["install"], string> = {
  setup: w("installed with the Windows setup"),
  source: w("running from a git checkout"),
  package: w("installed as a Python package"),
};

const mb = (bytes: number): string => (bytes / 1048576).toFixed(0);

// The answer and what can be done with it, each refusal shown; installing until the app closes.
function useUpdateActions() {
  const showBanner = useBanner();
  // state/updates.js is JSDoc-less JS: its value is read as the shape its comment gives.
  const { status, skip, unskip, download, cancel, install } = useUpdates() as unknown as Updates;
  const [isInstalling, setInstalling] = useState(false);
  const fail = (e: unknown): void => { showBanner.error(errorText(e)); };
  const actions = {
    onSkip: (version: string) => { skip(version).catch(fail); },
    onUnskip: () => { unskip().catch(fail); },
    onDownload: () => { download().catch(fail); },
    onCancel: () => { cancel().catch(fail); },
    onInstall: () => { setInstalling(true); install().catch((e) => { setInstalling(false); fail(e); }); },
  };
  return { status, isInstalling, actions };
}

export function UpdatesSection(): JSX.Element {
  const { status, isInstalling, actions } = useUpdateActions();
  if (!status) return <p class="set-quiet">{t("asking…")}</p>;
  // offered() is state/updates.js's, untyped: it answers the status's latest release or null.
  const out = offered(status) as Release | null;
  return (
    <>
      <SettingGroup label={t("this version")}>
        <SettingRow label={t("this version")} hint={tw(HOW[status.install])}>
          <span class="upd-version">{status.version}</span>
        </SettingRow>
      </SettingGroup>
      {out ? <Offer status={status} latest={out} isInstalling={isInstalling}
        onSkip={() => actions.onSkip(out.version)} onDownload={actions.onDownload}
        onCancel={actions.onCancel} onInstall={actions.onInstall} />
        : <p class={"upd-state" + (status.state === "offline" ? " err" : "")} role="status">{stateText(status)}
          {status.state === "skipped" && <button type="button" class="btn small text" onClick={actions.onUnskip}>{t("show it again")}</button>}
        </p>}
    </>
  );
}

// What the last check found, when nothing is on offer.
function stateText(status: UpdateStatus): string | null {
  const { state, latest } = status;
  if (state === "checking") return t("checking for a new version…");
  if (state === "up_to_date") return t("{version} is the newest", { version: status.version });
  if (state === "skipped") return t("{version} skipped; told again when a newer one is out", { version: latest?.version ?? "" });
  if (state === "offline") return status.error;
  if (state === "no_releases") return t("no releases yet");
  if (state === "ahead") return t("{version} is newer than the latest release, {latest}", { version: status.version, latest: latest?.version ?? "" });
  if (state === "off") return t("not checking by itself; check now still asks");
  return t("not asked yet");
}

type OfferActions = { onSkip: () => void; onDownload: () => void; onCancel: () => void; onInstall: () => void };
type OfferProps = OfferActions & { status: UpdateStatus; latest: Release; isInstalling: boolean };

function Offer({ status, latest, isInstalling, onSkip, onDownload, onCancel, onInstall }: OfferProps): JSX.Element {
  return (
    <section class="upd-offer" aria-label={t("{version} is out", { version: latest.version })}>
      <div class="upd-offer-head">
        <h4>{t("{version} is out", { version: latest.version })}</h4>
        <a href={latest.url} target="_blank" rel="noopener">{t("release notes ↗")}</a>
      </div>
      {latest.notes && <div class="upd-notes"><Markdown text={latest.notes} /></div>}
      {status.install === "setup" ? <Install download={status.download} latest={latest} isInstalling={isInstalling}
        onSkip={onSkip} onDownload={onDownload} onCancel={onCancel} onInstall={onInstall} />
        : status.install === "source" ? <FromCheckout status={status} onSkip={onSkip} />
          : <div class="upd-foot">
            <button type="button" class="btn text" onClick={onSkip}>{t("skip this version")}</button>
            <a class="btn filled" href={latest.url} target="_blank" rel="noopener">{t("get it from GitHub ↗")}</a>
          </div>}
    </section>
  );
}

type InstallProps = OfferActions & { download: Download; latest: Release; isInstalling: boolean };

function Downloading({ download, latest, onCancel }: { download: Download; latest: Release; onCancel: () => void }): JSX.Element {
  const share = download.total ? Math.min(100, (100 * download.done) / download.total) : 0;
  return (
    <>
      <div class="upd-progress" role="progressbar" aria-label={t("downloading {version}", { version: latest.version })}
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(share)}>
        <span style={{ width: share + "%" }}></span>
      </div>
      <div class="upd-foot">
        <span class="grow upd-count">{t("{done} / {total} MB", { done: mb(download.done), total: mb(download.total) })}</span>
        <button type="button" class="btn text" onClick={onCancel}>{t("cancel")}</button>
      </div>
    </>
  );
}

function Install({ download, latest, isInstalling, onSkip, onDownload, onCancel, onInstall }: InstallProps): JSX.Element {
  if (isInstalling) {
    return <p class="upd-state" role="status">{t("installing {version}… Smidja Studio opens again in a new tab when the setup is done; this one can be closed.", { version: latest.version })}</p>;
  }
  if (download.state === "downloading") return <Downloading download={download} latest={latest} onCancel={onCancel} />;
  if (download.state === "ready") {
    return (
      <>
        <p class="upd-state">{t("{version} is downloaded. Smidja Studio closes, the setup runs, and it opens again; your games and settings stay.", { version: latest.version })}</p>
        <div class="upd-foot">
          <button type="button" class="btn text" onClick={onCancel}>{t("later")}</button>
          <button type="button" class="btn filled" onClick={onInstall}>{t("close and install")}</button>
        </div>
      </>
    );
  }
  return (
    <>
      {download.state === "failed" && <p class="set-problem" role="alert">{download.error}</p>}
      <div class="upd-foot">
        <button type="button" class="btn text" onClick={onSkip}>{t("skip this version")}</button>
        <button type="button" class="btn filled" onClick={onDownload}>
          {download.state === "failed" ? t("try again") : t("download {version}", { version: latest.version })}
        </button>
      </div>
    </>
  );
}

const STEPS = ["git pull", "cd apps/asset-workbench", "uv sync"];

function FromCheckout({ status, onSkip }: { status: UpdateStatus; onSkip: () => void }): JSX.Element {
  const showBanner = useBanner();
  const copy = () => copyText(STEPS.join("\n")).then((ok) => (ok ? showBanner.done(t("copied")) : showBanner.error(t("the browser would not copy"))));
  return (
    <>
      <p class="upd-state">{t("This copy runs from a checkout at {folder}. Update it there, then start it again:", { folder: status.checkout })}</p>
      <div class="upd-steps">
        <pre>{STEPS.join("\n")}</pre>
        <button type="button" class="btn tonal small" onClick={copy}>{t("copy")}</button>
      </div>
      <div class="upd-foot"><button type="button" class="btn text" onClick={onSkip}>{t("skip this version")}</button></div>
    </>
  );
}
