"""
Carousel Generation
===================

Generates Instagram multi-slide carousels by splitting caption body text into
readable semantic chunks and rendering each as a slide using the master background.
"""

import logging
from typing import List

from PIL import Image, ImageDraw

from pipeline.text_overlay import generate_post_image, _load_font, FONT_SIZE, PAD_Y

logger = logging.getLogger("carousel")


def generate_carousel_slide(
    master_bg: Image.Image,
    platform_width: int,
    platform_height: int,
    text: str,
    slide_index: int,
    total_slides: int,
    text_color: str = "#FFFFFF",
    stroke_color: str = "#14181C",
    text_size: int = 64,
    line_spacing: int = 10,
    alignment: str = "Center",
) -> Image.Image:
    """Render a single carousel slide by wrapping the master post generator."""
    
    # 1. Generate the base text overlay exactly as a standard post would
    slide = generate_post_image(
        master_bg=master_bg,
        platform_name="instagram_carousel",
        platform_width=platform_width,
        platform_height=platform_height,
        headline=text,
        text_color=text_color,
        stroke_color=stroke_color,
        text_size=text_size,
        line_spacing=line_spacing,
        alignment=alignment
    )

    return slide


def generate_carousel(
    master_bg: Image.Image,
    platform_name: str,
    platform_width: int,
    platform_height: int,
    headline: str,
    slides_text: list[str],
    text_color: str = "#FFFFFF",
    stroke_color: str = "#14181C",
    text_size: int = 64,
    line_spacing: int = 10,
    alignment: str = "Center",
) -> List[Image.Image]:
    """Generate a full carousel: Title slide first, then body splits."""
    slides = []
    total = len(slides_text) + 1 if slides_text else 1
    
    logger.debug("  Rendering carousel slide 1/%d (TITLE) for %s", total, platform_name)
    title_slide = generate_carousel_slide(
        master_bg=master_bg,
        platform_width=platform_width,
        platform_height=platform_height,
        text=headline,
        slide_index=1,
        total_slides=total,
        text_color=text_color,
        stroke_color=stroke_color,
        text_size=text_size,
        line_spacing=line_spacing,
        alignment=alignment
    )
    slides.append(title_slide)
    
    for idx, chunk in enumerate(slides_text, 2):
        logger.debug("  Rendering carousel slide %d/%d (BODY) for %s", idx, total, platform_name)
        slide = generate_carousel_slide(
            master_bg=master_bg,
            platform_width=platform_width,
            platform_height=platform_height,
            text=chunk,
            slide_index=idx,
            total_slides=total,
            text_color=text_color,
            stroke_color=stroke_color,
            text_size=text_size,
            line_spacing=line_spacing,
            alignment=alignment
        )
        slides.append(slide)

    return slides
