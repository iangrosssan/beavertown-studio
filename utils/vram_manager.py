import gc
import json
import logging
import os
from contextlib import contextmanager
from pathlib import Path
import requests

# Native CUDA allocation configuration to prevent memory fragmentation on low VRAM GPUs
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

import torch
from diffusers import StableDiffusionPipeline, StableDiffusionInpaintPipeline

# Connected imports flushed to top
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
SETTINGS_PATH = PROJECT_ROOT / "config" / "settings.json"

def _ollama_stop():
    """Reads settings.json and issues unload commands (keep_alive=0) to Ollama models."""
    if not SETTINGS_PATH.exists():
        logger.warning(f"Settings file not found at {SETTINGS_PATH}. Skipping Ollama VRAM unload.")
        return

    try:
        with open(SETTINGS_PATH, "r") as f:
            settings = json.load(f)
        
        # Collect models from ollama settings section
        ollama_settings = settings.get("ollama", {})
        models_to_unload = []
        
        # Read standard model keys
        for key in ["content_model", "hashtag_model"]:
            if key in ollama_settings:
                models_to_unload.append(ollama_settings[key])
                
        # Also check for dictionary of models just in case it is structured that way
        if "models" in ollama_settings and isinstance(ollama_settings["models"], dict):
            models_to_unload.extend(ollama_settings["models"].values())

        # Uniquify models list to prevent redundant calls
        models_to_unload = list(set(models_to_unload))
        ollama_url = ollama_settings.get("url", "http://localhost:11434").rstrip("/")

        for model in models_to_unload:
            if not model:
                continue
            logger.info(f"Attempting to unload Ollama model: {model}")
            try:
                # keep_alive: 0 unloads the model from GPU immediately
                response = requests.post(
                    f"{ollama_url}/api/generate",
                    json={"model": model, "keep_alive": 0},
                    timeout=5
                )
                if response.status_code == 200:
                    logger.info(f"Successfully sent unload instruction for {model}")
                else:
                    logger.warning(f"Ollama returned status code {response.status_code} for {model}")
            except requests.exceptions.ConnectionError:
                # Silent catch if Ollama is not running as per user instruction
                logger.info(f"Ollama is not running. Connection failed when trying to unload {model}.")
            except Exception as e:
                logger.error(f"Failed to unload Ollama model {model}: {e}")

    except Exception as e:
        logger.error(f"Error while reading settings or communicating with Ollama: {e}")

@contextmanager
def vram_context(pipeline_type: str = "base"):
    """Foolproof VRAM manager to allocate Stable Diffusion 1.5 (DreamShaper 8) models.
    
    1. Unloads active Ollama models.
    2. Initializes and yields the requested pipeline with fp16 + attention slicing.
    3. Guarantees model deletion and torch empty cache cleanup on exit/failure.
    """
    # Step 1: Force unload Ollama to clear VRAM
    _ollama_stop()

    pipe = None
    try:
        # Step 2: Initialize Stable Diffusion 1.5 pipeline locally (DreamShaper 8)
        model_id = "Lykon/dreamshaper-8"
        logger.info(f"Initializing local Stable Diffusion 1.5 ({pipeline_type}) on CUDA...")
        
        if pipeline_type == "base":
            pipe = StableDiffusionPipeline.from_pretrained(
                model_id,
                torch_dtype=torch.float16,
                variant="fp16",            # only the fp16 weights are cached locally
                local_files_only=True
            ).to("cuda")
        elif pipeline_type == "inpaint":
            pipe = StableDiffusionInpaintPipeline.from_pretrained(
                model_id,
                torch_dtype=torch.float16,
                variant="fp16",            # only the fp16 weights are cached locally
                local_files_only=True
            ).to("cuda")
        else:
            raise ValueError(f"Unknown pipeline_type: {pipeline_type}")

        # Optimize for 6GB VRAM constraint
        pipe.enable_attention_slicing()
        
        yield pipe

    finally:
        # Step 3: Absolute cleanup to allow Ollama back in VRAM
        if pipe is not None:
            logger.info("Cleaning up Stable Diffusion pipeline VRAM...")
            del pipe
        gc.collect()
        torch.cuda.empty_cache()
        logger.info("GPU VRAM cleared.")
