"""What a placing refuses."""

from __future__ import annotations


class PlaceError(ValueError):
    """A size, a place or a set this tool cannot work with.

    ``PlaceError("place.count", "{places} places for {frames} frames: ...", ...)``:
    a ``ValueError`` that also carries a stable ``code``, the sentence's ``template`` and its
    ``params``, so a caller that says its refusals in its own words (asset-workbench) keeps the
    code and the values and drops nothing.
    """

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)
