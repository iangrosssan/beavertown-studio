"""Step 1: Generate bilingual headlines + captions via gemma4.

Single Ollama call → structured JSON → Pydantic validation.
Reads prompt template from config/prompts/content.md, injects topic.
"""
import json
import logging
import time
from pathlib import Path
import ollama
from models.schemas import ContentOutput
from pipeline.prompt_manager import PromptManager
from utils.json_extract import extract_json

logger = logging.getLogger(__name__)

pm = PromptManager()
SETTINGS_PATH = Path(__file__).parent.parent / "config" / "settings.json"

with open(SETTINGS_PATH) as _f:
    _settings = json.load(_f)
    _ollama_cfg = _settings["ollama"]

MODEL = _ollama_cfg["content_model"]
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

def _load_prompt(topic: str) -> str:
    """Read prompt template and inject topic via PromptManager."""
    state = _get_ui_state("content")
    state["topic"] = topic
    return pm.render("content", **state)


def generate_content(topic: str) -> ContentOutput:
    """Call gemma4 to generate headlines + captions in EN and ES.

    Returns validated ContentOutput or raises after retries exhausted.
    """
    prompt = _load_prompt(topic)

    for attempt in range(1, RETRIES + 2):  # +2 because range is exclusive, 1 initial + retries
        try:
            logger.debug("Calling %s (attempt %d)...", MODEL, attempt)

            response = ollama.generate(model=MODEL, prompt=prompt)
            raw = response.get("response", "")

            logger.debug("Raw response length: %d chars", len(raw))

            # extract and validate JSON
            data = extract_json(raw)
            result = ContentOutput(**data)

            logger.info("Content generated: EN headline='%s'", result.headline_en)
            return result

        except (ValueError, Exception) as e:
            logger.warning("Attempt %d failed: %s", attempt, e)
            if attempt <= RETRIES:
                logger.debug("Retrying in %ds...", RETRY_DELAY)
                time.sleep(RETRY_DELAY)
            else:
                raise RuntimeError(
                    f"Content generation failed after {RETRIES + 1} attempts"
                ) from e
