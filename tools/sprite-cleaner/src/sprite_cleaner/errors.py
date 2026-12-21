"""What a clean refuses."""

from __future__ import annotations


class CleanError(ValueError):
    """A setting this tool cannot work with.

    A ``ValueError`` that also carries a stable ``code``, the sentence's ``template`` and its
    ``params``, so a caller that says its refusals in its own words keeps the code and the values.
    """

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)
