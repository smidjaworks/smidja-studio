// What the build page (build.tsx) hands its step pages: each page loaded the first time its step
// is opened, this app's pieces in islands the pages' scoped stylesheet does not reach, and the
// "replace without asking" header their writes carry.

import type { ComponentType, JSX } from "preact";
import { setExtraHeaders } from "./api.js";
import { LikenessBar } from "./likeness.js";
import { OpenIn } from "../../shared/open_in.js";
import { MenuButton } from "../../ui/menus.js";
import { ComposeGallery } from "./compose_gallery.js";

// One frame of the pick grid, named by its position in the open set; its name says which programs open it.
function PickOpenIn({ index, frame }: { index: number; frame?: { name: string } | null }): JSX.Element {
  return <OpenIn target={{ kind: "pick", index }} file={frame && frame.name} />;
}

// A piece of this app handed to a sprite-workbench stage. Its `.host-ui` box (display: contents)
// is an island the stage's scoped stylesheet does not reach (web/scopecss.py), so the stage's
// own `.badge`, `.hint` or `.btn.small` leaves this app's pieces as they look everywhere else.
function island<P extends object>(Piece: ComponentType<P>): (props: P) => JSX.Element {
  return (props: P) => <div class="host-ui"><Piece {...props} /></div>;
}
export const HostLikenessBar = island(LikenessBar);
export const HostOpenIn = island(PickOpenIn);
export const HostMenuButton = island(MenuButton);
export const HostGallery = island(ComposeGallery);

// A step's page, handed the props below by the build page (build.tsx); each takes its own.
export type Page = ComponentType<Record<string, unknown>>;

const PAGES: Record<string, [string, string]> = {
  pick: ["./pick.js", "PickStage"],
  edit: ["./edit/index.js", "EditStage"],
  pack: ["./pack/pack.js", "PackStage"],
  compose: ["./compose.js", "ComposeStage"],
};

// One import per page for the life of the session.
const loading: Record<string, Promise<Page>> = {};
export function loadPage(name: string): Promise<Page> {
  if (!loading[name]) {
    const [url, exported] = PAGES[name];
    // A page module's export is its stage component; what each takes is the host's to pass.
    loading[name] = import(url).then((module: Record<string, Page>) => module[exported]);
    loading[name].catch(() => { delete loading[name]; });
  }
  return loading[name];
}

// The "replace without asking" switch rides on every write the build pages make,
// as a header their api.js sends (and the server turns into an overwrite). Off
// whenever no build page is on screen.
export function sendOverwrite(on: boolean): void {
  setExtraHeaders(on ? { "X-Overwrite": "1" } : {});
}
