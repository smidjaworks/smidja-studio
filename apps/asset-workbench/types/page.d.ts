// Preact's types under short global names, so the page's JSDoc needs no import path (the
// same comment reads the same in sprite-workbench's copies, which sit at another depth).

type Children = import("../src/asset_workbench/ui/static/vendor/preact.module.js").ComponentChildren;
type AnyRef = import("../src/asset_workbench/ui/static/vendor/preact.module.js").Ref<any>;
type StateSetter<T> = import("../src/asset_workbench/ui/static/vendor/hooks.module.js").StateUpdater<T>;

// The general controls' shapes, which ui/select.js, ui/menus.js, ui/fields.js and the rest share.
// What a field's onInput hears: the input's event, or `changed(value)` from a stepper or a pick.
type InputHandler = (event: { target: { value: string }; currentTarget: { value: string } }) => void;
// A choice in a list: a value, [value, label, desc?] or { value, label, desc, detail, search, group, action, disabled, thumb }.
// `thumb` is a picture's address, drawn small before the label in the list and in a SelectBox's closed box;
// `icon` a small mark before the label in the list (a pipeline's kind); `remove` an × at the row's end
// that removes what the row is (`{label, onRemove}`: a set's version), never choosing it.
type Choice =
  | string
  | number
  | [any, Children?, string?]
  | { value: any; label?: Children; desc?: string; detail?: string; search?: string; group?: string; action?: boolean; partial?: boolean; disabled?: boolean; title?: string; className?: string; thumb?: string; icon?: Children; dot?: "ok" | "danger" | "unknown"; remove?: { label: string; onRemove: () => void } };
// A Segmented option: [value, label] or { value, label, disabled, title, className }.
// `name` is the option's accessible name when its label is not words. `wrap` draws the option's
// button inside something (a HoverTip: its card); a wrapped option that is disabled stays focusable.
type Segment =
  | [any, Children]
  | { value: any; label: Children; disabled?: boolean; title?: string; name?: string; className?: string;
      wrap?: (button: import("../src/asset_workbench/ui/static/vendor/preact.module.js").JSX.Element) => import("../src/asset_workbench/ui/static/vendor/preact.module.js").JSX.Element };
// A MenuButton or ContextMenu row: an action, or "divider". `group` heads the rows that share it
// (a `.dd-group` line over the first of them); `title` is a context row's tooltip.
type MenuItem =
  | "divider"
  | { id: string; label: Children; desc?: string; danger?: boolean; disabled?: boolean; mark?: string; icon?: any; on?: boolean; check?: boolean; key?: string; group?: string; title?: string; items?: ReadonlyArray<MenuItem> };
