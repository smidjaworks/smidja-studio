// A render's seed: the range the server takes (its SEED_LIMIT), and one drawn as comfy-batch
// draws its own.

export const SEED_LIMIT = 2 ** 32;

export const randomSeed = (): number => crypto.getRandomValues(new Uint32Array(1))[0];

// A typed seed as a number; null while it is none, or out of range.
export function seedOf(text: string): number | null {
  const seed = /^\d+$/.test(text.trim()) ? Number(text.trim()) : NaN;
  return seed < SEED_LIMIT ? seed : null;
}
