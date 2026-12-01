"""Prompt Manager for the Beavertown Studio pipeline.

Loads active prompt templates from prompts/active/ and falls back to
prompts/defaults/. Provides interpolation helpers so the pipeline can
inject runtime variables into creator-controlled templates.

Usage:
    from pipeline.prompt_manager import PromptManager
    pm = PromptManager()
    content_prompt = pm.render("content", topic="How do beavers build dams?")
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import jinja2
    HAS_JINJA = True
except ImportError:
    HAS_JINJA = False

logger = logging.getLogger("prompt_manager")

# Project-relative paths (adjust if your repo root differs)
DEFAULTS_DIR = Path(__file__).parent.parent / "prompts" / "defaults"
ACTIVE_DIR = Path(__file__).parent.parent / "prompts" / "active"
PRESETS_FILE = ACTIVE_DIR / "creator_presets.json"


class PromptManager:
    """Centralised prompt loader with Jinja2-style variable substitution."""

    def __init__(self, defaults_dir: Optional[Path] = None, active_dir: Optional[Path] = None):
        self.defaults_dir = defaults_dir or DEFAULTS_DIR
        self.active_dir = active_dir or ACTIVE_DIR
        self.active_dir.mkdir(parents=True, exist_ok=True)
        self._cache: Dict[str, str] = {}

    # ------------------------------------------------------------------
    # Core I/O
    # ------------------------------------------------------------------

    def _read(self, name: str) -> str:
        """Read active prompt if it exists, else default."""
        active_path = self.active_dir / f"{name}.md"
        default_path = self.defaults_dir / f"{name}.md"

        if active_path.exists():
            logger.debug("Loading active prompt: %s", active_path)
            return active_path.read_text(encoding="utf-8")
        if default_path.exists():
            logger.debug("Loading default prompt: %s", default_path)
            return default_path.read_text(encoding="utf-8")

        raise FileNotFoundError(f"No prompt template found for '{name}'")

    def load(self, name: str) -> str:
        """Load raw template (cached)."""
        if name not in self._cache:
            self._cache[name] = self._read(name)
        return self._cache[name]

    def save(self, name: str, text: str) -> Path:
        """Save a creator-edited prompt to the active directory."""
        path = self.active_dir / f"{name}.md"
        path.write_text(text, encoding="utf-8")
        self._cache.pop(name, None)
        logger.info("Saved active prompt: %s", path)
        return path

    def reset(self, name: str) -> None:
        """Delete active prompt so defaults take effect again."""
        active_path = self.active_dir / f"{name}.md"
        if active_path.exists():
            active_path.unlink()
            self._cache.pop(name, None)
            logger.info("Reset prompt to default: %s", name)

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def render(self, name: str, **kwargs: Any) -> str:
        """Load template and substitute variables.

        If Jinja2 is installed, uses full Jinja2 rendering.
        Otherwise falls back to simple Python str.format().
        """
        template = self.load(name)

        if HAS_JINJA:
            env = jinja2.Environment()
            try:
                return env.from_string(template).render(**kwargs)
            except jinja2.UndefinedError as e:
                logger.warning("Jinja2 render failed (%s), falling back to str.format", e)

        # Naïve fallback: replace {{var}} and {var}
        try:
            return template.format(**kwargs)
        except KeyError as e:
            logger.warning("Missing template variable %s in prompt '%s'", e, name)
            return template

    # ------------------------------------------------------------------
    # Presets (creator bundles)
    # ------------------------------------------------------------------

    def load_preset(self, preset_name: str) -> Dict[str, Any]:
        """Load a saved creator preset."""
        if not PRESETS_FILE.exists():
            return {}
        data = json.loads(PRESETS_FILE.read_text(encoding="utf-8"))
        return data.get(preset_name, {})

    def save_preset(self, preset_name: str, config: Dict[str, Any]) -> Path:
        """Save a bundle of UI settings as a named preset."""
        PRESETS_FILE.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(PRESETS_FILE.read_text(encoding="utf-8")) if PRESETS_FILE.exists() else {}
        data[preset_name] = config
        PRESETS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Saved preset '%s' (%d keys)", preset_name, len(config))
        return PRESETS_FILE

    def list_presets(self) -> list:
        if not PRESETS_FILE.exists():
            return []
        data = json.loads(PRESETS_FILE.read_text(encoding="utf-8"))
        return list(data.keys())
