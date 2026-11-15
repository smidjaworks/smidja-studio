"""The kinds one place takes, and the one check a file handed in goes through."""

from __future__ import annotations

import base64
import binascii
from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass

from .errors import BadRegistry, Reason, Refused
from .kinds import Kind, suffix_of
from .sniff import sniff


@dataclass(frozen=True)
class Checked:
    """A file that passed: its ``name`` as handed in, the ``kind`` it is, its ``data``, and
    what its bytes were ``detected`` as ("" when they did not say and the name or the
    registry's ``otherwise`` decided)."""

    name: str
    kind: Kind
    data: bytes
    detected: str

    @property
    def renamed(self) -> bool:
        """Whether the name says another kind than the one the file is (a jpeg called .png)."""
        return bool(self.kind.suffixes) and not self.kind.names(self.name)

    @property
    def filename(self) -> str:
        """The name with the suffix its kind should carry: as handed in unless ``renamed``."""
        if not self.renamed:
            return self.name
        suffix = suffix_of(self.name)
        stem = self.name[: -len(suffix)] if suffix else self.name
        return stem + self.kind.suffixes[0]


def base64_length(size: int) -> int:
    """The longest base64 text of ``size`` bytes."""
    return 4 * ((size + 2) // 3)


def _bytes(size: int) -> int:
    return size


class Registry:
    """The kinds a place takes, in the order they are asked. ``otherwise`` is the kind of a
    file that is none of them (its probe decides, or nothing does): a place that takes
    whatever its reader opens. A narrowed registry still knows every kind, so it can say a
    file is a kind that is not allowed here rather than nothing it knows."""

    def __init__(
        self,
        kinds: Iterable[Kind],
        *,
        otherwise: Kind | None = None,
        allowed: Collection[str] | None = None,
    ) -> None:
        self.kinds = tuple(kinds)
        self.otherwise = otherwise
        ids = [kind.id for kind in self.kinds]
        self.allowed = frozenset(ids if allowed is None else allowed)
        self._check(ids)

    def _check(self, ids: list[str]) -> None:
        if len(set(ids)) != len(ids):
            raise BadRegistry(f"a kind's id is listed twice: {sorted(ids)}")
        if unknown := self.allowed - set(ids):
            raise BadRegistry(f"no kind {sorted(unknown)}")
        suffixes = [suffix for kind in self.kinds for suffix in kind.suffixes]
        if len(set(suffixes)) != len(suffixes):
            raise BadRegistry(f"a suffix names two kinds: {sorted(suffixes)}")
        if bad := [s for s in suffixes if not s.startswith(".") or s != s.lower()]:
            raise BadRegistry(f"a suffix is lower case with its dot: {bad}")

    # ---- what it holds --------------------------------------------------------------------------

    def get(self, kind_id: str) -> Kind:
        """The kind ``kind_id``; ``KeyError`` when the registry holds none."""
        for kind in self.kinds:
            if kind.id == kind_id:
                return kind
        raise KeyError(kind_id)

    def named(self, filename: str) -> Kind | None:
        """The kind ``filename``'s suffix says, allowed here or not."""
        return next((kind for kind in self.kinds if kind.names(filename)), None)

    def allows(self, kind: Kind) -> bool:
        """Whether a file of ``kind`` is taken here."""
        return kind is self.otherwise or kind.id in self.allowed

    def suffixes(self) -> tuple[str, ...]:
        """The suffixes of the kinds allowed here, for a file chooser or a sentence."""
        return tuple(s for kind in self.kinds if self.allows(kind) for s in kind.suffixes)

    # ---- other registries from it ---------------------------------------------------------------

    def only(self, *ids: str, media: str | Collection[str] | None = None) -> Registry:
        """This registry allowing only the kinds named, or of ``media`` (one word or several),
        among those it allows now."""
        medias = {media} if isinstance(media, str) else set(media or ())
        if unknown := set(ids) - {kind.id for kind in self.kinds}:
            raise BadRegistry(f"no kind {sorted(unknown)}")
        keep = {
            kind.id
            for kind in self.kinds
            if kind.id in self.allowed and (kind.id in ids or kind.media in medias)
        }
        return Registry(self.kinds, otherwise=self.otherwise, allowed=keep)

    def extended(self, *kinds: Kind) -> Registry:
        """This registry with more kinds, each allowed."""
        return Registry(
            (*self.kinds, *kinds),
            otherwise=self.otherwise,
            allowed=self.allowed | {kind.id for kind in kinds},
        )

    # ---- the check ------------------------------------------------------------------------------

    def check(self, name: str, data: bytes) -> Checked:
        """``data`` handed in as ``name``, as the kind it is; ``Refused`` says why not."""
        self._sized(name, len(data), _bytes)
        if not data:
            raise Refused(Reason.UNREADABLE, name)
        said = sniff(data) if self.kinds else []
        named = self.named(name)
        found = self._found(said, named)
        kind = found or (named if named is not None and named.by_name else None) or self.otherwise
        judged = kind or named
        if judged is None:
            raise Refused(Reason.NOT_ACCEPTED, name)
        if not self.allows(judged):
            raise Refused(Reason.NOT_ALLOWED, name, judged)
        if not judged.fits(len(data)):
            raise Refused(Reason.TOO_LARGE, name, judged, judged.max_bytes)
        if kind is None:
            raise Refused(Reason.MISMATCH, name, named)
        if kind.probe is not None and not kind.probe(data):
            raise Refused(Reason.PROBE_FAILED, name, kind)
        detected = next((word for word in said if word in kind.content), "")
        return Checked(name, kind, data, detected)

    def check_base64(self, name: str, text: str) -> Checked:
        """``check`` for a file sent as base64 text; text longer than the limit allows is
        refused before it is decoded."""
        self._sized(name, len(text), base64_length)
        try:
            data = base64.b64decode(text, validate=True)
        except (binascii.Error, ValueError):
            raise Refused(Reason.UNREADABLE, name) from None
        return self.check(name, data)

    def _sized(self, name: str, size: int, scale: Callable[[int], int]) -> None:
        """Refuse what is too large whatever it is, before it is read: past the limit of the
        kind its name says, or past every kind's when its name says none. ``scale`` turns a
        limit in bytes into the unit ``size`` is in."""
        named = self.named(name)
        if named is not None:
            if named.max_bytes is not None and size > scale(named.max_bytes):
                reason = Reason.TOO_LARGE if self.allows(named) else Reason.NOT_ALLOWED
                raise Refused(reason, name, named, named.max_bytes if self.allows(named) else None)
            return
        taken = [k for k in (*self.kinds, self.otherwise) if k is not None and self.allows(k)]
        limits = [kind.max_bytes for kind in taken]
        known = [limit for limit in limits if limit is not None]
        if known and len(known) == len(limits) and size > scale(max(known)):
            raise Refused(Reason.TOO_LARGE, name, None, max(known))

    def _found(self, said: list[str], named: Kind | None) -> Kind | None:
        """The kind the bytes are: the one the name says when the sniff agrees, else the
        first kind that answers the likeliest thing the sniff said."""
        if named is not None and any(word in named.content for word in said):
            return named
        for word in said:
            for kind in self.kinds:
                if word in kind.content:
                    return kind
        return None
