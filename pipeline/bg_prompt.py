"""Deterministic Stable Diffusion prompt builder for the Background panel.

Every control in the panel maps to a fixed, tested fragment of the positive
prompt and of the negative prompt, so flipping one control changes exactly
those words and nothing else. Combined with a fixed seed this makes the
effect of each control visible and repeatable.

The model (DreamShaper 8, an SD 1.5 fine-tune) reads only the first 77 CLIP
tokens, so the fragments are kept short and the most important ones go first:
style + subject, then palette, mood and detail.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from PIL import Image

BASE_NEGATIVE = (
    "text, watermark, signature, logo, letters, UI elements, frame, border, "
    "low quality, blurry, deformed, jpeg artifacts"
)


@dataclass(frozen=True)
class Option:
    label: str
    lead: str = ""        # style only: phrase that introduces the subject
    positive: str = ""
    negative: str = ""
    stops: tuple[str, ...] = ()  # palette only: dark → light colors for the color lock


STYLES: dict[str, Option] = {
    "watercolor": Option(
        "Watercolor", "watercolor painting of",
        "soft wet edges, paper texture, painterly",
        "photo, 3d render, hard edges, vector"),
    "oil": Option(
        "Oil painting", "oil painting of",
        "visible brushstrokes, impasto, canvas texture",
        "photo, 3d render, flat vector, smooth"),
    "sketch": Option(
        "Hand-drawn sketch", "colored ink sketch of",
        "loose hand-drawn lines, colored pencil shading, sketchbook",
        "photo, 3d render, smooth gradients, glossy"),
    "flat": Option(
        "Flat illustration", "flat vector illustration of",
        "clean geometric shapes, minimal shading, graphic design",
        "photo, realistic, texture, noise, brushstrokes"),
    "3d": Option(
        "3D render", "3d render of",
        "soft clay materials, smooth surfaces, studio lighting",
        "painting, sketch, drawing, flat, photo"),
    "photo": Option(
        "Photograph", "professional photograph of",
        "35mm, natural light, sharp focus, realistic",
        "painting, illustration, drawing, cartoon, 3d render"),
    "abstract": Option(
        "Abstract", "abstract geometric composition inspired by",
        "layered shapes, modern art, no figures",
        "people, faces, photo, realistic objects"),
}

MOODS: dict[str, Option] = {
    "calm": Option("Calm", positive="calm serene atmosphere, soft diffused light",
                   negative="harsh light, chaotic"),
    "warm": Option("Warm", positive="warm golden hour light, cozy inviting atmosphere",
                   negative="cold blue light"),
    "bright": Option("Bright", positive="bright cheerful daylight, airy optimistic",
                     negative="dark, gloomy, night"),
    "dramatic": Option("Dramatic", positive="dramatic lighting, strong contrast, deep shadows",
                       negative="flat lighting, low contrast"),
    "moody": Option("Moody", positive="moody twilight, dim blue light, mysterious",
                    negative="bright daylight, cheerful"),
}

PALETTES: dict[str, Option] = {
    "brand": Option("Brand (river & bark)",
                    positive="deep river blue, warm bark brown and amber color palette",
                    negative="neon, pink, purple, rainbow",
                    stops=("#14181C", "#1F4E5F", "#6B4226", "#E0A040", "#F5EFE3")),
    "vibrant": Option("Vibrant",
                      positive="vibrant saturated colors, rich color palette",
                      negative="muted, grayscale, washed out",
                      stops=("#1A1446", "#D7263D", "#F49D37", "#FDF6A3")),
    "pastel": Option("Pastel",
                     positive="soft pastel colors, light airy palette",
                     negative="dark, saturated, neon, black",
                     stops=("#6C7A9C", "#A8C5DA", "#F4C7C3", "#FFF6EC")),
    "earthy": Option("Earthy",
                     positive="earthy tones, sage green, terracotta and cream",
                     negative="neon, blue, purple, saturated",
                     stops=("#2E2A24", "#6B7F6E", "#C4622D", "#F5F3EF")),
    "mono": Option("Monochrome",
                   positive="monochrome, black and white",
                   negative="color, colorful, saturated",
                   stops=("#000000", "#FFFFFF")),
}

DETAILS: dict[str, Option] = {
    "minimal": Option("Minimal",
                      positive="minimalist, simple composition, lots of empty space",
                      negative="cluttered, busy, many objects, intricate"),
    "balanced": Option("Balanced"),
    "rich": Option("Rich",
                   positive="highly detailed, intricate, rich textures",
                   negative="empty, plain, simple, minimalist"),
}

PALETTE_LOCK_STRENGTH = 0.45


@dataclass
class BackgroundSpec:
    # defaults = the bundled Beavertown example
    subject: str = "a beaver on top of a rock in the middle of a river"
    style: str = "sketch"
    mood: str = "dramatic"
    palette: str = "vibrant"
    detail: str = "balanced"
    palette_lock: bool = False
    seed: int = 1234

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "BackgroundSpec":
        spec = cls()
        choices = {"style": STYLES, "mood": MOODS, "palette": PALETTES, "detail": DETAILS}
        for key, value in (data or {}).items():
            if not hasattr(spec, key):
                continue
            if key in choices and value not in choices[key]:
                continue  # unknown or outdated option: keep the default
            setattr(spec, key, value)
        spec.seed = int(spec.seed)
        spec.palette_lock = bool(spec.palette_lock)
        return spec


@dataclass(frozen=True)
class BuiltPrompt:
    positive: str
    negative: str
    parts: dict[str, str] = field(default_factory=dict)  # control → words it contributed


def _join(*chunks: str) -> str:
    return ", ".join(c.strip().strip(",") for c in chunks if c and c.strip())


def build_prompt(spec: BackgroundSpec) -> BuiltPrompt:
    style = STYLES[spec.style]
    mood = MOODS[spec.mood]
    palette = PALETTES[spec.palette]
    detail = DETAILS[spec.detail]
    subject = " ".join(spec.subject.split()) or "an empty scene"

    parts = {
        "Style + subject": f"{style.lead} {subject}, {style.positive}",
        "Palette": palette.positive,
        "Mood": mood.positive,
        "Detail": detail.positive,
    }
    positive = _join(*parts.values(), "high quality")
    negative = _join(style.negative, palette.negative, mood.negative, detail.negative, BASE_NEGATIVE)
    return BuiltPrompt(positive=positive, negative=negative, parts=parts)


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def apply_palette_lock(image: Image.Image, palette: str,
                       strength: float = PALETTE_LOCK_STRENGTH) -> Image.Image:
    """Gradient-map the image onto the palette's colors and blend it back in.

    Stable Diffusion follows color words only loosely; this guarantees the
    result sits on the chosen palette while keeping the composition.
    """
    stops = [_hex_to_rgb(c) for c in PALETTES[palette].stops]
    if len(stops) < 2 or strength <= 0:
        return image
    lut: list[int] = []
    for channel in range(3):
        for level in range(256):
            pos = level / 255 * (len(stops) - 1)
            i = min(int(pos), len(stops) - 2)
            t = pos - i
            lut.append(round(stops[i][channel] * (1 - t) + stops[i + 1][channel] * t))
    gray = image.convert("L").convert("RGB")
    mapped = gray.point(lut)
    return Image.blend(image.convert("RGB"), mapped, strength)


def count_clip_tokens(text: str) -> int | None:
    """Token count as the SD text encoder sees it (None if the tokenizer isn't cached)."""
    try:
        from transformers import CLIPTokenizer

        tok = _TOKENIZER.get("t")
        if tok is None:
            tok = CLIPTokenizer.from_pretrained(
                "Lykon/dreamshaper-8", subfolder="tokenizer", local_files_only=True)
            _TOKENIZER["t"] = tok
        return len(tok(text).input_ids)
    except Exception:
        return None


_TOKENIZER: dict = {}
CLIP_MAX_TOKENS = 77
