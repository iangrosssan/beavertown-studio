"""Telegram connection: bot token + the chat that receives pubd notifications.

Read-only by default; `ping=True` sends a single test message to the configured chat.
"""
import time
from pathlib import Path
from typing import Callable

import httpx

from pubcore.connections.base import ConnectionReport
from pubcore.connections.envfile import load_env, save_env
from pubcore.enums import Provider
from pubcore.errors import AuthError, FatalError

API = "https://api.telegram.org"


class TelegramBot:
    def __init__(self, http: httpx.Client, token: str):
        self.http = http
        self.base = f"{API}/bot{token}"

    def call(self, method: str, **params) -> dict | list:
        resp = self.http.post(f"{self.base}/{method}", json=params, timeout=40)
        body = resp.json() if resp.content else {}
        if body.get("ok"):
            return body["result"]
        desc = body.get("description", resp.text[:200])
        if resp.status_code in (401, 404):
            raise AuthError(f"Telegram: {desc}", resp.status_code)
        raise FatalError(f"Telegram {resp.status_code}: {desc}", resp.status_code)


def setup(env_path: Path, http: httpx.Client, ask_secret: Callable[[str], str],
          say: Callable[[str], None] = print, wait_s: int = 120) -> ConnectionReport:
    env = load_env(env_path)
    token = ask_secret("Bot token from @BotFather (hidden, Enter keeps the stored one): ").strip() \
        or env.get("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise FatalError("A bot token is required.")
    bot = TelegramBot(http, token)
    me = bot.call("getMe")
    say(f"Bot: @{me['username']}. Now open Telegram and send any message to @{me['username']} "
        f"from the account that should receive alerts (waiting up to {wait_s}s)...")

    chat_id = None
    offset = None
    deadline = time.monotonic() + wait_s
    while chat_id is None and time.monotonic() < deadline:
        params = {"timeout": 20, "allowed_updates": ["message"]}
        if offset is not None:
            params["offset"] = offset
        for upd in bot.call("getUpdates", **params):
            offset = upd["update_id"] + 1
            msg = upd.get("message") or {}
            if msg.get("chat", {}).get("type") == "private":
                chat_id = msg["chat"]["id"]
                say(f"Got a message from {msg['chat'].get('first_name', '')} (chat {chat_id}).")
    if chat_id is None:
        raise FatalError("No private message received in time. Run setup again.")
    if offset is not None:
        bot.call("getUpdates", offset=offset, timeout=0)   # acknowledge consumed updates

    save_env(env_path, {"TELEGRAM_BOT_TOKEN": token, "TELEGRAM_CHAT_ID": str(chat_id)})
    say(f"Saved Telegram credentials to {env_path} (mode 600).")
    return check(env_path, http)


def check(env_path: Path, http: httpx.Client, ping: bool = False) -> ConnectionReport:
    env = load_env(env_path)
    report = ConnectionReport(Provider.TELEGRAM)
    token, chat_id = env.get("TELEGRAM_BOT_TOKEN"), env.get("TELEGRAM_CHAT_ID")
    if not report.add("credentials file", bool(token and chat_id),
                      str(env_path) if token and chat_id else "missing TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID"):
        return report
    bot = TelegramBot(http, token)
    try:
        me = bot.call("getMe")
        report.add("bot token", True, f"@{me['username']}")
        chat = bot.call("getChat", chat_id=int(chat_id))
        report.add("alert chat", True, f"{chat.get('first_name', chat.get('title', ''))} ({chat_id})")
        report.identity = f"@{me['username']} → chat {chat_id}"
        if ping:
            bot.call("sendMessage", chat_id=int(chat_id), text="pubd: connection check ✔")
            report.add("test message", True, "sent")
    except (AuthError, FatalError) as e:
        report.add("telegram api", False, str(e))
    return report
