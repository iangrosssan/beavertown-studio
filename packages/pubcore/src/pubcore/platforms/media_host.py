"""Temporary public URLs for local files.

Instagram's API only accepts media by public URL, while pubd exposes no
inbound ports. A MediaHost makes a set of files reachable for the duration
of one publish and tears everything down afterwards.
"""
import contextlib
import functools
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator, Mapping, Protocol

import httpx

from pubcore.errors import FatalError, RetryableError


class MediaHost(Protocol):
    def serve(self, files: list[Path]) -> contextlib.AbstractContextManager[dict[Path, str]]:
        """Context manager yielding a public URL per file; URLs die on exit."""
        ...


class UrlMapHost:
    """Files that are already public (manual tests, existing web hosting)."""

    def __init__(self, urls: Mapping[Path, str]):
        self.urls = dict(urls)

    @contextlib.contextmanager
    def serve(self, files: list[Path]) -> Iterator[dict[Path, str]]:
        missing = [f for f in files if f not in self.urls]
        if missing:
            raise FatalError(f"no public URL for {missing}")
        yield {f: self.urls[f] for f in files}


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:  # keep daemon logs clean
        pass


_TUNNEL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


class CloudflaredHost:
    """Cloudflare quick tunnel: outbound-only, no account, random hostname.

    Files are copied under an unguessable path segment and served by a
    localhost-only HTTP server for the lifetime of the context.
    """

    def __init__(self, binary: str = "cloudflared", startup_timeout_s: float = 45,
                 http: httpx.Client | None = None):
        self.binary = binary
        self.startup_timeout_s = startup_timeout_s
        self.http = http

    def available(self) -> bool:
        return shutil.which(self.binary) is not None

    @contextlib.contextmanager
    def serve(self, files: list[Path]) -> Iterator[dict[Path, str]]:
        if not self.available():
            raise FatalError(f"'{self.binary}' not found; install cloudflared to host media")
        with tempfile.TemporaryDirectory(prefix="pubcore-media-") as root:
            token = secrets.token_urlsafe(24)
            served = Path(root) / token
            served.mkdir()
            names = {}
            for i, f in enumerate(files):
                name = f"{i:02d}{f.suffix.lower()}"
                shutil.copy(f, served / name)
                names[f] = name

            handler = functools.partial(_QuietHandler, directory=root)
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            proc = subprocess.Popen(
                [self.binary, "tunnel", "--no-autoupdate", "--url",
                 f"http://127.0.0.1:{server.server_address[1]}"],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            try:
                base = self._wait_for_url(proc)
                urls = {f: f"{base}/{token}/{name}" for f, name in names.items()}
                self._wait_reachable(next(iter(urls.values())))
                yield urls
            finally:
                proc.terminate()
                with contextlib.suppress(subprocess.TimeoutExpired):
                    proc.wait(timeout=10)
                server.shutdown()

    def _wait_for_url(self, proc: subprocess.Popen) -> str:
        deadline = time.monotonic() + self.startup_timeout_s
        assert proc.stderr is not None
        while time.monotonic() < deadline:
            line = proc.stderr.readline()
            if not line and proc.poll() is not None:
                raise RetryableError("cloudflared exited before the tunnel came up")
            if m := _TUNNEL_RE.search(line):
                return m.group(0)
        raise RetryableError("cloudflared tunnel did not start in time")

    def _wait_reachable(self, url: str) -> None:
        client = self.http or httpx.Client()
        try:
            deadline = time.monotonic() + self.startup_timeout_s
            while time.monotonic() < deadline:
                with contextlib.suppress(httpx.HTTPError):
                    if client.head(url, timeout=5).status_code == 200:
                        return
                time.sleep(2)
            raise RetryableError(f"tunnel URL not reachable: {url}")
        finally:
            if self.http is None:
                client.close()
