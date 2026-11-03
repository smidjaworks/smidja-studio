// jsx-runtime.module.js (preact 10.23.2's jsx-runtime), declared by hand like
// preact.module.d.ts. A .tsx module never imports it: esbuild's automatic JSX runtime
// does (import { jsx } from "preact/jsx-runtime", which index.html's import map and
// tsconfig's paths both point here), and tsc reads the JSX namespace from it.

import type { Attributes, ComponentChild, ComponentChildren, ComponentType, VNode } from "./preact.module.js";
import { JSXInternal } from "./jsx.js";

export { Fragment } from "./preact.module.js";
export { JSXInternal as JSX };

type IntrinsicProps = JSXInternal.HTMLAttributes & JSXInternal.SVGAttributes & Record<string, any>;

export function jsx(type: string, props: IntrinsicProps & { children?: ComponentChild }, key?: string): VNode<any>;
export function jsx<P>(type: ComponentType<P>, props: Attributes & P & { children?: ComponentChild }, key?: string): VNode<any>;
export function jsxs(type: string, props: IntrinsicProps & { children?: ComponentChild[] }, key?: string): VNode<any>;
export function jsxs<P>(type: ComponentType<P>, props: Attributes & P & { children?: ComponentChild[] }, key?: string): VNode<any>;
export function jsxDEV(type: string, props: IntrinsicProps & { children?: ComponentChildren }, key?: string): VNode<any>;
export function jsxDEV<P>(type: ComponentType<P>, props: Attributes & P & { children?: ComponentChildren }, key?: string): VNode<any>;
