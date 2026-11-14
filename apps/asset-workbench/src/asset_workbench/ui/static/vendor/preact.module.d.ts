// What the page uses of preact.module.js (preact 11.2.0), declared by hand
// because the vendored file is minified and ships no types. The JSX namespace (what TSX
// checks an element's attributes against) is preact's own, vendored as jsx.d.ts, and each
// element's attributes with it, as dom.d.ts (re-exported here, as preact's index does).

import { JSXInternal } from "./jsx.js";

export * from "./dom.js";

export import JSX = JSXInternal;

export type Key = string | number;

export interface VNode<P = {}> {
  type: string | ComponentType<P>;
  props: P & { children?: ComponentChildren };
  key: Key | undefined;
}

export type ComponentChild = VNode<any> | object | string | number | bigint | boolean | null | undefined;
export type ComponentChildren = ComponentChild[] | ComponentChild;

export type FunctionComponent<P = {}> = (props: P & { children?: ComponentChildren }) => ComponentChild;

export class Component<P = {}, S = {}> {
  constructor(props?: P, context?: any);
  props: P & { children?: ComponentChildren };
  state: S;
  setState(update: Partial<S> | ((state: S, props: P) => Partial<S> | null)): void;
  forceUpdate(): void;
  render(props?: P, state?: S): ComponentChild;
}

export type ComponentType<P = {}> = FunctionComponent<P> | (new (props: P) => Component<P, any>);

export interface RefObject<T> { current: T }
export type Ref<T> = RefObject<T | null> | ((instance: T | null) => void) | null;

export interface Context<T> {
  Provider: FunctionComponent<{ value: T }>;
  Consumer: FunctionComponent<{ children: (value: T) => ComponentChildren }>;
}

export function h(type: string | ComponentType<any>, props?: Record<string, any> | null, ...children: ComponentChildren[]): VNode<any>;
export const createElement: typeof h;
export function render(vnode: ComponentChild, parent: Element | DocumentFragment): void;
export function hydrate(vnode: ComponentChild, parent: Element | DocumentFragment): void;
export function cloneElement(vnode: VNode<any>, props?: Record<string, any> | null, ...children: ComponentChildren[]): VNode<any>;
export function createContext<T>(defaultValue: T): Context<T>;
export function createRef<T = any>(): RefObject<T | null>;
export function isValidElement(value: any): value is VNode<any>;
export function toChildArray(children: ComponentChildren): ComponentChild[];
export const Fragment: FunctionComponent<{}>;
export const options: Record<string, any>;

// What jsx.d.ts reads from the package's index.
export interface Attributes {
  key?: Key | undefined;
  jsx?: boolean | undefined;
}
export interface ClassAttributes<T> extends Attributes {
  ref?: Ref<T>;
}
export interface PreactDOMAttributes {
  children?: ComponentChildren;
  dangerouslySetInnerHTML?: { __html: string };
}
