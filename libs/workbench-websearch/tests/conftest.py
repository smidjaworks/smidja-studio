"""A fake HTTP for the adapters: answers each request from a table, keeping what it was sent."""

from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message


def http_error(url, status, body=None, retry_after=None):
    """An HTTPError as urllib raises it, with a JSON body and a Retry-After when given."""
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    raw = json.dumps(body).encode() if body is not None else b""
    return urllib.error.HTTPError(url, status, "no", headers, io.BytesIO(raw))


class Http:
    """Answers a request by the end of its address (``/search``, ``/v1/read``): a dict or list
    is sent as JSON, bytes as they are, an exception raised. ``sent`` keeps every request."""

    def __init__(self, **answers):
        self.answers = answers
        self.sent = []

    def post(self, url, body, headers, timeout):
        self.sent.append(
            {"url": url, "body": json.loads(body), "headers": headers, "timeout": timeout}
        )
        return self._answer(url)

    def get(self, url, headers, timeout):
        self.sent.append({"url": url, "body": None, "headers": headers, "timeout": timeout})
        return self._answer(url)

    def _answer(self, url):
        name = url.rsplit("/", 1)[-1]
        answer = self.answers[name]
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, bytes):
            return answer
        return json.dumps(answer).encode()
