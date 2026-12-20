// The batch viewer: what one "rendered" row in the activity rail produced. The
// event carries the ids of its images; the images themselves are held in memory
// by the server, so after a restart the ids may no longer resolve and the
// dialog says so rather than showing an empty grid.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import * as api from "../../lib/api.js";
import { useBanner } from "../../ui/banner.js";
import { ImageTile } from "../../shared/imagetile.js";
import { Lightbox } from "../../shared/lightbox.js";
import { renderSubject } from "../../shared/make_list.js";
import { EmptyState, Loading } from "../../ui/empty.js";
import { IconImage } from "../../ui/icons.js";
import { tagsOf } from "../../shared/filter_bar.js";
import { useMarked } from "../../shared/marks.js";
import { t } from "../../lib/i18n.js";

type Image = Answer<"listRenders">["images"][number];
// The rendered event's fields the viewer reads.
export type BatchEvent = { image_ids?: string[]; workflow?: string | null };

// The batch's images still in the server's memory (null while asking), and their marks.
function useBatchImages(event: BatchEvent) {
  const [images, setImages] = useState<Image[] | null>(null);
  const marked = useMarked(images || [], setImages, api.generate.mark, useBanner());
  useEffect(() => {
    const wanted = new Set(event.image_ids || []);
    api.generate
      .images()
      .then((answer) => setImages(answer.images.filter((image) => wanted.has(image.id))))
      .catch(() => setImages([]));
  }, [event]);
  return { images, marked };
}

type BatchGridProps = { images: Image[] | null; onOpen: (index: number) => void; onStar: (image: Image) => void };

function BatchGrid({ images, onOpen, onStar }: BatchGridProps): JSX.Element {
  if (images === null) return <Loading inline>{t("reading the renders…")}</Loading>;
  if (images.length === 0) {
    return (
      <EmptyState inline icon={IconImage} title={t("these renders are no longer in memory")}>{t("The images are held only while the workbench is running. Anything you kept is in assets.")}</EmptyState>
    );
  }
  return (
    <div class="gallery-grid">
      {images.map((image, index) => (
        <ImageTile key={image.id} item={image} src={api.generate.thumbUrl(image.id, 320)} playSrc={api.generate.imageUrl(image.id)}
          className="static" onClick={() => onOpen(index)} onStar={() => onStar(image)} />
      ))}
    </div>
  );
}

type BatchViewProps = { event: BatchEvent; onClose: () => void };

// A grid of the batch to look at, one height (a chooser's), so it scrolls and the foot stays; closing is all it commits.
export function BatchView({ event, onClose }: BatchViewProps): JSX.Element {
  const { images, marked } = useBatchImages(event);
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const total = (event.image_ids || []).length;
  return (
    <Dialog size="chooser" label={t("rendered {n}", { n: total })} onClose={onClose}>
      <DialogHeader title={`${t("rendered {n}", { n: total })} · ${event.workflow || ""}`} onClose={onClose} />
      <div class="dialog-body">
        <BatchGrid images={images} onOpen={setOpenIndex}
          onStar={(image) => marked.apply([image.id], { starred: !image.starred })} />
      </div>
      <DialogFoot onCancel={onClose} cancelLabel={t("close")} />
      {openIndex !== null && images && <Lightbox
        items={images.map((image) => ({ ...image, src: api.generate.imageUrl(image.id) }))}
        index={openIndex} onIndex={setOpenIndex} onClose={() => setOpenIndex(null)}
        onMark={(item, change) => marked.apply([item.id], change)}
        makeOf={(item) => ({ subjects: [renderSubject(item)] })}
        knownTags={[...new Set(images.flatMap(tagsOf))]} />}
    </Dialog>
  );
}
