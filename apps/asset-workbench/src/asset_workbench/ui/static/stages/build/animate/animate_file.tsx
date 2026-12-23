// "preview file" under animate's editor: a gif, apng or webp of a saved animation, a separate,
// optional file (for assets and for sharing). Its knobs only shape that file and are remembered
// between visits; the timing comes from the atlas. The scene shapes its composed file with the
// same knobs (canvas MLVWGWDS26dGAm4NevsYAT, U): there it has no write button of its own, since
// the scene's save writes it.

import type { JSX } from "preact";
import { NumberField, TextField } from "../../../ui/fields.js";
import { Switch } from "../../../ui/toggles.js";
import { Select } from "../../../ui/select.js";
import type { AnimRow, FileKnobs } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

type SetKnob = (name: keyof FileKnobs, value: FileKnobs[keyof FileKnobs]) => void;
type Value = { currentTarget: { value: string } };

type PreviewFileProps = {
  knobs: FileKnobs;
  set: SetKnob;
  item?: AnimRow | null;
  dirty?: boolean;
  // Writes the file; none, and there is no button.
  onWrite?: (() => void) | null;
};

export function PreviewFile({ knobs, set, item = null, dirty = false, onWrite = null }: PreviewFileProps): JSX.Element {
  return (
    <details class="anim-file">
      <summary>{t("preview file")}{item ? ` · ${item.name}` : ""}</summary>
      <div class="knobs">
        <Select label={t("format")} title={t("gif, apng or webp")} value={knobs.format}
          options={["gif", "apng", "webp"]}
          onChange={(e: Value) => set("format", e.currentTarget.value)} />
        <NumberField label={t("scale")} title={t("resize by a factor, e.g. 0.5")} step="0.1"
          value={knobs.scale} placeholder="1"
          onInput={(e) => set("scale", e.currentTarget.value)} />
        <TextField label={t("resize")} title={t("resize to an exact size, as WxH")}
          value={knobs.resize} placeholder="WxH"
          onInput={(e: Value) => set("resize", e.currentTarget.value)} />
        <Select label={t("resample")} title={t("nearest keeps pixel art crisp")} value={knobs.resample}
          options={["nearest", "bilinear", "bicubic", "lanczos"]}
          onChange={(e: Value) => set("resample", e.currentTarget.value)} />
        <TextField label={t("background")} title={t("fill colour: none, #rrggbb[aa], a colour name, or r,g,b[,a]")}
          value={knobs.background}
          onInput={(e: Value) => set("background", e.currentTarget.value)} />
        {knobs.format === "gif" && <FormatKnobs knobs={knobs} set={set} format="gif" />}
        {knobs.format === "webp" && <FormatKnobs knobs={knobs} set={set} format="webp" />}
        {onWrite && <WriteButton format={knobs.format} item={item} dirty={dirty} onWrite={onWrite} />}
      </div>
    </details>
  );
}

// Writing the preview file of a saved animation; not while it is changed, nor of one in parts.
function WriteButton({ format, item, dirty, onWrite }: { format: string; item: AnimRow | null; dirty: boolean; onWrite: () => void }): JSX.Element {
  return (
    <button type="button" class="btn tonal" disabled={!item || dirty || !!item.parts} onClick={onWrite}
      title={item && item.parts ? t("it is kept in parts (start, loop, end): its loop has no single file")
        : !item || dirty ? t("save it to the sheet first") : t("encode this animation as a file, for assets and for sharing")}>
      {t("write {format} file", { format })}</button>
  );
}

// The knobs only one format has: a gif's palette, a webp's compression.
function FormatKnobs({ knobs, set, format }: { knobs: FileKnobs; set: SetKnob; format: "gif" | "webp" }): JSX.Element {
  if (format === "gif") {
    return (
      <>
        <NumberField label={t("colours")} title={t("gif palette size")} min="2" max="256" value={knobs.colors}
          onInput={(e) => set("colors", e.currentTarget.value)} />
        <Switch label={t("dither")} title={t("dither the gif palette")} checked={knobs.dither}
          onChange={(e) => set("dither", (e.currentTarget as HTMLInputElement).checked)} />
      </>
    );
  }
  return (
    <>
      <Switch label={t("lossless")} title={t("webp: compress losslessly")} checked={knobs.lossless}
        onChange={(e) => set("lossless", (e.currentTarget as HTMLInputElement).checked)} />
      <NumberField label={t("quality")} title={t("webp quality when not lossless")} min="0" max="100"
        value={knobs.quality} onInput={(e) => set("quality", e.currentTarget.value)} />
    </>
  );
}
