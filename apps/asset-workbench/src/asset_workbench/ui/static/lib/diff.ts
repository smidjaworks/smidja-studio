// What changed between two texts, word by word: the parts of `after` that are new, the parts of
// `before` that are gone, and the rest. Each part is { kind: "same" | "add" | "del", text }.
// Spacing is not compared (a saved prompt has it collapsed), so words are joined by one space.

export type DiffKind = "same" | "add" | "del";
export type DiffPart = { kind: DiffKind; text: string };

const wordsOf = (text: string): string[] => text.split(/\s+/).filter(Boolean);

// The longest common subsequence's lengths: `table[i][j]` is how many words `before` from `i`
// and `after` from `j` share in order. Prompts are a few hundred words at most.
function commonLengths(beforeWords: string[], afterWords: string[]): number[][] {
  const table = Array.from({ length: beforeWords.length + 1 }, () => new Array<number>(afterWords.length + 1).fill(0));
  for (let i = beforeWords.length - 1; i >= 0; i--) {
    for (let j = afterWords.length - 1; j >= 0; j--) {
      table[i][j] = beforeWords[i] === afterWords[j]
        ? table[i + 1][j + 1] + 1
        : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  return table;
}

// A word onto the parts: joined to the last part when it is the same kind.
function pushWord(parts: DiffPart[], kind: DiffKind, word: string): void {
  const last = parts[parts.length - 1];
  if (last && last.kind === kind) last.text += " " + word;
  else parts.push({ kind, text: word });
}

export function diffWords(before: string, after: string): DiffPart[] {
  const beforeWords = wordsOf(before);
  const afterWords = wordsOf(after);
  const table = commonLengths(beforeWords, afterWords);
  const parts: DiffPart[] = [];
  let i = 0;
  let j = 0;
  while (i < beforeWords.length || j < afterWords.length) {
    const isSame = i < beforeWords.length && j < afterWords.length && beforeWords[i] === afterWords[j];
    if (isSame) { pushWord(parts, "same", beforeWords[i]); i++; j++; }
    else if (j < afterWords.length && (i === beforeWords.length || table[i][j + 1] >= table[i + 1][j])) { pushWord(parts, "add", afterWords[j]); j++; }
    else { pushWord(parts, "del", beforeWords[i]); i++; }
  }
  return parts;
}
