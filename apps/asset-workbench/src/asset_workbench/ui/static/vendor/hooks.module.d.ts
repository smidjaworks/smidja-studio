// hooks.module.js (preact 10.23.2 hooks), declared by hand like preact.module.d.ts.

import type { Context, RefObject } from "./preact.module.js";

export type StateUpdater<S> = (value: S | ((previous: S) => S)) => void;
type Inputs = ReadonlyArray<unknown>;
type EffectCallback = () => void | (() => void);

// A state or ref started as null or [] is typed any (any[]): it is filled later with what
// the start does not say (an element, an answer). A cast on the start narrows it:
// useRef(/** @type {HTMLInputElement | null} */ (null)).
export function useState(initial: null): [any, StateUpdater<any>];
export function useState(initial: never[]): [any[], StateUpdater<any[]>];
export function useState<S>(initial: S | (() => S)): [S, StateUpdater<S>];
export function useState<S = undefined>(): [S | undefined, StateUpdater<S | undefined>];
export function useReducer<S, A>(reducer: (state: S, action: A) => S, initial: S): [S, (action: A) => void];
export function useReducer<S, A, I>(reducer: (state: S, action: A) => S, arg: I, init: (arg: I) => S): [S, (action: A) => void];
export function useRef(initial: null): RefObject<any>;
export function useRef<T>(initial: T): RefObject<T>;
export function useRef<T = undefined>(): RefObject<T | undefined>;
export function useEffect(effect: EffectCallback, inputs?: Inputs): void;
export function useLayoutEffect(effect: EffectCallback, inputs?: Inputs): void;
export function useMemo<T>(factory: () => T, inputs: Inputs | undefined): T;
export function useCallback<T extends Function>(callback: T, inputs: Inputs): T;
export function useContext<T>(context: Context<T>): T;
export function useImperativeHandle<T>(ref: any, create: () => T, inputs?: Inputs): void;
export function useDebugValue<T>(value: T, format?: (value: T) => any): void;
export function useErrorBoundary(callback?: (error: any, errorInfo: any) => void | Promise<void>): [any, () => void];
export function useId(): string;
