"""smidja-voice (its own project, run on this computer) asked over HTTP.

A design, lines or effects answer a ``Job`` at once; the host asks for the job until it is ``over`` and takes
each clip as it is listed. The service keeps nothing across a restart, so the clips are the host's
to keep.
"""

from __future__ import annotations

import base64
import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import cast, get_args
from urllib.parse import quote, urlsplit

from .service import (
    Checks,
    Clip,
    DesignRequest,
    EffectsHealth,
    EffectsRequest,
    Health,
    Job,
    Kind,
    Processed,
    Processing,
    SpeakRequest,
    State,
    Voice,
    VoiceFailed,
)

ADDRESS = "http://127.0.0.1:8645"
TIMEOUT = 30.0
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")
# The API this client speaks; a health that names another is reported, not refused.
API = "v1"

# Sends a request: (method, url, body, headers, timeout) -> the answer's bytes. It raises
# urllib.error.HTTPError for a status that is not 2xx.
Send = Callable[[str, str, bytes | None, dict[str, str], float], bytes]


def send_request(
    method: str, url: str, body: bytes | None, headers: dict[str, str], timeout: float
) -> bytes:
    """A request through urllib, answering the body's bytes. One to this computer goes straight
    there, whatever proxy the system names: what is said never leaves it."""
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    is_here = urlsplit(url).hostname in LOCAL_HOSTS
    proxies = urllib.request.ProxyHandler({} if is_here else None)
    with urllib.request.build_opener(proxies).open(request, timeout=timeout) as answer:
        return answer.read()


