"""Ollama connectivity check before pipeline runs."""
import urllib.request
import urllib.error
import logging

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434"


def check_ollama() -> bool:
    """Ping Ollama API. Returns True if reachable, False otherwise."""
    try:
        req = urllib.request.Request(f"{OLLAMA_URL}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                logger.info("Ollama is running at %s", OLLAMA_URL)
                return True
    except (urllib.error.URLError, OSError) as e:
        logger.error("Ollama not reachable at %s: %s", OLLAMA_URL, e)
    return False
