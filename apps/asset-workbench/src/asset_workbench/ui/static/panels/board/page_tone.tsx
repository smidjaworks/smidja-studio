// The page editor's text with its marks toned down (page.tsx): a layer under the textarea draws
// the same text line for line, the marks of markdown in a quieter colour. Only colours change,
// never the weight or the slant, so it wraps as the textarea does. A colour is underlined in
// itself, drawn behind the text, so it takes no room.

import type { ComponentChildren, JSX } from "preact";
import { HEX } from "../../lib/markdown.js";

const INLINE = /(\*\*[^*\n]+\*\*|~~[^~\n]+~~|`[^`\n]+`|\[\[[^\]\n]+\]\]|\[[^\]\n]+\]\([^)\n]*\)|\*[^*\s][^*\n]*\*|(?<!\w)_[^_\n]+_(?!\w))/g;
const mark = (text: string): JSX.Element => <span class="t-mark">{text}</span>;

// One inline mark's text, its marks toned down.
function toned(found: string): ComponentChildren[] {
  if (found.startsWith("**")) return [mark("**"), <span class="t-strong">{found.slice(2, -2)}</span>, mark("**")];
  if (found.startsWith("~~")) return [mark("~~"), <span class="t-struck">{found.slice(2, -2)}</span>, mark("~~")];
  if (found.startsWith("`")) {
    const hex = found.slice(1, -1);
    return [HEX.test(hex) ? <span class="t-code t-hex" style={`--swatch:${hex}`}>{found}</span> : <span class="t-code">{found}</span>];
  }
  if (found.startsWith("[[")) return [mark("[["), <span class="t-link">{found.slice(2, -2)}</span>, mark("]]")];
  if (found.startsWith("[")) {
    const at = found.indexOf("](");
    return [mark("["), <span class="t-link">{found.slice(1, at)}</span>, mark(found.slice(at))];
  }
  return [mark(found[0]), <span class="t-em">{found.slice(1, -1)}</span>, mark(found.slice(-1))];
}

// A line's words with their inline marks toned down.
function inline(text: string): ComponentChildren[] {
  const out: ComponentChildren[] = [];
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    const found = match[0];
    const at = match.index ?? 0;
    if (at > last) out.push(text.slice(last, at));
    out.push(...toned(found));
    last = at + found.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

// One line outside a code fence, its marks toned down.
function lineOf(line: string): ComponentChildren {
  let match: RegExpExecArray | null;
  if ((match = /^(#{1,6}\s+)(.*)$/.exec(line))) return [mark(match[1]), <span class="t-head">{inline(match[2])}</span>];
  if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) return mark(line);
  if ((match = /^(\s*(?:[-*+]|\d+\.)\s+)(\[[ xX]\]\s+)?(.*)$/.exec(line))) {
    return [mark(match[1] + (match[2] || "")), match[2] && /x/i.test(match[2]) ? <span class="t-done">{match[3]}</span> : inline(match[3])];
  }
  if ((match = /^(\s*>\s?)(.*)$/.exec(line))) return [mark(match[1]), inline(match[2])];
  return inline(line);
}

// The text as the toned layer draws it: a div per line.
export function toneOf(text: string): JSX.Element[] {
  let isFenced = false;
  return text.split("\n").map((line, i) => {
    let body: ComponentChildren;
    if (/^\s*```/.test(line)) { isFenced = !isFenced; body = mark(line); }
    else if (isFenced) body = <span class="t-code">{line}</span>;
    else body = lineOf(line);
    return <div key={i}>{body}{line ? "" : "​"}</div>;
  });
}
