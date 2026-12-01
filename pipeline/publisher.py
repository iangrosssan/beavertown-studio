"""Step 4: Export generated assets to output/ directory structure.

Creates the folder hierarchy: output/<date>_<slug>/<platform>/<lang>/
Saves post images, captions, and hashtags as files.
"""
import json
import logging
import shutil
from datetime import date, datetime
from pathlib import Path
from typing import List, Dict

from PIL import Image

logger = logging.getLogger(__name__)

OUTPUT_DIR = Path(__file__).parent.parent / "output"

def get_output_dir(slug: str) -> Path:
    """Get the base output directory for a given topic slug."""
    import re
    if re.match(r"^\d{4}-\d{2}-\d{2}_", slug):
        return OUTPUT_DIR / slug
    today = date.today().isoformat()
    return OUTPUT_DIR / f"{today}_{slug}"

def save_master_bg(slug: str, square_bg_path: str, landscape_bg_path: str = None, traits: dict = None) -> Path:
    """Save the master background images (square and/or landscape) and metadata."""
    bg_dir = get_output_dir(slug)
    bg_dir.mkdir(parents=True, exist_ok=True)
    
    # Save the square background (always required as base)
    if square_bg_path and Path(square_bg_path).exists():
        shutil.copy(square_bg_path, bg_dir / "master_bg_square.png")
        # For backwards compatibility with standard single master_bg reads:
        shutil.copy(square_bg_path, bg_dir / "master_bg.png")
        
    # Save the landscape background if generated
    if landscape_bg_path and Path(landscape_bg_path).exists():
        shutil.copy(landscape_bg_path, bg_dir / "master_bg_landscape.png")
    
    # Save metadata
    meta_path = bg_dir / "metadata.json"
    metadata = {}
    if meta_path.exists():
        with open(meta_path, "r") as f:
            metadata = json.load(f)
            
    metadata.update({
        "phase": 2,
        "bg_traits": traits or {},
        "timestamp": datetime.now().isoformat()
    })
    
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)
        
    logger.debug("Saved master backgrounds and metadata: %s", bg_dir)
    return bg_dir

def save_text_content(slug: str, content_edited: dict) -> Path:
    """Save the edited plain text content."""
    out_dir = get_output_dir(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # Save raw JSON
    with open(out_dir / "content.json", "w", encoding="utf-8") as f:
        json.dump(content_edited, f, indent=2, ensure_ascii=False)
        
    # Save individual captions
    if "caption_en" in content_edited:
        (out_dir / "caption_en.md").write_text(content_edited["caption_en"], encoding="utf-8")
    if "caption_es" in content_edited:
        (out_dir / "caption_es.md").write_text(content_edited["caption_es"], encoding="utf-8")
        
    logger.debug("Saved plain text content: %s", out_dir)
    return out_dir

def save_composed_images(slug: str, rendered_images: Dict[str, str]) -> Path:
    """Move temp rendered images to their final platform directories.
    
    rendered_images format: {"instagram/en/post": "/tmp/...", "instagram/en/carousel/slide_01": "/tmp/..."}
    """
    out_dir = get_output_dir(slug)
    
    for relative_path, temp_path in rendered_images.items():
        if not Path(temp_path).exists():
            continue
            
        final_path = out_dir / relative_path
        # Ensure parent dirs exist
        final_path.parent.mkdir(parents=True, exist_ok=True)
        # Move file
        shutil.copy(temp_path, final_path)
        
    logger.debug("Saved %d composed images to %s", len(rendered_images), out_dir)
    return out_dir

def save_hashtags_and_finalize(slug: str, hashtags_edited: dict) -> Path:
    """Save final hashtags and mark pipeline as complete."""
    out_dir = get_output_dir(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    with open(out_dir / "hashtags.json", "w", encoding="utf-8") as f:
        json.dump(hashtags_edited, f, indent=2, ensure_ascii=False)
        
    # Update metadata
    meta_path = out_dir / "metadata.json"
    metadata = {}
    if meta_path.exists():
        with open(meta_path, "r") as f:
            metadata = json.load(f)
            
    metadata.update({
        "status": "complete",
        "timestamp_complete": datetime.now().isoformat()
    })
    
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)
        
    logger.debug("Pipeline finalized for slug: %s", slug)
    return out_dir

# ---------------------------------------------------------------------------
# Legacy Functions (for CLI main.py compatibility during transition)
# ---------------------------------------------------------------------------

def publish(slug: str, platform_name: str, language: str, post_image: Image.Image, caption: str, hashtags: list[str], dry_run: bool = False) -> Path:
    post_dir = get_output_dir(slug) / platform_name / language
    if dry_run: return post_dir
    post_dir.mkdir(parents=True, exist_ok=True)
    post_image.save(str(post_dir / "post.png"), "PNG")
    (post_dir / "caption.md").write_text(caption, encoding="utf-8")
    (post_dir / "hashtags.md").write_text(" ".join(hashtags), encoding="utf-8")
    return post_dir

def publish_carousel(slug: str, platform_name: str, language: str, slides: List[Image.Image], caption: str, hashtags: List[str], dry_run: bool = False) -> Path:
    run_dir = get_output_dir(slug) / platform_name / language / "carousel"
    if dry_run: return run_dir
    run_dir.mkdir(parents=True, exist_ok=True)
    for idx, slide_img in enumerate(slides, 1):
        slide_img.save(run_dir / f"slide_{idx:02d}.png", "PNG")
    return run_dir
