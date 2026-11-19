"""What a measure, a normalise or a resize refuses."""

from __future__ import annotations


class SizeError(ValueError):
    """A setting or a set this tool cannot work with.

    ``SizeError("size.out_of_range", "{field} must be between {low} and {high}, not {value}", ...)``:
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
