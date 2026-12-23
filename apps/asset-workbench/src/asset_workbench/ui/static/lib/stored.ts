// What a tab or this browser keeps as JSON (sessionStorage, localStorage). Storage can be blocked
// or full, and what is in it may be anything: a read then answers null and a write does nothing,
// since the page works without it. What is read is the caller's to check.

type Where = () => Storage; // a function: reading `sessionStorage` itself can throw

// What is kept under `key`; null when nothing is, or it is not JSON.
export function readStored(where: Where, key: string): unknown {
  try {
    return JSON.parse(where().getItem(key) || "null");
  } catch (error) {
    return null;
  }
}

// `value` kept under `key`; null takes it out.
export function writeStored(where: Where, key: string, value: unknown): void {
  try {
    if (value === null) where().removeItem(key);
    else where().setItem(key, JSON.stringify(value));
  } catch (error) {
    /* blocked or full: what is not kept is a disappointment, not a stop */
  }
}
