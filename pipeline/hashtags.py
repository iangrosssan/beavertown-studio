"""Step 1b: Generate bilingual hashtags via the Ollama hashtag_model (config/settings.json).

Same pattern as content.py — single Ollama call → JSON → Pydantic.
"""
import json
import logging
import time
from pathlib import Path
import ollama
from models.schemas import HashtagOutput
from pipeline.prompt_manager import PromptManager
from utils.json_extract import extract_json

logger = logging.getLogger(__name__)

pm = PromptManager()
SETTINGS_PATH = Path(__file__).parent.parent / "config" / "settings.json"

with open(SETTINGS_PATH) as _f:
    _settings = json.load(_f)
    _ollama_cfg = _settings["ollama"]

MODEL = _ollama_cfg["hashtag_model"]
TIMEOUT = _ollama_cfg["timeout"]
RETRIES = _ollama_cfg["retries"]
RETRY_DELAY = _ollama_cfg["retry_delay"]


def _get_ui_state(section: str) -> dict:
    state_path = Path(__file__).parent.parent / "output" / "pipeline_state.json"
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text())
            return state.get(section, {})
        except Exception as e:
            logger.warning("Could not read pipeline_state.json: %s", e)
    return {}

def _load_prompt(topic: str, content_edited: dict) -> str:
    """Read prompt template and inject topic and content via PromptManager."""
    state = _get_ui_state("hashtags")
    state["topic"] = topic
    state["content"] = content_edited.get("caption_en", "") + "\n\n" + content_edited.get("caption_es", "")
    return pm.render("hashtags", **state)


def generate_hashtags(topic: str, content_edited: dict = None) -> HashtagOutput:
    """Call the configured hashtag model to generate bilingual hashtags.

    Returns validated HashtagOutput or raises after retries exhausted.
    """
    if not content_edited:
        content_edited = {}
    prompt = _load_prompt(topic, content_edited)

    for attempt in range(1, RETRIES + 2):
        try:
            logger.debug("Calling %s for hashtags (attempt %d)...", MODEL, attempt)

            response = ollama.generate(model=MODEL, prompt=prompt)
            raw = response.get("response", "")

            logger.debug("Raw hashtag response length: %d chars", len(raw))

            data = extract_json(raw)
            result = HashtagOutput(**data)

            logger.debug("Hashtags generated: %d EN, %d ES",
                        len(result.hashtags_en), len(result.hashtags_es))
            return result

        except (ValueError, Exception) as e:
            logger.warning("Hashtag attempt %d failed: %s", attempt, e)
            if attempt <= RETRIES:
                logger.debug("Retrying in %ds...", RETRY_DELAY)
                time.sleep(RETRY_DELAY)
            else:
                raise RuntimeError(
                    f"Hashtag generation failed after {RETRIES + 1} attempts"
                ) from e
