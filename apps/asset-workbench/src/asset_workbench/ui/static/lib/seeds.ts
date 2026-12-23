// A render's seed: the range the server takes (its SEED_LIMIT), and one drawn as comfy-batch
// draws its own.

const SEED_LIMIT = 2 ** 32;

export const randomSeed = (): number => crypto.getRandomValues(new Uint32Array(1))[0];

// Whether `count` seeds from `seed` on stay in the range; false with no seed.
export const seedFits = (seed: number | null | undefined, count: number): boolean => seed != null && seed + count <= SEED_LIMIT;
