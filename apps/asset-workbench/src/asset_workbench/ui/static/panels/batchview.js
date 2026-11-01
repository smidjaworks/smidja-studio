"use strict";

// The batch viewer: what one "rendered" row in the activity rail produced. The
// event carries the ids of its images; the images themselves are held in memory
// by the server, so after a restart the ids may no longer resolve and the
// dialog says so rather than showing an empty grid.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { ImageTile } from "../shared/imagetile.js";
import { Lightbox } from "../shared/lightbox.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconImage } from "../ui/icons.js";
import { tagsOf } from "../shared/filter_bar.js";
import { useMarked } from "../shared/marks.js";

export function BatchView({ event, onClose }) {
  const [images, setImages] = useState(null);
  const [open, setOpen] = useState(null);
  const marked = useMarked(images || [], setImages, api.generate.mark, useBanner());

  useEffect(() => {
    const wanted = new Set(event.image_ids || []);
    api.generate
      .images()
      .then((d) => setImages(d.images.filter((img) => wanted.has(img.id))))
      .catch(() => setImages([]));
  }, [event]);

  const total = (event.image_ids || []).length;

  return html`<${Dialog} label=${`rendered ${total}`} onClose=${onClose}>
      <${DialogHeader} title=${`rendered ${total} · ${event.workflow || ""}`} onClose=${onClose} />
      <div class="dialog-body">
        ${images === null
          ? html`<${Loading} inline>reading the renders…<//>`
          : images.length === 0
          ? html`<${EmptyState} inline icon=${IconImage} title="these renders are no longer in memory">The images are held only while the
              workbench is running. Anything you kept is in assets.<//>`
          : html`<div class="gallery-grid">
              ${images.map(
                (img) => html`<${ImageTile} key=${img.id} item=${img} src=${api.generate.thumbUrl(img.id, 320)} playSrc=${api.generate.imageUrl(img.id)}
                  className="static" onClick=${() => setOpen(images.indexOf(img))}
                  onStar=${() => marked.apply([img.id], { starred: !img.starred })} />`
              )}
            </div>`}
      </div>
    ${open !== null && images && html`<${Lightbox}
      items=${images.map((img) => ({ ...img, src: api.generate.imageUrl(img.id) }))}
      index=${open} onIndex=${setOpen} onClose=${() => setOpen(null)}
      onMark=${(item, change) => marked.apply([item.id], change)}
      knownTags=${[...new Set(images.flatMap(tagsOf))]} />`}
  </${Dialog}>`;
}
