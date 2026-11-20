// What the shared Slider (ui/slider.tsx) hands its handler: the input's own event. The number
// it holds, read once here for every knob of edit (a Check's or Switch's is ui/toggles' checkedOf).

// The event comes from the slider's range input, so its currentTarget is that input.
export const numberOf = (event: Event): number => Number((event.currentTarget as HTMLInputElement).value);
