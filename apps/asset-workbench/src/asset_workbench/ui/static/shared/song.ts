// A song's lyrics read for what they hold (MiniMax Music 3): its sections, from the `[verse]`
// style tags each on a line of their own, and how many lines are sung. A track with none sung
// is instrumental. The prompts step, the gallery's track tiles and the viewer all read them so.

const TAG = /^\s*\[([^\]]+)\]\s*$/;

type Lyrics = string | null | undefined;

// The song's sections, in order (`[verse]` -> "verse").
export const sectionsOf = (lyrics: Lyrics): string[] =>
  (lyrics || "").split("\n")
    .map((line) => TAG.exec(line))
    .filter((match): match is RegExpExecArray => match !== null)
    .map((match) => match[1].trim().toLowerCase());

// How many lines are sung: those that are not a tag.
export const sungLines = (lyrics: Lyrics): number =>
  (lyrics || "").split("\n").filter((line) => line.trim() && !TAG.test(line)).length;

export const isSung = (lyrics: Lyrics): boolean => sungLines(lyrics) > 0;

export type LyricsBlock = { tag: string | null; lines: string[] };

// The lyrics as [{tag, lines}] blocks, for reading: the lines before any tag have no tag.
export function blocksOf(lyrics: Lyrics): LyricsBlock[] {
  const blocks: LyricsBlock[] = [];
  for (const line of (lyrics || "").split("\n")) {
    const match = TAG.exec(line);
    if (match) blocks.push({ tag: match[1].trim().toLowerCase(), lines: [] });
    else if (line.trim()) {
      if (!blocks.length) blocks.push({ tag: null, lines: [] });
      blocks[blocks.length - 1].lines.push(line.trim());
    }
  }
  return blocks;
}
