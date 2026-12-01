"""Thin Graph API client with error mapping onto pubcore errors."""
import re
from pathlib import Path

import httpx

from pubcore.errors import AuthError, FatalError, MissingPermissionError, RetryableError

GRAPH_URL = "https://graph.facebook.com"
DEFAULT_VERSION = "v23.0"
RATE_LIMIT_CODES = {4, 17, 32, 613}
PERMISSION_CODES = {10, 200}
_PERMISSION_RE = re.compile(r"'([a-z_]+)' permission|permission\(s\) ([a-z_]+)")


class Graph:
    def __init__(self, http: httpx.Client, version: str = DEFAULT_VERSION, timeout_s: float = 60):
        self.http = http
        self.base = f"{GRAPH_URL}/{version}"
        self.timeout_s = timeout_s

    def _url(self, path: str) -> str:
        return f"{self.base}/{path.lstrip('/')}"

    def get(self, path: str, **params) -> dict:
        return parse(self.http.get(self._url(path), params=params, timeout=self.timeout_s))

    def post(self, path: str, **data) -> dict:
        return parse(self.http.post(self._url(path), data=data, timeout=self.timeout_s))

    def post_file(self, path: str, file: Path, mime: str, **data) -> dict:
        with open(file, "rb") as f:
            resp = self.http.post(self._url(path), data=data,
                                  files={"source": (file.name, f, mime)}, timeout=self.timeout_s)
        return parse(resp)

    def delete(self, path: str, **params) -> dict:
        return parse(self.http.delete(self._url(path), params=params, timeout=self.timeout_s))


def parse(resp: httpx.Response) -> dict:
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.is_success and not (isinstance(body, dict) and "error" in body):
        return body if isinstance(body, dict) else {"data": body}
    err = body.get("error", {}) if isinstance(body, dict) else {}
    code = err.get("code")
    text = err.get("message", resp.text[:200])
    msg = f"Graph API {resp.status_code}: {text}"
    if resp.status_code == 401 or code == 190:
        raise AuthError(msg, resp.status_code, err)
    if resp.status_code == 429 or resp.status_code >= 500 or code in RATE_LIMIT_CODES:
        retry_after = resp.headers.get("Retry-After")
        raise RetryableError(msg, float(retry_after) if retry_after else None)
    named = _PERMISSION_RE.search(text)
    if code in PERMISSION_CODES or (code == 100 and named):
        raise MissingPermissionError(msg, (named.group(1) or named.group(2)) if named else None,
                                     resp.status_code, err)
    raise FatalError(msg, resp.status_code, err)
