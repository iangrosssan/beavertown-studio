"""Per-account credential files (.env style, mode 600).

Secrets are written here by the setup commands and never printed.
"""
import os
import tempfile
from pathlib import Path

SECRET_MARKERS = ("TOKEN", "SECRET", "PASSWORD")


def load_env(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE lines. Missing file → empty dict."""
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def save_env(path: Path, updates: dict[str, str]) -> None:
    """Merge updates into the file atomically, keeping other keys, with mode 600."""
    values = load_env(path)
    values.update({k: v for k, v in updates.items() if v is not None})
    path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(f"{k}={v}\n" for k, v in sorted(values.items()))
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".env.")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def is_secret(key: str) -> bool:
    return any(m in key.upper() for m in SECRET_MARKERS)


def mask(value: str) -> str:
    """Show only that a secret is present, never its content."""
    return f"<set, {len(value)} chars>" if value else "<empty>"


def describe(values: dict[str, str]) -> str:
    """Safe listing of an env file: secrets masked, ids shown."""
    return "\n".join(
        f"  {k} = {mask(v) if is_secret(k) else v}" for k, v in sorted(values.items())
    )
