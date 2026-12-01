"""Beavertown Studio pipeline orchestrator (command line).

Usage: python main.py "How do beavers build dams?" [--dry-run] [--verbose]

Flow: preflight → content → hashtags → background → platform images → carousel
"""
import argparse
import json
import logging
import sys
from pathlib import Path
from pipeline.background import generate_background
from pipeline.carousel import generate_carousel
from pipeline.content import generate_content
from pipeline.hashtags import generate_hashtags
from pipeline.publisher import publish, publish_carousel, save_master_bg
from pipeline.text_overlay import generate_post_image
from utils.console import setup_logging, step_header, pipeline_banner, pipeline_complete
from utils.ollama_health import check_ollama
from utils.slugify import slugify

logger = logging.getLogger("main")

PLATFORMS_PATH = Path(__file__).parent / "config" / "platforms.json"


def load_platforms() -> dict:
    """Load platform configs (sizes, languages)."""
    with open(PLATFORMS_PATH) as f:
        return json.load(f)


def validate_topic(topic: str) -> str:
    """Enforce topic length constraints."""
    topic = topic.strip()
    if len(topic) < 10:
        raise ValueError(f"Topic too short ({len(topic)} chars, min 10)")
    if len(topic) > 200:
        raise ValueError(f"Topic too long ({len(topic)} chars, max 200)")
    return topic


def run(topic: str, dry_run: bool = False):
    """Execute the full pipeline for a given topic."""

    # Step 0: Preflight
    pipeline_banner(topic, dry_run)

    topic = validate_topic(topic)
    slug = slugify(topic)

    if not check_ollama():
        logger.error("Ollama is not running. Start it with: ollama serve")
        sys.exit(1)

    # Step 1: Content generation
    step_header(1, "Content Generation")
    content = generate_content(topic)
    logger.info("EN: %s", content.headline_en)
    logger.info("ES: %s", content.headline_es)

    # Step 1b: Hashtags
    hashtags = generate_hashtags(topic)

    # Step 2: Background
    step_header(2, "Background Generation")
    content_metadata = {
        "topic_category": content.topic_category,
        "emotional_register": content.emotional_register,
        "visual_motif": content.visual_motif
    }
    master_bg = generate_background(content_metadata)
    save_master_bg(slug, master_bg, dry_run=dry_run)

    # Step 3: Platform images
    step_header(3, "Platform Image Generation")
    platforms = load_platforms()

    headlines = {"en": content.headline_en, "es": content.headline_es}
    captions = {"en": content.caption_en, "es": content.caption_es}
    hashtag_lists = {"en": hashtags.hashtags_en, "es": hashtags.hashtags_es}

    created_paths = []

    for platform_name, config in platforms.items():
        width = config["width"]
        height = config["height"]

        for lang in config["languages"]:
            logger.info("  %s/%s (%dx%d)", platform_name, lang, width, height)

            post_img = generate_post_image(
                master_bg=master_bg,
                platform_name=platform_name,
                platform_width=width,
                platform_height=height,
                headline=headlines[lang],
            )

            path = publish(
                slug=slug,
                platform_name=platform_name,
                language=lang,
                post_image=post_img,
                caption=captions[lang],
                hashtags=hashtag_lists[lang],
                dry_run=dry_run,
            )
            created_paths.append(str(path))

    # Step 4: Carousel
    step_header(4, "Instagram Carousel")

    if "instagram" in platforms:
        ig_config = platforms["instagram"]
        ig_w, ig_h = ig_config["width"], ig_config["height"]

        for lang in ig_config["languages"]:
            carousel_slides = generate_carousel(
                master_bg=master_bg,
                platform_name="instagram",
                platform_width=ig_w,
                platform_height=ig_h,
                headline=headlines[lang],
                body_text=captions[lang],
                max_slides=10,
            )

            if carousel_slides:
                carousel_path = publish_carousel(
                    slug=slug,
                    platform_name="instagram",
                    language=lang,
                    slides=carousel_slides,
                    caption=f"{headlines[lang]}\n\n{captions[lang]}",
                    hashtags=hashtag_lists[lang],
                    dry_run=dry_run,
                )
                created_paths.append(str(carousel_path))
                logger.info("  carousel/%s: %d slides", lang, len(carousel_slides))
            else:
                logger.warning("  carousel/%s: no slides generated", lang)
    else:
        logger.info("  Instagram not configured, skipping.")

    # Summary
    pipeline_complete(created_paths, dry_run)


def main():
    parser = argparse.ArgumentParser(
        description="Generate social media posts from a topic"
    )
    parser.add_argument("topic", help="Topic string (e.g., 'How do beavers build dams?')")
    parser.add_argument("--dry-run", action="store_true",
                        help="Generate content but don't write files")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Show debug-level output")
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    try:
        run(args.topic, dry_run=args.dry_run)
    except Exception as e:
        logger.error("Pipeline failed: %s", e, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
