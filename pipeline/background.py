import logging
from PIL import Image, ImageDraw

# Connected imports flushed to top
logger = logging.getLogger(__name__)

# Constants
NEGATIVE_PROMPT = "watermark, signature, UI elements, text, low quality, deformed, blurry, bad anatomy, double faces"

def generate_background_pair(
    pipe,
    prompt: str,
    negative_prompt: str | None = None,
    seed: int | None = None,
) -> tuple[Image.Image, Image.Image]:
    """Generates the master landscape background first at 1216x640,
    upscales it to 3440x1800, and crops the center 1800x1800 to yield
    the perfect square asset.
    
    This replaces multi-pass outpainting with a single, high-fidelity pass
    ensuring 100% seamless blending and absolute style consistency.
    """
    logger.info("Generating widescreen master background at 1216x640...")
    
    # Run the base pipeline with widescreen aspect ratio
    generator = None
    if seed is not None:
        import torch

        # CPU generator: same seed → same image regardless of GPU/offload setup
        generator = torch.Generator(device="cpu").manual_seed(int(seed))

    result = pipe(
        prompt=prompt,
        negative_prompt=negative_prompt or NEGATIVE_PROMPT,
        generator=generator,
        num_inference_steps=25,
        guidance_scale=7.5,
        height=640,
        width=1216
    )
    
    landscape_raw = result.images[0]
    
    # Upscale to the high-resolution master landscape (3440x1800)
    logger.info("Upscaling landscape version to 3440x1800...")
    landscape_high = landscape_raw.resize((3440, 1800), Image.Resampling.LANCZOS)
    
    # Crop the center 1800x1800 to get the square version
    logger.info("Cropping center 1800x1800 to generate square version...")
    left = (3440 - 1800) // 2
    right = left + 1800
    square_high = landscape_high.crop((left, 0, right, 1800))
    
    return square_high, landscape_high


# ---------------------------------------------------------------------------
# Square crop from the landscape master
# ---------------------------------------------------------------------------
# A crop is stored as fractions of the landscape so it survives resizing:
#   x = left edge / width, y = top edge / height, s = square side / height.
MIN_CROP_SIDE = 0.3  # zooming further than this upscales the SD output too much


def default_square_crop(width: int = 3440, height: int = 1800) -> dict:
    """Centered, full-height square (what generate_background_pair produces)."""
    return {"x": (1 - height / width) / 2, "y": 0.0, "s": 1.0}


def clamp_square_crop(crop: dict, width: int, height: int) -> dict:
    s = min(max(float(crop.get("s", 1.0)), MIN_CROP_SIDE), 1.0)
    max_x = 1 - s * height / width
    x = min(max(float(crop.get("x", 0.0)), 0.0), max_x)
    y = min(max(float(crop.get("y", 0.0)), 0.0), 1 - s)
    return {"x": x, "y": y, "s": s}


def crop_square(landscape: Image.Image, crop: dict, size: int = 1800) -> Image.Image:
    """Cut the square described by ``crop`` out of the landscape and scale it to ``size``."""
    w, h = landscape.size
    c = clamp_square_crop(crop, w, h)
    side = round(c["s"] * h)
    left = min(round(c["x"] * w), w - side)
    top = min(round(c["y"] * h), h - side)
    box = landscape.crop((left, top, left + side, top + side))
    return box if side == size else box.resize((size, size), Image.Resampling.LANCZOS)
