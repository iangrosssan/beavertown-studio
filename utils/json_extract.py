"""Extract valid JSON from LLM responses that may contain markdown fences or preamble."""
import json
import re
import logging

logger = logging.getLogger(__name__)


def extract_json(raw: str) -> dict:
    """Strip markdown code fences and preamble, return parsed JSON dict.

    Strategy:
    1. Try json.loads on raw string directly
    2. Strip ```json ... ``` fences and retry
    3. Find first { and last }, extract substring, retry
    4. Raise ValueError if all fail
    """
    # attempt 1: raw string might already be clean JSON
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        pass

    # attempt 2: strip markdown code fences
    stripped = re.sub(r"```(?:json)?\s*", "", raw)
    stripped = stripped.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # attempt 3: find the JSON object boundaries
    first_brace = raw.find("{")
    last_brace = raw.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        substring = raw[first_brace:last_brace + 1]
        try:
            return json.loads(substring)
        except json.JSONDecodeError:
            pass

    # all attempts failed — log the raw response for debugging
    logger.error("Failed to extract JSON from LLM response:\n%s", raw[:500])
    raise ValueError("Could not extract valid JSON from LLM response")
