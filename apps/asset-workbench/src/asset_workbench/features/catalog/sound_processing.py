"""What is done to a sound once it is made (cut, faded, brought to a level, made to loop), done anew
when somebody chooses otherwise.

It never needs the model: every take keeps its original, and the voice server makes the finished
file of it at once. So a sound does not go stale by it, and all its takes follow, the ones put aside
too. A take that has its track among the assets has that track's file follow, under the same id, so
whatever plays the track plays the new sound.

All of it happens or none: the server is asked first, for every take, and what it says no to refuses
the whole; the files are put back when the rows could not be written.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

from sqlmodel import Session
from workbench_voice import Processed, SmidjaVoice, VoiceFailed
from workbench_voice import Processing as Asked

from sprite_workbench.web.errors import Gone, Refusal
from workbench_fs import write_atomic_bytes

from ... import clock
from ...catalog.repository import CatalogRepository
from ...catalog.repository.library import LibraryRepository
from ...catalog.repository.sounds import (
    Processing,
    ProcessingSent,
    SoundSent,
    SoundTakeRow,
    processing_after,
)
from ...services.catalog_database import CatalogDatabase
from ...services.file_facts import file_facts
from ...services.saves import SaveFlow
from ...services.voice_server import VoiceServer
from ...stored_paths import from_stored
from .server_jobs import checks_said
from .sound_refusals import refused_effect
from .sound_service import SoundService

log = logging.getLogger(__name__)
# One change at a time: of two at once, one's files could end beside the other's rows.
_CHANGING = threading.Lock()


class ProcessingWas(TypedDict):
    """What a change of a sound's processing changed, as it was (None: not chosen): sent as it is,
    the change is undone."""

    id: str
    processing: ProcessingSent


@dataclass(frozen=True)
class Written:
    """The ids of the sounds written and of the takes made anew, and what undoes the processing."""

    sounds: list[str]
    processed: list[str]
    before: list[ProcessingWas]


@dataclass(frozen=True)
class _Anew:
    """A take made anew, not written yet."""

    take: SoundTakeRow
    processing: Processing
    made: Processed
    # Its track's next file, when it has a track.
    track: Path | None


class SoundProcessing:
    """The processing of the sounds of the game in ``folder``, whose catalog is ``db``."""

    def __init__(
        self, folder: Path, db: CatalogDatabase, server: VoiceServer, save_flow: SaveFlow
    ) -> None:
        self._folder = Path(folder)
        self._db = db
        self._server = server
        self._save_flow = save_flow

    def write(self, sounds: Sequence[SoundSent], remove: Sequence[str]) -> Written:
        """Write sounds (``SoundService.write``), their takes made anew where the processing
        changed."""
        asked = [
            (each["id"], each["processing"])
            for each in sounds
            if "id" in each and "processing" in each and each["id"] not in remove
        ]
        with _CHANGING:
            with self._db.reading() as session:
                was = _sounds(session).processings([sound_id for sound_id, _ in asked])
            wanted = dict(was)
            for sound_id, sent in asked:
                if sound_id in wanted:  # one that is gone is refused with the writing
                    wanted[sound_id] = processing_after(wanted[sound_id], sent)
            anew = self._made_anew(wanted)
            with self._in_place(anew) as session:
                written = SoundService(CatalogRepository(session)).write(sounds, remove)
        before: list[ProcessingWas] = [
            {"id": sound_id, "processing": _undoing(processing, wanted[sound_id])}
            for sound_id, processing in was.items()
            if processing != wanted[sound_id]
        ]
        return Written(written, [each.take["id"] for each in anew], before)

    def catch_up(self, ids: Sequence[str]) -> None:
        """Have the takes of some sounds follow a change that was made while they were made. One
        that cannot is left as it is: its row says what it was made with, and the next change of
        its sound's processing takes it along."""
        try:
            with _CHANGING:
                with self._db.reading() as session:
                    wanted = _sounds(session).processings(ids)
                if anew := self._made_anew(wanted):
                    with self._in_place(anew):
                        pass
        except (OSError, Refusal) as failed:
            log.warning("some new takes keep the processing they were asked with: %s", failed)

    def _made_anew(self, wanted: Mapping[str, Processing]) -> list[_Anew]:
        with self._db.reading() as session:
            behind = _sounds(session).behind(wanted)
        if not behind:
            return []
        service = self._server.service()
        made = [
            (take, processing, processed)
            for take, processing in behind
            if (processed := self._processed(service, take, processing)) is not None
        ]
        # The tracks' files only once every take is made: until here nothing was written.
        return [
            _Anew(take, processing, processed, self._track_of(take, processed.sound))
            for take, processing, processed in made
        ]

    def _processed(
        self, service: SmidjaVoice, take: SoundTakeRow, processing: Processing
    ) -> Processed | None:
        """A take made anew; None for one put aside whose original is gone."""
        try:
            original = from_stored(take["original"], self._folder).read_bytes()
        except OSError:
            if take["dropped"]:
                return None
            raise Gone("sound.take_gone", "that sound is gone from the disk") from None
        try:
            return service.process(original, Asked(**processing))
        except VoiceFailed as failed:
            raise refused_effect(failed) from None

    def _track_of(self, take: SoundTakeRow, sound: bytes) -> Path | None:
        if take["library_id"] is None:
            return None
        return self._save_flow.track_file(self._folder, take["library_id"], sound)

    @contextmanager
    def _in_place(self, anew: Sequence[_Anew]) -> Iterator[Session]:
        """The catalog to write in, with the takes' files and rows made anew."""
        files = {from_stored(each.take["file"], self._folder): each.made.sound for each in anew}
        with _replaced(files), self._db.writing() as session:
            yield session
            repo, library = CatalogRepository(session), LibraryRepository(session)
            for each in anew:
                checks = checks_said(each.made.checks)
                repo.process_sound_take(each.take["id"], each.processing, checks)
                if each.track is not None:
                    facts = {**file_facts(each.track), "edited": clock.now()}
                    library.replace_file(str(each.take["library_id"]), str(each.track), facts)


def _undoing(was: Processing, now_is: Processing) -> ProcessingSent:
    """What puts ``now_is`` back to ``was``."""
    changed = {
        name: was.get(name) for name in {**was, **now_is} if was.get(name) != now_is.get(name)
    }
    return cast("ProcessingSent", changed)


def _sounds(session: Session | None) -> SoundService:
    return SoundService(None if session is None else CatalogRepository(session))


@contextmanager
def _replaced(files: Mapping[Path, bytes]) -> Iterator[None]:
    """``files`` written, each whole; as they were again when what follows fails."""
    before = {file: file.read_bytes() if file.is_file() else None for file in files}
    try:
        for file, sound in files.items():
            write_atomic_bytes(file, sound)
        yield
    except BaseException:
        for file, sound in before.items():
            if sound is None:
                file.unlink(missing_ok=True)
            else:
                write_atomic_bytes(file, sound)
        raise
