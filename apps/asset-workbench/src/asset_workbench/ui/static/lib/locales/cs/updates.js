// @ts-check
"use strict";

// Updates in Czech: settings › updates (panels/updates.tsx and its rows in panels/settings/),
// the toast and the gear's dot (app.tsx).
// One entry per line.

/** @type {Record<string, import("../../i18n.js").Words>} */
export default {
  // ---- the section and its rows -------------------------------------------------------
  "updates": "aktualizace",
  "which version this is, and whether a newer one is out": "která verze to je a zda vyšla novější",
  "check for a new version": "hledat novou verzi",
  "asks GitHub for the latest release; nothing about you or your games is sent": "zeptá se GitHubu na poslední vydání; o tobě ani tvých hrách se nic neposílá",
  "check now": "zkontrolovat teď",
  "asks the release feed at once": "zeptá se na vydání hned",
  "once a day": "jednou denně",
  "each time it starts": "při každém spuštění",
  "never": "nikdy",
  "last asked at {time}": "naposledy v {time}",
  "this version": "tato verze",
  "installed with the Windows setup": "nainstalováno instalátorem pro Windows",
  "running from a git checkout": "běží z git checkoutu",
  "installed as a Python package": "nainstalováno jako balíček Pythonu",
  // ---- what the check found -----------------------------------------------------------
  "checking for a new version…": "hledám novou verzi…",
  "{version} is the newest": "{version} je nejnovější",
  "{version} skipped; told again when a newer one is out": "{version} přeskočena; ozve se znovu, až vyjde novější",
  "show it again": "znovu ukázat",
  "no releases yet": "zatím žádná vydání",
  "{version} is newer than the latest release, {latest}": "{version} je novější než poslední vydání, {latest}",
  "not checking by itself; check now still asks": "samo nehledá; „zkontrolovat teď“ se zeptá i tak",
  "not asked yet": "zatím nezjišťováno",
  "{version} is out": "vyšla verze {version}",
  "release notes ↗": "poznámky k vydání ↗",
  "skip this version": "tuto verzi přeskočit",
  "get it from GitHub ↗": "stáhnout z GitHubu ↗",
  // ---- getting it ---------------------------------------------------------------------
  "download {version}": "stáhnout {version}",
  "downloading {version}": "stahuji {version}",
  "{done} of {total}": "{done} z {total}",
  "try again": "zkusit znovu",
  "{version} is downloaded. Smidja Studio closes, the setup runs, and it opens again; your games and settings stay.": "{version} je stažena. Smidja Studio se zavře, proběhne instalace a znovu se otevře; tvoje hry i nastavení zůstanou.",
  "later": "později",
  "close and install": "zavřít a nainstalovat",
  "installing {version}… Smidja Studio opens again in a new tab when the setup is done; this one can be closed.": "instaluji {version}… Smidja Studio se po instalaci otevře v nové kartě; tuto můžeš zavřít.",
  "This copy runs from a checkout at {folder}. Update it there, then start it again:": "Tato kopie běží z checkoutu ve složce {folder}. Aktualizujte ji tam a spusťte znovu:",
  "copy": "kopírovat",
  "copied": "zkopírováno",
  "the browser would not copy": "prohlížeč odmítl kopírovat",
  // ---- the toast, and the status panel's row (app/status_feeds.ts) ---------------------
  "smidja studio {version} is out; you have {mine}": "vyšlo smidja studio {version}; máš {mine}",
  "see what's new…": "co je nového…",
  "updated to {to} from {from}": "aktualizováno z {from} na {to}",
  "{version} is out; this is {mine}": "vyšla verze {version}; tahle je {mine}",
  "see what's new →": "co je nového →",
};
