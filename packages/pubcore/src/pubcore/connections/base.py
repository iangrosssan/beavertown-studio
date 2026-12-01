"""Connection report types: the result of verifying credentials against a live API."""
from dataclasses import dataclass, field
from datetime import datetime

from pubcore.enums import Provider


@dataclass(frozen=True)
class CheckItem:
    name: str
    ok: bool
    detail: str = ""
    required: bool = True          # False → a warning, not a failure


@dataclass
class ConnectionReport:
    provider: Provider
    items: list[CheckItem] = field(default_factory=list)
    identity: str | None = None    # human-readable "who we are connected as"
    token_expires_at: datetime | None = None   # None → never expires / unknown
    surfaces: dict[str, bool] = field(default_factory=dict)   # e.g. {"facebook": False, "instagram": True}

    @property
    def ok(self) -> bool:
        return all(i.ok for i in self.items if i.required)

    def add(self, name: str, ok: bool, detail: str = "", required: bool = True) -> bool:
        self.items.append(CheckItem(name, ok, detail, required))
        return ok

    def render(self) -> str:
        lines = [f"[{self.provider.value}] connection {'OK' if self.ok else 'NOT READY'}"]
        if self.identity:
            lines.append(f"  identity: {self.identity}")
        for i in self.items:
            mark = "✔" if i.ok else ("✘" if i.required else "!")
            lines.append(f"  {mark} {i.name}" + (f" — {i.detail}" if i.detail else ""))
        if self.token_expires_at:
            lines.append(f"  token expires: {self.token_expires_at.isoformat()}")
        return "\n".join(lines)
