"""Step 3: Crop master background to platform size, overlay headline text.

Takes the 1200×1200 master canvas, crops/resizes to target platform dimensions,
then renders the headline text centered with brand fonts.
Fixed font size (64px) + textwrap for multi-line. No dynamic scaling in v1.
"""
import json
import logging
import textwrap
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

def clean_text_for_overlay(text: str) -> str:
    """Strip emojis, markdown formatting, and quotes to ensure clean image text."""
    # 1. Strip emojis to prevent 'tofu' squares
    emoji_pattern = re.compile(
        "["
        "\U0001f600-\U0001f64f"
        "\U0001f300-\U0001f5ff"
        "\U0001f680-\U0001f6ff"
        "\U0001f1e0-\U0001f1ff"
        "\U00002600-\U000026FF"
        "\U00002700-\U000027BF"
        "]+", flags=re.UNICODE)
    text = emoji_pattern.sub(r'', text)

    # 2. Remove markdown bold/italics symbols
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    text = re.sub(r'\*(.*?)\*', r'\1', text)
    
    # 3. Clean up list asterisks, replacing with a simple dash
    text = re.sub(r'^\s*\*\s+', '- ', text, flags=re.MULTILINE)
    
    # 4. Remove standalone leftover asterisks and quotes
    text = text.replace('**', '').replace('*', '').replace('"', '')
    
    return text.strip()

CONFIG_DIR = Path(__file__).parent.parent / "config"
FONTS_DIR = Path(__file__).parent.parent / "fonts"

# load overlay settings once
with open(CONFIG_DIR / "brand_tokens.json") as _f:
    _tokens = json.load(_f)

TEXT_COLOR = _tokens.get("colors", {}).get("white", "#FFFFFF")
STROKE_COLOR = _tokens.get("colors", {}).get("ink", "#14181C")
STROKE_WIDTH = 2
PAD_X = 60
PAD_Y = 60

with open(CONFIG_DIR / "settings.json") as _f:
    _settings = json.load(_f)
    _text_settings = _settings["text_overlay"]

FONT_FILE = _text_settings["headline_font"]
FONT_SIZE = _text_settings["headline_size"]
LINE_SPACING = _text_settings["line_spacing"]


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    """Load Fraunces variable font, fallback to default if missing."""
    font_path = FONTS_DIR / FONT_FILE
    if font_path.exists():
        return ImageFont.truetype(str(font_path), size)

    # try alternative filename
    alt = FONTS_DIR / "Fraunces-Variable.ttf"
    if alt.exists():
        return ImageFont.truetype(str(alt), size)

    logger.warning("Font %s not found, using default", font_path)
    return ImageFont.load_default()


def _crop_to_platform(master: Image.Image, width: int, height: int) -> Image.Image:
    """Center-crop master canvas to target platform aspect ratio.

    Strategy: scale master so it covers the target dimensions, then center-crop.
    """
    mw, mh = master.size
    # scale factor to cover target
    scale = max(width / mw, height / mh)
    new_w = int(mw * scale)
    new_h = int(mh * scale)

    resized = master.resize((new_w, new_h), Image.LANCZOS)

    # center crop
    left = (new_w - width) // 2
    top = (new_h - height) // 2
    return resized.crop((left, top, left + width, top + height))


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Word-wrap text to fit within max_width pixels.

    Uses textwrap for initial split, then measures with font metrics.
    """
    # estimate chars per line based on average char width
    avg_char_width = font.getlength("A")
    chars_per_line = max(1, int(max_width / avg_char_width))

    # start with textwrap estimate, refine if needed
    lines = textwrap.wrap(text, width=chars_per_line)

    # verify each line fits, re-wrap tighter if not
    for line in lines:
        if font.getlength(line) > max_width:
            chars_per_line = max(1, chars_per_line - 2)
            lines = textwrap.wrap(text, width=chars_per_line)
            break

    return lines


def generate_post_image(
    master_bg: Image.Image,
    platform_name: str,
    platform_width: int,
    platform_height: int,
    headline: str,
    text_color: str = TEXT_COLOR,
    stroke_color: str = STROKE_COLOR,
    text_size: int = FONT_SIZE,
    line_spacing: int = LINE_SPACING,
    alignment: str = "Center",
) -> Image.Image:
    """Crop master to platform size and overlay headline text.

    Text is center-aligned both horizontally and vertically,
    with 60px padding and a dark stroke for contrast on dark backgrounds.
    """
    # crop master to platform dimensions
    img = _crop_to_platform(master_bg, platform_width, platform_height)
    draw = ImageDraw.Draw(img)

    font = _load_font(text_size)
    max_text_width = platform_width - (PAD_X * 2)

    # wrap headline into lines
    safe_headline = clean_text_for_overlay(headline)
    lines = _wrap_text(safe_headline, font, max_text_width)

    # measure total text block height
    line_heights = []
    line_widths = []
    for line in lines:
        bbox = font.getbbox(line)
        line_heights.append(bbox[3] - bbox[1])
        line_widths.append(font.getlength(line))

    total_height = sum(line_heights) + line_spacing * (len(lines) - 1)

    # start y: vertical alignment
    if "Top" in alignment:
        y = PAD_Y
    elif "Bottom" in alignment:
        y = platform_height - PAD_Y - total_height
    else: # Center vertical
        y = (platform_height - total_height) // 2

    for i, line in enumerate(lines):
        line_width = line_widths[i]
        
        # x: horizontal alignment
        if "Left" in alignment:
            x = PAD_X
        elif "Right" in alignment:
            x = platform_width - PAD_X - line_width
        else: # Center horizontal
            x = (platform_width - line_width) // 2

        # draw text with stroke for contrast (Trap 2 fix)
        draw.text(
            (x, y),
            line,
            font=font,
            fill=text_color,
            stroke_width=STROKE_WIDTH,
            stroke_fill=stroke_color,
        )

        y += line_heights[i] + line_spacing

    logger.info("Generated %s post: %dx%d, %d lines",
                platform_name, platform_width, platform_height, len(lines))

    return img
