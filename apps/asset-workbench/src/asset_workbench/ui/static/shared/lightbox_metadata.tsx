// The viewer's metadata fold (viewer folds canvas 2026-12-20, A): what the workbench knows an asset
// by. Its id, the render it was kept from, its game, its prompt's row and the file on disk, with
// ways to copy them and, in the desktop window, to show the file in Explorer.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { copyText } from "../lib/download.js";
import { inDesktopWindow } from "../lib/shell.js";
import * as api from "../lib/api.js";
import { joined } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { Facts, type Fact } from "../ui/facts.js";
import { IconCopy, IconFolder } from "../ui/icons.js";
import type { LightboxItem } from "./lightbox_details.js";
import type { EditorTarget } from "./lightbox_tools.js";

// The fold's line: the id, and the game it was made in.
export const metadataSummary = (item: LightboxItem): string => joined(item.id, item.project);

function metadataFacts(item: LightboxItem): Fact[] {
  const facts: Fact[] = [
    [t("id"), item.id, { mono: true }],
    [t("kept from render"), item.render_id || null, { mono: true }],
    [t("game"), item.project || null],
    [t("prompt row"), item.prompt_index == null ? null : String(item.prompt_index + 1), { mono: true }],
    [t("file"), item.file || null, { mono: true, wide: true }],
  ];
  return facts.filter(([, value]) => value != null);
}

// The item as the server sent it, without the page's own addresses for its picture.
function recordOf(item: LightboxItem): string {
  const { src: _src, fullSrc: _fullSrc, ...record } = item;
  return JSON.stringify(record, null, 2);
}

type MetadataProps = { item: LightboxItem; target: EditorTarget | null };

export function MetadataBlock({ item, target }: MetadataProps): JSX.Element {
  const showBanner = useBanner();
  const reveal = (place: EditorTarget) => api.editors.reveal(place).catch((error) => showBanner.error(error));
  return (
    <>
      <Facts columns={2} items={metadataFacts(item)} label={t("metadata")} />
      <div class="lbx-make-row">
        <button type="button" class="btn tonal small" onClick={() => copyText(item.id)}><IconCopy size="sm" /> {t("copy id")}</button>
        {item.file && <button type="button" class="btn tonal small" onClick={() => copyText(item.file || "")}><IconCopy size="sm" /> {t("copy path")}</button>}
        {target && inDesktopWindow() && <button type="button" class="btn tonal small" onClick={() => reveal(target)}>
          <IconFolder size="sm" /> {t("show in Explorer")}</button>}
        <button type="button" class="btn tonal small" onClick={() => copyText(recordOf(item))}><IconCopy size="sm" /> {t("copy as JSON")}</button>
      </div>
    </>
  );
}
