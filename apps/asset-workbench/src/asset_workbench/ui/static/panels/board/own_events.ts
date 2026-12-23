// What the board's bars, sheets and written notes keep of the events in them.

// A press or the wheel stays theirs: the board under them neither drags nor zooms.
export const keep = (e: Event): void => e.stopPropagation();

// Enter in a field leaves it: onEnter hears the input's own keydown, so its target is the input.
export const leave = (e: KeyboardEvent): void => (e.currentTarget as HTMLInputElement).blur();
