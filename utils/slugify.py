"""Sanitize topic strings into filesystem-safe directory names."""
import re
import unicodedata


def slugify(text: str) -> str:
    """Convert topic string to a safe, readable directory slug.

    "How do beavers build dams?" → "how-do-beavers-build-dams"
    """
    # normalize unicode, strip accents
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    # lowercase, replace non-alphanumeric with hyphens
    text = re.sub(r"[^\w\s-]", "", text.lower())
    text = re.sub(r"[\s_]+", "-", text.strip())
    text = re.sub(r"-+", "-", text).strip("-")
    # cap length to avoid filesystem issues
    return text[:80]
