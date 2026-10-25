// Preact's types under short global names, so the page's JSDoc needs no import path (the
// same comment reads the same in sprite-workbench's copies, which sit at another depth).

type Children = import("../src/asset_workbench/ui/static/vendor/preact.module.js").ComponentChildren;
type AnyRef = import("../src/asset_workbench/ui/static/vendor/preact.module.js").Ref<any>;
type StateSetter<T> = import("../src/asset_workbench/ui/static/vendor/hooks.module.js").StateUpdater<T>;
