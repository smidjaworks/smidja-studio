"""What Comfy Cloud (the hosted ComfyUI at cloud.comfy.org) does differently from a ComfyUI of
your own, kept in one place so :mod:`comfy_batch.client` stays the client of a plain ComfyUI.

Written from its published API (docs.comfy.org, the Cloud API reference and its OpenAPI file):

- every route sits under ``/api`` and wants the key in ``X-API-Key``;
- ``POST /api/prompt`` takes the same graph, ignores ``client_id``, and reads the key once more
  from ``extra_data`` for the partner nodes a workflow may use;
- there is no ``/history/{id}``: a job's record is ``GET /api/jobs/{id}``, with a ``status`` word
  and, once it is over, the same ``outputs`` a ComfyUI's history holds;
- ``/api/view`` answers with a redirect to a signed address at its file store;
- ``/api/system_stats`` answers anybody, so the key is tried on ``/api/user``;
- ``POST /api/interrupt`` takes no body and stops what the account is running;
- its websocket takes the key as ``token`` in the address, and says a job is over with
  ``execution_success``.

Pure: nothing here talks to anything.
"""

from __future__ import annotations

import urllib.parse

HOSTS = frozenset({"cloud.comfy.org"})
PREFIX = "/api"
# How often a job's record is asked for while a wait has no websocket to listen on.
POLL_INTERVAL_S = 2.0
# The route that says whose key this is: the one way to ask whether the key is taken.
WHOSE_KEY = "/user"

# A job's ``status`` word, by what it means for a wait. The reference names more than one
# vocabulary (its job record's, its status route's), so every word of either is read.
_DONE = frozenset({"completed", "success"})
_FAILED = frozenset({"failed", "error", "non_retryable_error", "lost"})
_STOPPED = frozenset({"cancelled", "canceled"})

# What its own refusals mean, by status: said after "Comfy Cloud".
REFUSALS = {
    402: "has no credits left for this render",
    429: "says this account has no active subscription",
}


def is_cloud(host: str) -> bool:
    """Whether ``host`` is Comfy Cloud's address."""
    return (urllib.parse.urlparse(host).hostname or "").lower() in HOSTS


def prompt_body(graph: dict, api_key: str | None) -> dict:
    """What ``POST /api/prompt`` is sent: the graph, and the key again where partner nodes
    look for it."""
    body: dict = {"prompt": graph}
    if api_key:
        body["extra_data"] = {"api_key_comfy_org": api_key}
    return body


def history_entry(job: object) -> dict:
    """A job's record as the history entry a ComfyUI answers, so one wait reads both:
    ``{}`` for a job it does not know, an entry that is neither finished nor failed while it
    is in flight, its ``outputs`` once it is done, and an error (``reason`` saying why, or an
    ``execution_interrupted`` message for one that was cancelled) when it ended otherwise."""
    if not isinstance(job, dict) or not job:
        return {}
    status = str(job.get("status") or "").lower()
    if status in _DONE:
        outputs = job.get("outputs")
        return {
            "outputs": outputs if isinstance(outputs, dict) else {},
            "status": {"status_str": "success", "completed": True},
        }
    if status in _STOPPED:
        return {
            "outputs": {},
            "status": {
                "status_str": "error",
                "completed": False,
                "messages": [["execution_interrupted", {}]],
            },
        }
    if status in _FAILED:
        return {
            "outputs": {},
            "status": {"status_str": "error", "completed": False, "reason": _why(job)},
        }
    return {"outputs": {}, "status": {"status_str": status or "pending", "completed": False}}


def _why(job: dict) -> str:
    """Why a job failed, in its own words: the node's exception, else its status word."""
    error = job.get("execution_error")
    if isinstance(error, dict):
        said = error.get("exception_message") or error.get("exception_type")
        if said:
            return str(said).strip()
    said = job.get("error_message")
    return str(said).strip() if said else str(job.get("status"))


def says_done(event: dict, prompt_id: str) -> bool:
    """Whether a websocket message says ``prompt_id`` finished well."""
    data = event.get("data")
    return (
        event.get("type") == "execution_success"
        and isinstance(data, dict)
        and data.get("prompt_id") == prompt_id
    )
