"""The review stage: which generated images the user is keeping.

It holds nothing but a set of image ids -- the images themselves live in the
generate stage -- and answers which of them are kept. Saving the kept set to
the library is the save flow's job.
"""

from __future__ import annotations


class ReviewStage:
    """The kept-image bookkeeping for one project."""

    def __init__(self) -> None:
        self.kept: set[str] = set()

    def keep(self, image_id: str, keep: bool = True) -> None:
        if keep:
            self.kept.add(image_id)
        else:
            self.kept.discard(image_id)

    def keep_all(self, image_ids: list[str], keep: bool = True) -> None:
        """Keep, or with ``keep=False`` discard, every one of ``image_ids`` at once."""
        if keep:
            self.kept.update(image_ids)
        else:
            self.kept.difference_update(image_ids)

    def clear(self) -> None:
        self.kept.clear()

    def kept_images(self, images: list[dict]) -> list[dict]:
        """The kept subset of ``images``, in their original order."""
        return [image for image in images if image["id"] in self.kept]

    @property
    def count(self) -> int:
        return len(self.kept)
