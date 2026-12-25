// What the unit tests use of Node's test runner, so the type check needs no package of types.

declare module "node:test" {
  export function test(name: string, run: () => void | Promise<void>): void;
  export function beforeEach(run: () => void): void;
  export function afterEach(run: () => void): void;
}

declare module "node:assert/strict" {
  const assert: {
    (value: unknown, message?: string): asserts value;
    equal<T>(actual: T, expected: NoInfer<T>, message?: string): void;
    notEqual<T>(actual: T, expected: NoInfer<T>, message?: string): void;
    deepEqual<T>(actual: T, expected: NoInfer<T>, message?: string): void;
    notDeepEqual<T>(actual: T, expected: NoInfer<T>, message?: string): void;
    rejects(promise: Promise<unknown>, expected?: unknown): Promise<void>;
  };
  export default assert;
}

declare function setImmediate(run: () => void): void;
