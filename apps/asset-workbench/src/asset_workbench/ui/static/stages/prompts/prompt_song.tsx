// A song on the prompts step, for a music pipeline (MiniMax Music 3): its prompt is the caption
// (style, voice, arrangement) and its lyrics travel beside it, section tags such as `[verse]`
// each on a line of their own. The row shows the caption on one line and the song's sections
// as chips; editing it opens caption and lyrics as two tabs, with a strip that inserts a tag.

import type { JSX } from "preact";
import { useRef, useState } from "../../vendor/hooks.module.js";
import { Segmented } from "../../ui/toggles.js";
import { sectionsOf, sungLines } from "../../shared/song.js";
import { TextArea } from "../../ui/fields.js";
import { t, tn, w } from "../../lib/i18n.js";

// The section tags Music 3 knows, in the order a song usually runs.
export const SONG_TAGS = ["intro", "verse", "pre-chorus", "chorus", "bridge", "hook", "inst", "solo", "outro"];

// What the writer is given for a music target: an idea, the person's own lyrics, or nothing to sing.
export const SONG_MODES: Array<[string, string, string]> = [
  ["idea", w("an idea"), w("the writer makes up the words")],
  ["lyrics", w("my lyrics"), w("the anchor is your lyrics: kept word for word, only their tags repaired")],
  ["instrumental", w("instrumental"), w("no singing: lyrics of section tags only")],
];

// The line under a song's caption: its sections as chips, and whether anything is sung.
export function SongLine({ lyrics }: { lyrics: string | null | undefined }): JSX.Element | null {
  const sections = sectionsOf(lyrics);
  const sung = sungLines(lyrics);
  if (!sections.length && !sung) return null;
  return <div class="song-line">
    {sections.map((section, i) => <span class="song-sec" key={i}>{section}</span>)}
    <span class="hint">{sung ? tn(sung, "{n} line sung", "{n} lines sung") : t("instrumental")}</span>
  </div>;
}

// `lyrics` with `[tag]` on a line of its own at `at`; and where the cursor goes after it.
function withTag(lyrics: string, at: number, tag: string): { text: string; end: number } {
  const before = lyrics.slice(0, at);
  const after = lyrics.slice(at);
  const line = `${before && !before.endsWith("\n") ? "\n" : ""}[${tag}]\n`;
  return { text: before + line + after.replace(/^\n/, ""), end: (before + line).length };
}

type SongEditorProps = {
  caption: string;
  lyrics: string | null | undefined;
  onCaption: (caption: string) => void;
  onLyrics: (lyrics: string) => void;
};

// Caption and lyrics as two tabs. A tag from the strip goes in on a line of its own, at the cursor.
export function SongEditor({ caption, lyrics, onCaption, onLyrics }: SongEditorProps): JSX.Element {
  const [tab, setTab] = useState("caption");
  const area = useRef<HTMLTextAreaElement | null>(null);
  const handleInsert = (tag: string) => {
    const text = lyrics || "";
    const { text: next, end } = withTag(text, area.current ? area.current.selectionStart : text.length, tag);
    onLyrics(next);
    requestAnimationFrame(() => {
      if (!area.current) return;
      area.current.focus();
      area.current.setSelectionRange(end, end);
    });
  };
  return <div class="song-editor stack gap-8">
    <Segmented label={t("caption or lyrics")} value={tab} onChange={setTab}
      options={[["caption", t("caption")], ["lyrics", t("lyrics")]]} />
    {tab === "caption"
      ? <TextArea bare label={t("caption")} value={caption} onInput={(event) => onCaption(event.currentTarget.value)}
          placeholder={t("genre and mood, then the voice, then the instruments and how it builds")} />
      : <><div class="song-tags" role="group" aria-label={t("insert a section")}>
          {SONG_TAGS.map((tag) => <button type="button" class="btn text small" key={tag} onClick={() => handleInsert(tag)}>[{tag}]</button>)}
        </div>
        <TextArea bare inputRef={area} label={t("lyrics")} className="song-lyrics" value={lyrics || ""} onInput={(event) => onLyrics(event.currentTarget.value)}
          placeholder={t("[verse]\nthe words, a line each\n[chorus]\n…")} /></>}
  </div>;
}