@dataclass(frozen=True)
class SmidjaVoice:
    """smidja-voice at ``address``, asked with ``key`` when it wants one."""

    address: str = ADDRESS
    key: str | None = field(default=None, repr=False)
    timeout: float = TIMEOUT
    send: Send = field(default=send_request, repr=False)

    def design(self, request: DesignRequest) -> Job:
        """Starts making candidates for a voice."""
        return self._job("POST", "/v1/design", design_body(request))

    def speak(self, request: SpeakRequest) -> Job:
        """Starts saying lines in one voice."""
        return self._job("POST", "/v1/speak", speak_body(request))

    def effects(self, request: EffectsRequest) -> Job:
        """Starts making sound effects. A service from before 0.2.0 has no such route and answers
        something else (``unreadable``): ask ``check().effects`` first."""
        return self._job("POST", "/v1/effects", effects_body(request))

    def job(self, job_id: str) -> Job:
        """A job as it is now; ``job.missing`` once the service was restarted."""
        return self._job("GET", f"/v1/jobs/{quote(job_id, safe='')}")

    def stop(self, job_id: str) -> Job:
        """Stops a job; one that runs ends within the batch it is on and keeps its clips."""
        return self._job("POST", f"/v1/jobs/{quote(job_id, safe='')}/stop")

    def sound(self, clip: Clip) -> bytes:
        """A clip's WAV, mono, 16 bit: 24 kHz for a voice, 48 kHz for an effect."""
        return self._ask("GET", clip.url)

    def original(self, clip: Clip) -> bytes:
        """An effect's WAV before it was processed; the clip itself when the service keeps none."""
        return self._ask("GET", clip.original or clip.url)

    def process(self, sound: bytes, processing: Processing) -> Processed:
        """An effect's original, processed anew; at once, and without a model. ``sound.invalid``
        when it is no WAV the service reads."""
        said = self._read("POST", "/v1/effects/process", process_body(sound, processing))
        try:
            answer = fields_of(said)
            made = base64.b64decode(text_of(answer["sound"]), validate=True)
            return Processed(made, checks_of(answer["checks"]))
        except (TypeError, ValueError, KeyError) as unread:
            raise unreadable(unread) from unread

    def check(self) -> Health:
        """Whether the service can speak. It never raises: a service that is not there is down."""
        try:
            return health_of(self._read("GET", "/v1/health"), has_key=self.key is not None)
        except VoiceFailed as failed:
            return Health("down", failed.why)

    def _job(self, method: str, path: str, body: dict[str, object] | None = None) -> Job:
        said = self._read(method, path, body)
        try:
            return job_of(said)
        except (TypeError, ValueError, KeyError) as unread:
            raise unreadable(unread) from unread

    def _read(self, method: str, path: str, body: dict[str, object] | None = None) -> object:
        try:
            return json.loads(self._ask(method, path, body))
        except ValueError as unread:
            raise unreadable(unread) from unread

    def _ask(self, method: str, path: str, body: dict[str, object] | None = None) -> bytes:
        headers = {"User-Agent": "smidja-studio"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        raw = None if body is None else json.dumps(body).encode()
        if raw is not None:
            headers["Content-Type"] = "application/json"
        try:
            url = self.address.rstrip("/") + path
            return self.send(method, url, raw, headers, self.timeout)
        except (OSError, ValueError, http.client.HTTPException) as failed:
            raise failure_of(failed, self.address) from failed


# --- what is sent


def design_body(request: DesignRequest) -> dict[str, object]:
    """A design in the contract's words, without what was left out."""
    return without_none(
        {
            "description": request.description,
            "words": request.words,
            "language": request.language,
            "count": request.count,
            "seed": request.seed,
            "check_words": request.check_words,
        }
    )


def speak_body(request: SpeakRequest) -> dict[str, object]:
    """Lines in the contract's words, without what was left out."""
    return without_none(
        {
            "voice": voice_body(request.voice),
            "lines": [
                {"id": line.id, "words": line.words, "direction": line.direction}
                for line in request.lines
            ],
            "language": request.language,
            "takes": request.takes,
            "seed": request.seed,
            "check_words": request.check_words,
        }
    )


def effects_body(request: EffectsRequest) -> dict[str, object]:
    """Effects in the contract's words, without what was left out."""
    return without_none(
        {
            "sounds": [
                without_none(
                    {
                        "id": sound.id,
                        "description": sound.description,
                        "seconds": sound.seconds,
                        "processing": processing_body(sound.processing),
                    }
                )
                for sound in request.sounds
            ],
            "takes": request.takes,
            "seed": request.seed,
        }
    )


def processing_body(processing: Processing) -> dict[str, object] | None:
    """What is asked of the processing; None when all of it is left to the service."""
    return without_none(asdict(processing)) or None


def process_body(sound: bytes, processing: Processing) -> dict[str, object]:
    return without_none(
        {
            "sound": base64.b64encode(sound).decode(),
            "processing": processing_body(processing),
        }
    )


def voice_body(voice: Voice) -> dict[str, object]:
    if voice.sample is None:
        return {"speaker": voice.speaker}
    return {"sample": base64.b64encode(voice.sample).decode()}


def without_none(body: dict[str, object]) -> dict[str, object]:
    return {name: value for name, value in body.items() if value is not None}


# --- what is answered


def job_of(said: object) -> Job:
    """A job as the contract shapes it; anything else is a ``ValueError`` or its like."""
    job = fields_of(said)
    return Job(
        id=text_of(job["id"]),
        kind=cast("Kind", one_of(job["kind"], get_args(Kind))),
        state=cast("State", one_of(job["state"], get_args(State))),
        over=job["over"] is True,
        ahead=int(number_of(job["ahead"])),
        total=int(number_of(job["total"])),
        language=text_of(job["language"]),
        seed=int(number_of(job["seed"])),
        clips=tuple(clip_of(each) for each in list_of(job["clips"])),
        failed=None if job["error"] is None else error_of(job["error"]),
    )


def clip_of(said: object) -> Clip:
    clip = fields_of(said)
    return Clip(
        url=address_of(clip["url"]),
        line=None if clip["line"] is None else text_of(clip["line"]),
        take=int(number_of(clip["take"])),
        words=text_of(clip["words"]),
        checks=checks_of(clip["checks"]),
        seed=int(number_of(clip["seed"])) if clip.get("seed") is not None else None,
        original=address_of(clip["original"]) if clip.get("original") is not None else None,
    )


def address_of(value: object) -> str:
    """Where a clip's sound is. It is put behind the service's address, so it must not be able to
    name another."""
    url = text_of(value)
    if not url.startswith("/v1/"):
        raise ValueError(f"a clip's address is {url!r}")
    return url


def checks_of(said: object) -> Checks:
    checks = fields_of(said)
    return Checks(
        seconds=number_of(checks["seconds"]),
        peak_db=number_of(checks["peak_db"]),
        loudness_db=number_of(checks["loudness_db"]),
        silence=number_of(checks["silence"]),
        likeness=number_of(checks["likeness"]) if "likeness" in checks else None,
        heard=text_of(checks["heard"]) if "heard" in checks else None,
        words_wrong=number_of(checks["words_wrong"]) if "words_wrong" in checks else None,
        level_db=number_of(checks["level_db"]) if "level_db" in checks else None,
    )


def health_of(said: object, has_key: bool = False) -> Health:
    """The service's health; one that speaks another API, or is no smidja-voice, is down. One that
    asks for a key it was not given answers, and refuses everything else: degraded."""
    try:
        health = fields_of(said)
        api = text_of(health["api"])
        if api != API:
            return Health("down", f"the service speaks API {api}, this studio {API}")
        missing = texts_of(health["missing"])
        no_key = health["key"] is True and not has_key
        lacks = [f"not downloaded yet: {', '.join(missing)}"] if missing else []
        if no_key:
            lacks.append("it asks for a key")
        return Health(
            status="degraded" if lacks or health["status"] != "ok" else "ok",
            detail="; ".join(lacks),
            missing=missing,
            languages=texts_of(health["languages"]),
            speakers=texts_of(health["speakers"]),
            loaded=None if health["loaded"] is None else text_of(health["loaded"]),
            waiting=int(number_of(health["waiting"])),
            effects=effects_of(health["effects"]) if "effects" in health else None,
        )
    except (TypeError, ValueError, KeyError):
        return Health("down", "what answers there is not smidja-voice")


def effects_of(said: object) -> EffectsHealth:
    effects = fields_of(said)
    return EffectsHealth(
        is_ready=effects["ready"] is True,
        missing=texts_of(effects["missing"]),
        longest=number_of(effects["longest"]),
    )


def error_of(said: object) -> VoiceFailed:
    error = fields_of(said)
    return VoiceFailed(
        text_of(error["code"]), text_of(error["message"]), fields_of(error["params"])
    )


def failure_of(failed: BaseException, address: str) -> VoiceFailed:
    """A request that did not go through: the service's own refusal, or that none answered."""
    if isinstance(failed, urllib.error.HTTPError):
        try:
            return error_of(json.loads(failed.read()))
        except (OSError, TypeError, ValueError, KeyError):
            return VoiceFailed("unreadable", f"the service answered HTTP {failed.code}")
    reason = failed.reason if isinstance(failed, urllib.error.URLError) else failed
    if isinstance(reason, TimeoutError):
        return VoiceFailed("timeout", "the voice service did not answer in time")
    if isinstance(failed, OSError):
        return VoiceFailed("unreachable", f"the voice service is not running at {address}")
    return VoiceFailed("unreadable", str(failed) or type(failed).__name__)


def unreadable(why: Exception) -> VoiceFailed:
    return VoiceFailed("unreadable", f"the voice service answered something else: {why!r}")


def fields_of(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"{value!r} is not an object")
    return cast("dict[str, object]", value)


def list_of(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError(f"{value!r} is not a list")
    return cast("list[object]", value)


def texts_of(value: object) -> tuple[str, ...]:
    return tuple(text_of(each) for each in list_of(value))


def text_of(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{value!r} is not a text")
    return value


def number_of(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"{value!r} is not a number")
    return value


def one_of(value: object, known: tuple[str, ...]) -> str:
    if value not in known:
        raise ValueError(f"{value!r} is none of {', '.join(known)}")
    return text_of(value)
