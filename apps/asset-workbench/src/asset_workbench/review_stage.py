"""The review stage: which generated images the user is keeping.

It holds nothing but a set of image ids -- the images themselves live in the
generate stage -- and answers which of them are kept. Saving the kept set to
the library is the save flow's job.

The ids are kept in the project's ``kept.json`` as well as in memory. Held only in
memory, they were lost whenever the studio was built again (the server restarted, the
project was closed and opened again) while the page still showed them kept: *save kept*
then found nothing, or fewer than shown, until *keep shown* sent them all again.
"""

from __future__ import annotations

import threading

from workbench_core.jsonstore import JsonFile


class ReviewStage:
    """The kept-image bookkeeping for one project; ``file`` (a list of ids) keeps it."""

    def __init__(self, file: JsonFile | None = None) -> None:
        self._file = file
        self._lock = threading.Lock()
        saved = file.read() if file is not None else []
        self.kept: set[str] = {i for i in saved if isinstance(i, str)}

    def keep(self, image_id: str, keep: bool = True) -> None:
        self.keep_all([image_id], keep)

    def keep_all(self, image_ids: list[str], keep: bool = True) -> None:
        """Keep, or with ``keep=False`` discard, every one of ``image_ids`` at once."""
        with self._lock:
            if keep:
                self.kept.update(image_ids)
            else:
                self.kept.difference_update(image_ids)
            self._save()

    def clear(self) -> None:
        with self._lock:
            self.kept.clear()
            self._save()

    def kept_images(self, images: list[dict]) -> list[dict]:
        """The kept subset of ``images``, in their original order."""
        return [image for image in images if image["id"] in self.kept]

    @property
    def count(self) -> int:
        return len(self.kept)

    def _save(self) -> None:
        if self._file is not None:
            self._file.write(sorted(self.kept))
