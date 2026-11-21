// A picture read into an <img> the page can draw from (a canvas, its pixels, its size): as a promise
// for a one-off read, and as a hook that follows a url and drops what an older one loaded.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t } from "./i18n.js";

// The picture at `url` once it has loaded; rejects when it cannot be read.
export function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error(t("the picture could not be read")));
    image.src = url;
  });
}

// The picture at `url` once loaded; null until then, for no url, and while a new url loads (never
// the picture an older one asked for). `onError` hears a picture that cannot be read.
export function useLoadedImage(url: string | null | undefined, onError?: (error: Error) => void): HTMLImageElement | null {
  const [loaded, setLoaded] = useState<{ url: string; image: HTMLImageElement } | null>(null);
  const latestOnError = useRef(onError);
  latestOnError.current = onError;
  useEffect(() => {
    if (!url) return undefined;
    let isCurrent = true;
    loadImage(url)
      .then((image) => { if (isCurrent) setLoaded({ url, image }); })
      .catch((error: Error) => { if (isCurrent) latestOnError.current?.(error); });
    return () => { isCurrent = false; };
  }, [url]);
  return loaded && loaded.url === url ? loaded.image : null;
}
