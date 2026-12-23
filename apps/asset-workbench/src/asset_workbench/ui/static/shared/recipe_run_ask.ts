// Asking the recipes place to open a run from anywhere (the jobs page's *open the run →* and
// *answer…*): the ask waits while the place is not there yet, and the place takes it as it
// arrives and once it has read the run (panels/recipes/recipes.tsx).

export const RUN_ASK_EVENT = "recipes-open-run";

let asked: string | null = null;

export function askRun(id: string): void {
  asked = id;
  window.dispatchEvent(new Event(RUN_ASK_EVENT));
}

// The run asked for and not yet opened; `takeRunAsk()` ends the asking.
export const runAsked = (): string | null => asked;

export function takeRunAsk(): void {
  asked = null;
}
