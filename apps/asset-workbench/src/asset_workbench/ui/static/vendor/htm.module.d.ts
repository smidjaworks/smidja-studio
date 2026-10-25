// htm.module.js (htm 3.1.1), declared by hand. What a template holds is not
// checked: tsc sees html`...` as a call with the interpolated values as arguments.

declare const htm: {
  bind<R>(h: (type: any, props: Record<string, any> | null, ...children: any[]) => R): (strings: TemplateStringsArray, ...values: any[]) => R | R[];
};
export default htm;
