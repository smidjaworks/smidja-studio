// Putting a picture a shelf offers where the place takes it (the board, a level): a kept one by its
// id, a file read and sent. `ask` is the place's own: it sends the picture, puts what comes back at
// `spot` (null: where the place likes), says a failure and answers whether it was put, so only a
// picture that landed is remembered as used.
//
//   const { putKept, putFile } = usePicturePuts(ask);

import { useBanner } from "../ui/banner.js";
import type { Point } from "../lib/pointer.js";
import { readImageFile } from "./picker.js";
import { pictureSource, rememberPicture } from "./picturepicker.js";
import type { PictureSource } from "./picturepicker.js";

type AskPicture = (source: PictureSource, spot: Point | null) => Promise<boolean>;

export function usePicturePuts(ask: AskPicture) {
  const showBanner = useBanner();
  const putKept = (thing: { kind: string; id: string }, spot: Point | null = null): void => {
    ask(pictureSource({ ...thing, name: "" }), spot).then((isPut) => { if (isPut) rememberPicture(thing); });
  };
  const putFile = (file: File): void => {
    readImageFile(file).then((read) => ask({ upload: { name: read.name, data: read.data } }, null)).catch((error) => showBanner.error(error));
  };
  return { putKept, putFile };
}
