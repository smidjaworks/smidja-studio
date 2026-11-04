# Feature mockups

Design studies for individual features, kept apart from the system itself. The
authority is one level up — [`../README.md`](../README.md) and
[`../reference.html`](../reference.html) draw the shared language;
these pages only propose where a new feature sits inside it.

Each mockup is a standalone, theme-aware HTML page built on the live tokens from
`apps/asset-workbench/src/asset_workbench/ui/static/style.css`, so it reads the same
in dark and light (a toggle sits in the corner). Open one straight in a browser.
A mockup is a proposal, not a record: once the feature ships, the implementation
in the workbench is the truth, and the mockup can lag.

- [`settings-connection-test.html`](settings-connection-test.html) — the settings
  dialog with a **Test connection** control under the LLM fields, and its idle /
  testing / connected / error result states. Shipped in `panels/settings/settings.tsx` (the
  `Settings` dialog), `style.css` (`.test*`), `web/routes/settings.py` (`POST /settings/test`)
  and `services/llm_service.py` (`LlmService.test`).
- [`settings-tabs.html`](settings-tabs.html) — the settings dialog split into
  comfyui / llm / library / programs tabs (appearance and log came later), with a **detect** button on each program
  (Aseprite, Clip Studio Paint, Photoshop) on the programs tab. Shipped in
  `ui/tabs.tsx` (`Tabs`), `panels/settings/settings.tsx`, `panels/editors.tsx` and
  `POST /editors/{id}/scan`.
- [`generate-run-results.html`](generate-run-results.html) — the generate step
  after a render: only that run's images, grouped under their prompts in the same
  rows as the live render view (A), a run with a failure folded into its tile
  (B), and the one-line pointer to the gallery when nothing was rendered this
  session (C). Proposal only; not built yet.
