"""Pydantic schemas for LLM structured output validation.

Keys must match EXACTLY what the prompt tells the model to output.
If you change the prompt JSON keys, update these schemas to match.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

class ContentOutput(BaseModel):
    headline_en: str = Field(max_length=60)
    headline_es: str = Field(max_length=60)
    subline_en: str = Field(default="")
    subline_es: str = Field(default="")
    caption_en: str
    caption_es: str
    carousel_slides_en: list[str] = Field(min_length=3, max_length=10)
    carousel_slides_es: list[str] = Field(min_length=3, max_length=10)
    topic_category: str = Field(default="general")
    emotional_register: str = Field(default="educational")
    visual_motif: str = Field(default="neutral")

    @field_validator('headline_en', 'headline_es', mode='before')
    @classmethod
    def truncate_headline(cls, v: str) -> str:
        return v[:60]  # Hard cut at 60, no mercy

    @field_validator('carousel_slides_en', 'carousel_slides_es', mode='after')
    @classmethod
    def check_slide_length(cls, v: list[str]) -> list[str]:
        for idx, slide in enumerate(v):
            slide = slide.strip()
            if len(slide) > 100:
                # Truncate to at most 100 characters, but complete the sentence/word boundary cleanly
                truncated = slide[:100]
                last_sentence_end = -1
                
                # Check for standard sentence completions (. , ! , ? )
                for punct in [". ", "! ", "? ", ".", "!", "?"]:
                    pos = truncated.rfind(punct)
                    # Only truncate if we retain a reasonable amount of text (at least 80 chars)
                    if pos > 80:
                        end_pos = pos + 1 if punct in [".", "!", "?"] else pos + len(punct)
                        last_sentence_end = max(last_sentence_end, end_pos)
                
                if last_sentence_end != -1:
                    v[idx] = truncated[:last_sentence_end].strip()
                else:
                    # Fallback: Truncate at the last word boundary and add ellipsis
                    last_space = truncated.rfind(" ")
                    if last_space > 80:
                        v[idx] = truncated[:last_space].strip() + "..."
                    else:
                        v[idx] = truncated.strip()
            else:
                v[idx] = slide
        return v

class GeometryItem(BaseModel):
    type: str
    points: list[tuple[float, float]]
    color: Literal["tertiary", "on_surface", "secondary", "outline_variant", "surface_container"]
    opacity: float = Field(ge=0.0, le=1.0)

class LayerSpec(BaseModel):
    base_color: str
    grid: dict  # expected keys: enabled (bool), spacing (int), opacity (float)
    card_zone: dict  # expected keys: x_norm (float), elevation_level (int), side (str)
    geometry: list[GeometryItem]
    headline_max_width_pct: float = Field(ge=0.1, le=1.0)
    mood_token: str
    accent_role: Literal["stroke_only", "fill_wash", "text_only", "geometry_primary"]

class HashtagOutput(BaseModel):
    """Schema for llama3.2 hashtag generation output."""
    hashtags_en: list[str]
    hashtags_es: list[str]
