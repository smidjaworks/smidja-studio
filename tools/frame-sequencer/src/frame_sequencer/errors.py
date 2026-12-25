"""What a sequence refuses."""

from __future__ import annotations


class SequenceError(ValueError):
    """An order of frames this tool cannot work with.

    ``SequenceError("sequence.no_frame", "no frame {frame}: ...", frame=60)``: a ``ValueError``
    that also carries a stable ``code``, the sentence's ``template`` and its ``params``, so a
    caller that says its refusals in its own words (asset-workbench) keeps the code and the
    values and drops nothing.
    """

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)
