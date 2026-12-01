"""Colored, structured console logging for the Beavertown Studio pipeline.

Provides ANSI-colored output with clean step headers and reduced noise.
"""
import logging
import sys

# ANSI color codes
_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RED = "\033[91m"
_GREEN = "\033[92m"
_YELLOW = "\033[93m"
_BLUE = "\033[94m"
_MAGENTA = "\033[95m"
_CYAN = "\033[96m"
_WHITE = "\033[97m"

# Step colors for visual separation
STEP_COLORS = {
    1: _CYAN,
    2: _MAGENTA,
    3: _BLUE,
    4: _GREEN,
}


class ColorFormatter(logging.Formatter):
    """Format log lines with ANSI colors by level."""

    LEVEL_COLORS = {
        logging.DEBUG: _DIM,
        logging.INFO: _WHITE,
        logging.WARNING: _YELLOW,
        logging.ERROR: _RED,
        logging.CRITICAL: f"{_BOLD}{_RED}",
    }

    def format(self, record):
        color = self.LEVEL_COLORS.get(record.levelno, _WHITE)
        time_str = self.formatTime(record, "%H:%M:%S")
        # Compact level tag
        tag = record.levelname[0]  # I, W, E, D
        msg = record.getMessage()
        return f"{_DIM}{time_str}{_RESET} {color}{tag}{_RESET} {msg}"


def setup_logging(verbose: bool = False):
    """Configure root logger with colored output."""
    level = logging.DEBUG if verbose else logging.INFO

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(ColorFormatter())

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    # Suppress noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def step_header(step_num: int, label: str):
    """Print a bold colored step header."""
    color = STEP_COLORS.get(step_num, _WHITE)
    print(f"\n{color}{_BOLD}{'─' * 50}")
    print(f"  STEP {step_num}: {label}")
    print(f"{'─' * 50}{_RESET}")


def pipeline_banner(topic: str, dry_run: bool):
    """Print the opening pipeline banner."""
    mode = f"{_YELLOW}DRY RUN{_RESET}" if dry_run else f"{_GREEN}LIVE{_RESET}"
    print(f"\n{_BOLD}{_CYAN}{'═' * 50}")
    print(f"  🚀 PIPELINE START")
    print(f"{'═' * 50}{_RESET}")
    print(f"  {_DIM}Topic:{_RESET}  {topic}")
    print(f"  {_DIM}Mode:{_RESET}   {mode}")
    print()


def pipeline_complete(created_paths: list, dry_run: bool):
    """Print the closing summary."""
    if dry_run:
        print(f"\n{_YELLOW}{_BOLD}{'═' * 50}")
        print(f"  ✓ DRY RUN COMPLETE — {len(created_paths)} directories simulated")
        print(f"{'═' * 50}{_RESET}\n")
    else:
        print(f"\n{_GREEN}{_BOLD}{'═' * 50}")
        print(f"  ✓ PIPELINE COMPLETE — {len(created_paths)} directories created")
        print(f"{'═' * 50}{_RESET}")
        for p in created_paths:
            # Show only the relative part after output/
            short = p.split("output/")[-1] if "output/" in p else p
            print(f"  {_DIM}→{_RESET} {short}")
        print()
