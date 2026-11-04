// What the build pages' Slider (../slider.js) and the shared Check and Switch hand their handlers:
// the input's own event. What it holds, read once here for every knob of edit.

// The event comes from the slider's range input, so its currentTarget is that input.
export const numberOf = (event: Event): number => Number((event.currentTarget as HTMLInputElement).value);

// The event comes from the tick box's input, so its currentTarget is that input.
export const checkedOf = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;
