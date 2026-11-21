// The open game's activity events (/events.json), read once by the shell (app/projects.ts) for its
// step ticks and handed to the history rail (panels/activity/), held through useAnswer.

import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";

export type ActivityEvent = Answer<"listEvents">["events"][number];

// None: one array, so a memo over the events is not worked out again for a new empty one.
export const NO_EVENTS: ActivityEvent[] = [];

// The events, read while `when` and again whenever `deps` change; what was read stays while
// nothing is asked. A read that fails keeps what the last one brought: the ticks and the rail
// are hints, and the next save reads them again.
export function useEvents(when: boolean, deps: ReadonlyArray<unknown>): ActivityEvent[] {
  const [events] = useAnswer(() => (when ? api.events().then((answer) => answer.events) : null), [when, ...deps],
    { initial: NO_EVENTS });
  return events ?? NO_EVENTS;
}
