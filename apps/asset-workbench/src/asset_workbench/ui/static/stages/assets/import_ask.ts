// Asking the assets place to import from anywhere (the palette's "import into assets"): the ask
// waits while the place is not there yet, and the place takes it as it arrives (use_import.ts).

export const IMPORT_EVENT = "assets-import";

let isAsked = false;

export function askImport(): void {
  isAsked = true;
  window.dispatchEvent(new Event(IMPORT_EVENT));
}

// Whether an import was asked for and not yet taken; asking is over once this answered yes.
export function takeImportAsk(): boolean {
  const was = isAsked;
  isAsked = false;
  return was;
}
