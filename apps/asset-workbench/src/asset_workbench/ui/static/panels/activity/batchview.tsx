// The batch viewer: what one "rendered" row in the activity rail produced. The
// event carries the ids of its images; the images themselves are held in memory
// by the server, so after a restart the ids may no longer resolve and the
// dialog says so rather than showing an empty grid.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { useBanner } from "../../ui/banner.js";
import { ImageTile } from "../../shared/imagetile.js";
import { Lightbox } from "../../shared/lightbox.js";
import { renderSubject } from "../../shared/make_list.js";
import { CouldNotLoad, EmptyState, Loading } from "../../ui/empty.js";
import { IconImage } from "../../ui/icons.js";
import { tagsOf } from "../../shared/filter_bar.js";
import { useMarked } from "../../shared/marks.js";
import { t } from "../../lib/i18n.js";

type Image = Answer<"listRenders">["images"][number];
// The rendered event's fields the viewer reads.
export type BatchEvent = { image_ids?: string[]; workflow?: string | null };

// The batch's images still in the server's memory (null while asking), why they could not be
// read, and their marks.
function useBatchImages(event: BatchEvent) {
  const { answer: images, setAnswer: setImages, error, reload } = useAnswer<Image[]>(() => {
    const wanted = new Set(event.image_ids || []);
    return api.generate.images().then((answer) => answer.images.filter((image) => wanted.has(image.id)));
  }, [event]);
  const marked = useMarked(images || [], setImages, api.generate.mark, useBanner());
  return { images, error, reload, marked };
}

type BatchGridProps = { batch: ReturnType<typeof useBatchImages>; onOpen: (index: number) => void; onStar: (image: Image) => void };

function BatchGrid({ batch, onOpen, onStar }: BatchGridProps): JSX.Element {
  const { images, error, reload } = batch;
  if (error && images === null) return <CouldNotLoad inline title={t("the renders could not be read")} error={error} onRetry={reload} />;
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
  const batch = useBatchImages(event);
  const { images, marked } = batch;
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const total = (event.image_ids || []).length;
  return (
    <Dialog size="chooser" label={t("rendered {n}", { n: total })} onClose={onClose}>
      <DialogHeader title={t("rendered {n}", { n: total })} onClose={onClose} />
      <div class="dialog-body">
        <BatchGrid batch={batch} onOpen={setOpenIndex}
          onStar={(image) => marked.apply([image.id], { starred: !image.starred })} />
      </div>
      <DialogFoot outcome={event.workflow || ""} onCancel={onClose} cancelLabel={t("close")} />
      {openIndex !== null && images && <Lightbox
        items={images.map((image) => ({ ...image, src: api.generate.imageUrl(image.id) }))}
        index={openIndex} onIndex={setOpenIndex} onClose={() => setOpenIndex(null)}
        onMark={(item, change) => marked.apply([item.id], change)}
        makeOf={(item) => ({ subjects: [renderSubject(item)] })}
        knownTags={[...new Set(images.flatMap(tagsOf))]} />}
    </Dialog>
  );
}
