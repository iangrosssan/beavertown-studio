import os
import shutil
import tempfile
import uuid
from pathlib import Path
from PIL import Image

def save_temp_image(img: Image.Image, prefix: str = "bg") -> str:
    """Save a PIL Image to a temporary path and return the path as a string.
    
    This is used to store images in Streamlit's session_state safely without
    pickling large PIL objects.
    """
    path = os.path.join(tempfile.gettempdir(), f"social_pipe_{prefix}_{uuid.uuid4().hex}.png")
    img.save(path, "PNG")
    return path

def atomic_write_dir(final_dir: Path, write_fn):
    """Write to a directory atomically to prevent partial writes on crash.
    
    Creates a temporary directory, executes write_fn(tmp_dir), and if
    successful, renames it to final_dir.
    """
    tmp_dir = final_dir.with_suffix(".tmp")
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        write_fn(tmp_dir)
        if final_dir.exists():
            shutil.rmtree(final_dir)
        os.rename(tmp_dir, final_dir)
    except Exception:
        # Clean up temp dir if the write failed
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        raise
