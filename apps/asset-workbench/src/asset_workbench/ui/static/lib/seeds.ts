// A render's seed: the range the server takes (its SEED_LIMIT), and one drawn as comfy-batch
// draws its own.

export const SEED_LIMIT = 2 ** 32;

export const randomSeed = (): number => crypto.getRandomValues(new Uint32Array(1))[0];
