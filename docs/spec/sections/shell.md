# Shell

## Purpose
The frame around every stage: which project is open, which step, and the surfaces that belong
to no step (activity, library, settings).

## What the person sees
- Title bar with project tabs spanning the window under it, in every place; activity, ComfyUI
  status, gear and theme in scope groups (option A).
- Rail of places down the left edge: projects (with its steps), the image library, the prompts
  library, the catalog. Choosing a place keeps the tabs up; choosing a project tab returns to projects.
- Open step: `+ open` menu on the tabs (projects only), an open dialog, and closed projects.
- Activity rail: slides from under the title bar over a light scrim (no blur); a pin docks it
  beside the stage. A running job is pinned above the history; counters double as the filter;
  a click jumps to the stage that produced the row.
- Settings dialog in tabs: ComfyUI host, LLM provider and key (write-only; kept in the OS
  keyring), library folder, programs images open in.

## State
`app.js` holds what is open, the current step, the chosen pipeline and settings; each stage
fetches its own data. Per-project events are in `events.json`. Keys never leave the server.

## Routes
`web/routes/`: `projects.py`, `state.py`, `events.py`, `settings.py`, `preferences.py`,
`editors.py`, `browse.py`, `quit.py`.

## Code map
- `static/app.js`, `static/panels/{places,activity,batchview,library,settings,editors}.js`
- `static/state/`, `static/ui/` (dialog, banner, icons, components)
- `projects.py`, `projectdir.py`, `events.py`, `keystore.py`, `settings.py`

## Decisions and open
- The library pinned-tab idea (option A) was superseded; project tabs span the window since v6.0.
- Title bar redesign A and activity rail slide A are built and on main.
