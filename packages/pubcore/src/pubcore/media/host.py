"""MediaHost: short-lived public URLs for local files.

Some platforms (Instagram) only pull media from a public URL. pubd has no inbound
ports, so a host exposes files only for the duration of a `serve()` block.

    with host.serve([path_a, path_b]) as urls:
        urls[path_a]  # → https://…/<random-token>/a.jpg

Implementations:
    TunnelHost  — local HTTP server + Cloudflare quick tunnel (outbound only, no account)
    StaticHost  — copy into a folder that an existing public web server already serves
"""
import contextlib
import http.server
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Iterator, Mapping, Protocol

import httpx

from pubcore.errors import FatalError, RetryableError


class MediaHost(Protocol):
    def serve(self, files: list[Path]) -> contextlib.AbstractContextManager[dict[Path, str]]: ...


class _OneShotHandler(http.server.BaseHTTPRequestHandler):
    routes: dict[str, Path] = {}

    def do_GET(self) -> None:          # noqa: N802
        self._send(body=True)

    def do_HEAD(self) -> None:         # noqa: N802
        self._send(body=False)

    def _send(self, body: bool) -> None:
        path = self.routes.get(self.path)
        if path is None:
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg")
                         else "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if body:
            self.wfile.write(data)

    def log_message(self, *args) -> None:   # keep stdout clean
        pass


class TunnelHost:
    """Serve files through `cloudflared tunnel --url` (a random *.trycloudflare.com URL)."""

    URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")

    def __init__(self, binary: str = "cloudflared", ready_timeout_s: float = 45):
        self.binary = binary
        self.ready_timeout_s = ready_timeout_s

    @contextlib.contextmanager
    def serve(self, files: list[Path]) -> Iterator[dict[Path, str]]:
        if shutil.which(self.binary) is None:
            raise FatalError(f"'{self.binary}' not found. Install cloudflared to use TunnelHost.")
        token = secrets.token_urlsafe(16)
        routes = {f"/{token}/{i}{f.suffix.lower()}": f for i, f in enumerate(files)}
        handler = type("Handler", (_OneShotHandler,), {"routes": routes})
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        proc = subprocess.Popen(
            [self.binary, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{server.server_port}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            base = self._wait_for_url(proc)
            urls = {f: f"{base}{route}" for route, f in routes.items()}
            self._wait_reachable(next(iter(urls.values())))
            yield urls
        finally:
            proc.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(timeout=5)
            server.shutdown()

    def _wait_for_url(self, proc: subprocess.Popen) -> str:
        deadline = time.monotonic() + self.ready_timeout_s
        assert proc.stderr is not None
        while time.monotonic() < deadline:
            line = proc.stderr.readline()
            if not line and proc.poll() is not None:
                raise RetryableError("cloudflared exited before publishing a tunnel URL")
            if m := self.URL_RE.search(line):
                return m.group(0)
        raise RetryableError("cloudflared did not report a tunnel URL in time")

    def _wait_reachable(self, url: str) -> None:
        deadline = time.monotonic() + self.ready_timeout_s
        while time.monotonic() < deadline:
            with contextlib.suppress(httpx.HTTPError):
                if httpx.head(url, timeout=5).status_code == 200:
                    return
            time.sleep(1.5)
        raise RetryableError(f"tunnel URL not reachable yet: {url.split('/')[2]}")


class StaticHost:
    """Copy into a directory already served publicly at base_url; remove afterwards."""

    def __init__(self, directory: Path, base_url: str):
        self.directory = directory
        self.base_url = base_url.rstrip("/")

    @contextlib.contextmanager
    def serve(self, files: list[Path]) -> Iterator[dict[Path, str]]:
        token = secrets.token_urlsafe(16)
        target = self.directory / token
        target.mkdir(parents=True)
        try:
            urls = {}
            for i, f in enumerate(files):
                name = f"{i}{f.suffix.lower()}"
                shutil.copy(f, target / name)
                urls[f] = f"{self.base_url}/{token}/{name}"
            yield urls
        finally:
            shutil.rmtree(target, ignore_errors=True)


def from_env(env: Mapping[str, str]) -> MediaHost | None:
    """MEDIA_HOST=tunnel | static (MEDIA_HOST_DIR, MEDIA_HOST_BASE_URL). Unset → None."""
    kind = (env.get("MEDIA_HOST") or "").lower()
    if kind == "tunnel":
        return TunnelHost(env.get("MEDIA_HOST_BINARY") or "cloudflared")
    if kind == "static":
        return StaticHost(Path(env["MEDIA_HOST_DIR"]), env["MEDIA_HOST_BASE_URL"])
    return None
