"use strict";

// Settings › updates (update check canvas 2026-10-28, A, C1, C3, D): this version, what the release
// feed last said and getting the newer one. A copy the Windows setup installed downloads the setup
// and installs it from here (the app closes, the setup runs and starts it again); a git checkout is
// told what to type; anything else is pointed at the release page. The check's own setting and
// "check now" are the dialog's rows (panels/settings.js), so the search finds them. "Updated to …"
// after an install is a toast (app.js).

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Markdown } from "../lib/markdown.js";
import { copyText } from "../lib/download.js";
import { useBanner } from "../ui/banner.js";
import { SettingGroup, SettingRow } from "../ui/setting_row.js";
import { offered, useUpdates } from "../state/updates.js";
import { errorText, t, tw, w } from "../lib/i18n.js";

const HOW = {
  setup: w("installed with the Windows setup"),
  source: w("running from a git checkout"),
  package: w("installed as a Python package"),
};

const mb = (bytes) => (bytes / 1048576).toFixed(0);

export function UpdatesSection() {
  const showBanner = useBanner();
  const { status, skip, unskip, download, cancel, install } = useUpdates();
  const [installing, setInstalling] = useState(false);
  if (!status) return html`<p class="set-quiet">${t("asking…")}</p>`;

  const fail = (e) => showBanner.error(errorText(e));
  const latest = status.latest;
  const out = offered(status);

  const versionRow = html`<${SettingRow} label=${t("this version")} hint=${tw(HOW[status.install])}>
    <span class="upd-version">${status.version}</span>
  <//>`;

  return html`
    <${SettingGroup} label=${t("this version")}>${versionRow}<//>
    ${out ? html`<${Offer} status=${status} latest=${out} installing=${installing}
        onSkip=${() => skip(out.version).catch(fail)}
        onDownload=${() => download().catch(fail)}
        onCancel=${() => cancel().catch(fail)}
        onInstall=${() => { setInstalling(true); install().catch((e) => { setInstalling(false); fail(e); }); }} />`
      : html`<p class=${"upd-state" + (status.state === "offline" ? " err" : "")} role="status">${stateText(status)}
          ${status.state === "skipped" && html` <button type="button" class="btn small text" onClick=${() => unskip().catch(fail)}>${t("show it again")}</button>`}
        </p>`}
  `;
}

// What the last check found, when nothing is on offer.
function stateText(status) {
  const { state, latest } = status;
  if (state === "checking") return t("checking for a new version…");
  if (state === "up_to_date") return t("{version} is the newest", { version: status.version });
  if (state === "skipped") return t("{version} skipped; told again when a newer one is out", { version: latest.version });
  if (state === "offline") return status.error;
  if (state === "no_releases") return t("no releases yet");
  if (state === "ahead") return t("{version} is newer than the latest release, {latest}", { version: status.version, latest: latest.version });
  if (state === "off") return t("not checking by itself; check now still asks");
  return t("not asked yet");
}

function Offer({ status, latest, installing, onSkip, onDownload, onCancel, onInstall }) {
  const dl = status.download;
  return html`<section class="upd-offer" aria-label=${t("{version} is out", { version: latest.version })}>
    <div class="upd-offer-head">
      <h4>${t("{version} is out", { version: latest.version })}</h4>
      <a href=${latest.url} target="_blank" rel="noopener">${t("release notes ↗")}</a>
    </div>
    ${latest.notes && html`<div class="upd-notes"><${Markdown} text=${latest.notes} /></div>`}
    ${status.install === "setup" ? html`<${Install} dl=${dl} latest=${latest} installing=${installing}
        onSkip=${onSkip} onDownload=${onDownload} onCancel=${onCancel} onInstall=${onInstall} />`
      : status.install === "source" ? html`<${FromCheckout} status=${status} onSkip=${onSkip} />`
      : html`<div class="upd-foot">
          <button type="button" class="btn text" onClick=${onSkip}>${t("skip this version")}</button>
          <a class="btn filled" href=${latest.url} target="_blank" rel="noopener">${t("get it from GitHub ↗")}</a>
        </div>`}
  </section>`;
}

function Install({ dl, latest, installing, onSkip, onDownload, onCancel, onInstall }) {
  if (installing) {
    return html`<p class="upd-state" role="status">${t("installing {version}… Smidja Studio opens again in a new tab when the setup is done; this one can be closed.", { version: latest.version })}</p>`;
  }
  if (dl.state === "downloading") {
    const share = dl.total ? Math.min(100, (100 * dl.done) / dl.total) : 0;
    return html`<div class="upd-progress" role="progressbar" aria-label=${t("downloading {version}", { version: latest.version })}
        aria-valuemin="0" aria-valuemax="100" aria-valuenow=${Math.round(share)}>
        <span style=${{ width: share + "%" }}></span>
      </div>
      <div class="upd-foot">
        <span class="grow upd-count">${t("{done} / {total} MB", { done: mb(dl.done), total: mb(dl.total) })}</span>
        <button type="button" class="btn text" onClick=${onCancel}>${t("cancel")}</button>
      </div>`;
  }
  if (dl.state === "ready") {
    return html`<p class="upd-state">${t("{version} is downloaded. Smidja Studio closes, the setup runs, and it opens again; your games and settings stay.", { version: latest.version })}</p>
      <div class="upd-foot">
        <button type="button" class="btn text" onClick=${onCancel}>${t("later")}</button>
        <button type="button" class="btn filled" onClick=${onInstall}>${t("close and install")}</button>
      </div>`;
  }
  return html`${dl.state === "failed" && html`<p class="set-problem" role="alert">${dl.error}</p>`}
    <div class="upd-foot">
      <button type="button" class="btn text" onClick=${onSkip}>${t("skip this version")}</button>
      <button type="button" class="btn filled" onClick=${onDownload}>
        ${dl.state === "failed" ? t("try again") : t("download {version}", { version: latest.version })}
      </button>
    </div>`;
}

const STEPS = ["git pull", "cd apps/asset-workbench", "uv sync"];

function FromCheckout({ status, onSkip }) {
  const showBanner = useBanner();
  const copy = () => copyText(STEPS.join("\n")).then((ok) => (ok ? showBanner.done(t("copied")) : showBanner.error(t("the browser would not copy"))));
  return html`<p class="upd-state">${t("This copy runs from a checkout at {folder}. Update it there, then start it again:", { folder: status.checkout })}</p>
    <div class="upd-steps">
      <pre>${STEPS.join("\n")}</pre>
      <button type="button" class="btn tonal small" onClick=${copy}>${t("copy")}</button>
    </div>
    <div class="upd-foot"><button type="button" class="btn text" onClick=${onSkip}>${t("skip this version")}</button></div>`;
}
