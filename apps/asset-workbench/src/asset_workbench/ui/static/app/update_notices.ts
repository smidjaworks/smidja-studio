// A newer version (update check canvas 2026-10-28, B2): a toast once per version; the title bar's
// status icon tells of it until settings › updates is looked at (app/status_feeds.ts). After an
// install this app started, a toast says it worked (or did not), once.

import { useEffect } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { pref, setPref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";
import { offered, UPDATE_TOLD_PREF, useUpdates } from "../state/updates.js";

type Status = Schema<"UpdateStatus">;

// Why an install did not finish, in the page's words when the server said which version it was.
const installError = (status: Status): string => (status.install_failed
  ? t("the setup for {to} did not finish; this is still {version}", { to: status.install_failed.to, version: status.version })
  : status.install_error ?? "");

export function useUpdateNotices(openUpdates: () => void): void {
  const showBanner = useBanner();
  const updates = useUpdates();
  const status = updates.status;
  const newer = offered(status);
  useEffect(() => {
    if (!newer || !status || pref(UPDATE_TOLD_PREF, null) === newer.version) return;
    setPref(UPDATE_TOLD_PREF, newer.version, { scope: "global" });
    showBanner.info(t("smidja studio {version} is out; you have {mine}", { version: newer.version, mine: status.version }),
      { key: "update", sticky: true, action: { label: t("see what's new…"), onClick: openUpdates } });
  }, [newer?.version]);
  useEffect(() => {
    if (!status?.updated && !status?.install_error) return;
    if (status.updated) showBanner.done(t("updated to {to} from {from}", status.updated), { key: "updated" });
    else if (status.install_error) showBanner.warn(installError(status), { key: "updated" });
    updates.seenUpdated().catch(() => {}); // not marked seen, it is said once more at the next start
  }, [!!status?.updated, !!status?.install_error]);
}
