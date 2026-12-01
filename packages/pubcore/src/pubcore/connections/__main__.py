"""CLI for the connection step.

    uv run python -m pubcore.connections meta setup --env accounts/beavertown/.env
    uv run python -m pubcore.connections meta check --env accounts/beavertown/.env
    uv run python -m pubcore.connections telegram setup --env accounts/beavertown/.env
    uv run python -m pubcore.connections telegram check --env accounts/beavertown/.env [--ping]
    uv run python -m pubcore.connections show --env accounts/beavertown/.env

Secrets are typed into hidden prompts and written straight to the env file.
"""
import argparse
import getpass
import sys
from pathlib import Path

import httpx

from pubcore.connections import meta, telegram
from pubcore.connections.envfile import describe, load_env
from pubcore.errors import PublishError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pubcore.connections")
    parser.add_argument("provider", choices=["meta", "telegram", "show"])
    parser.add_argument("action", nargs="?", choices=["setup", "check"], default="check")
    parser.add_argument("--env", type=Path, required=True, help="per-account env file")
    parser.add_argument("--ping", action="store_true", help="telegram: send one test message")
    args = parser.parse_args(argv)

    if args.provider == "show":
        print(describe(load_env(args.env)) or "  (empty)")
        return 0

    with httpx.Client() as http:
        try:
            if args.provider == "meta":
                report = (meta.setup(args.env, http, input, getpass.getpass)
                          if args.action == "setup" else meta.check(args.env, http))
            else:
                report = (telegram.setup(args.env, http, getpass.getpass)
                          if args.action == "setup" else telegram.check(args.env, http, ping=args.ping))
        except PublishError as e:
            print(f"✘ {e}", file=sys.stderr)
            return 1
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
