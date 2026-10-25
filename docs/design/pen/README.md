# The system in Pencil

The design system drawn as `.pen` files, for designing in
[Pencil](https://pencil.dev) with the real tokens and components. The stylesheet
stays the truth; these files are redrawn from [`../tokens.json`](../tokens.json)
when a token moves.

| file              | what it holds                                                                                                                                                                |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `foundations.pen` | variables for every token in the three themes (plum dusk the default), swatches, the type scale, spacing, radii, elevation, the icon scale                                   |
| `components.pen`  | every shared component as a reusable component with its states: buttons, controls, chips, tabs, places, toasts, dialog, drawer, menu, tiles, empty state, key hints, job bar |
| `patterns.pen`    | the shell, a place, a stage, a dialog, a drawer over a grid, a grid with a selection, a canvas; plum dusk and light                                                          |

`.pen` files are encrypted: open and change them through Pencil (or its MCP
tools), never as text.

## Rules for a design drawn here

- Bind every fill, stroke and text colour to a variable, never a hex value, so a
  frame switches theme with the variable mode.
- Use the components, detached only to propose a change to one; a proposal that
  is picked is built in the stylesheet first, then redrawn here.
- Feature proposals are Claude Design canvases (see CLAUDE.md, Design); these
  files are the system they draw on.
