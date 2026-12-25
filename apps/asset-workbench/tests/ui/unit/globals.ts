// The browser globals the page's modules read as they load, for the unit tests in Node
// (test_page_units.py puts this before every one of them). Only what a calculation's imports ask
// for: a test that needs more of a browser than this is a browser test (tests/e2e/).

class MemoryStorage {
  readonly #kept = new Map<string, string>();
  get length(): number { return this.#kept.size; }
  key(at: number): string | null { return [...this.#kept.keys()][at] ?? null; }
  getItem(key: string): string | null { return this.#kept.get(key) ?? null; }
  setItem(key: string, value: string): void { this.#kept.set(key, String(value)); }
  removeItem(key: string): void { this.#kept.delete(key); }
  clear(): void { this.#kept.clear(); }
}

const events = new EventTarget();

// Defined, not assigned: a later Node has a `localStorage` of its own that only reads.
const define = (name: string, value: unknown): void => {
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
};
define("window", globalThis);
define("localStorage", new MemoryStorage());
define("sessionStorage", new MemoryStorage());
define("location", new URL("http://127.0.0.1/"));
define("addEventListener", events.addEventListener.bind(events));
define("removeEventListener", events.removeEventListener.bind(events));
define("dispatchEvent", events.dispatchEvent.bind(events));

export {};
