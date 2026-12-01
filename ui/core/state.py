import hashlib
import json
import os
import re
from pathlib import Path
from typing import Optional
import streamlit as st

PROJECT_ROOT = Path(__file__).parent.parent.parent

# ---------------------------------------------------------------------------
# Centralized Predetermined Defaults
# ---------------------------------------------------------------------------
# Defaults reproduce the bundled Beavertown example (examples/beaver-facts/)
DEFAULT_TOPIC = "Castores"
DEFAULT_CONTENT_INTENT = "datos curiosos sobre castores"
DEFAULT_CONTENT_NEGATIVE = "Do not use emojis. Do not use hashtags in the main text."
DEFAULT_CONTENT_MAX_LEN = 450


DEFAULT_H_INTENT = "beavers are cool"
DEFAULT_H_NEGATIVE = "do not use spam tags like #followforfollow"
DEFAULT_H_MAX = 7

EXAMPLE_DIR = PROJECT_ROOT / "examples" / "beaver-facts"
EXAMPLE_SLUG = "2026-11-30_castores"


def install_example_session() -> Optional[str]:
    """On a fresh checkout (no sessions in output/), copy the bundled Beavertown example
    into output/ and make it the active session. Returns its slug, or None if skipped."""
    import shutil
    from PIL import Image

    output_dir = PROJECT_ROOT / "output"
    if not EXAMPLE_DIR.exists():
        return None
    if output_dir.exists() and any((d / "content.json").exists() for d in output_dir.iterdir() if d.is_dir()):
        return None
    target = output_dir / EXAMPLE_SLUG
    target.mkdir(parents=True, exist_ok=True)
    for src in EXAMPLE_DIR.iterdir():
        if src.suffix == ".jpg":  # backgrounds ship as JPEG to keep the repo small
            img = Image.open(src).convert("RGB")
            img.save(target / f"{src.stem}.png")
            if src.stem == "master_bg_square":
                img.save(target / "master_bg.png")
        else:
            shutil.copy(src, target / src.name)
    save_active_session_pointer(EXAMPLE_SLUG)
    return EXAMPLE_SLUG


def save_active_session_pointer(slug: str):
    """Save the currently active session slug to a persistent file."""
    active_path = PROJECT_ROOT / "output" / "active_session.json"
    active_path.parent.mkdir(exist_ok=True)
    with open(active_path, "w") as f:
        json.dump({"active_slug": slug}, f)

def get_active_session_pointer() -> Optional[str]:
    """Retrieve the active session slug from the persistent pointer file."""
    active_path = PROJECT_ROOT / "output" / "active_session.json"
    if active_path.exists():
        try:
            with open(active_path, "r") as f:
                data = json.load(f)
            return data.get("active_slug")
        except Exception:
            pass
    return None

def clear_active_session_pointer():
    """Remove the active session pointer file."""
    active_path = PROJECT_ROOT / "output" / "active_session.json"
    if active_path.exists():
        try:
            os.remove(active_path)
        except Exception:
            pass

def load_session_by_slug(selected_session: str):
    """Load session state from an output folder slug."""
    output_dir = PROJECT_ROOT / "output"
    session_path = output_dir / selected_session
    if not session_path.exists():
        return
        
    # 1. Restore Slug & Topic
    st.session_state.run_slug = selected_session
    topic_str = selected_session[11:].replace("-", " ").capitalize() if len(selected_session) > 11 else selected_session
    st.session_state.run_topic_str = topic_str
    
    restore_session_prompts(session_path)

    # 2. Restore Content Workstation
    content_json_path = session_path / "content.json"
    if content_json_path.exists():
        with open(content_json_path, "r", encoding="utf-8") as f:
            content_data = json.load(f)
        st.session_state.content_raw = content_data
        st.session_state.content_edited = content_data.copy()
        st.session_state.content_approved = True
    else:
        st.session_state.content_raw = None
        st.session_state.content_edited = None
        st.session_state.content_approved = False
        
    # 3. Restore Background Workstation
    bg_square = session_path / "master_bg_square.png"
    if not bg_square.exists():
        bg_square = session_path / "backgrounds" / "master_bg_square.png"
        
    bg_landscape = session_path / "master_bg_landscape.png"
    if not bg_landscape.exists():
        bg_landscape = session_path / "backgrounds" / "master_bg_landscape.png"
        
    bg_meta = session_path / "metadata.json"
    if not bg_meta.exists():
        bg_meta = session_path / "backgrounds" / "metadata.json"
    
    st.session_state.bg_square_path = str(bg_square) if bg_square.exists() else None
    st.session_state.bg_landscape_path = str(bg_landscape) if bg_landscape.exists() else None
    
    if st.session_state.bg_landscape_path:
        st.session_state.bg_candidate_path = st.session_state.bg_landscape_path
        st.session_state.is_landscape = True
    else:
        st.session_state.bg_candidate_path = st.session_state.bg_square_path
        st.session_state.is_landscape = False
        
    if st.session_state.bg_candidate_path:
        st.session_state.bg_approved = True
        if bg_meta.exists():
            try:
                with open(bg_meta, "r") as f:
                    meta = json.load(f)
                st.session_state.bg_traits = meta.get("bg_traits", {})
                st.session_state.sd_prompt_editor = st.session_state.bg_traits.get("sd_prompt", "")
                restore_background_controls(st.session_state.bg_traits)
            except Exception:
                pass
    else:
        st.session_state.bg_approved = False
        st.session_state.bg_traits = None
        st.session_state.sd_prompt_editor = ""
        
    # 4. Restore Hashtags Workstation
    hashtags_json_path = session_path / "hashtags.json"
    if hashtags_json_path.exists():
        with open(hashtags_json_path, "r", encoding="utf-8") as f:
            hash_data = json.load(f)
        st.session_state.hashtags_raw = hash_data
        st.session_state.hashtags_edited = hash_data.copy()
        st.session_state.hashtags_approved = True
    else:
        st.session_state.hashtags_raw = None
        st.session_state.hashtags_edited = None
        st.session_state.hashtags_approved = False
        
    # 5. Restore Ensemble Workstation
    st.session_state.rendered_images = {}
    st.session_state.ensemble_approved = False
    st.session_state.ensemble_input_hash = None
    
    for platform in ["facebook", "instagram", "linkedin"]:
        plat_dir = session_path / platform
        if plat_dir.exists():
            for p in plat_dir.rglob("*.png"):
                relative_path = p.relative_to(session_path)
                st.session_state.rendered_images[str(relative_path)] = str(p)
                
    if st.session_state.rendered_images:
        st.session_state.ensemble_approved = True
        
        # Load saved ensemble styling to prevent it from going stale and resetting
        style_file = session_path / "ensemble_style.json"
        style_data = {
            "text_color": "#FFFFFF",
            "text_outline": "#14181C",
            "text_size": 64,
            "line_spacing": 10,
            "alignment": "Top Right"
        }
        if style_file.exists():
            with open(style_file, "r") as f:
                style_data.update(json.load(f))
                
        # Inject into session state so the widgets pick them up
        st.session_state.e_text_color = style_data["text_color"]
        st.session_state.e_text_outline = style_data["text_outline"]
        st.session_state.e_text_size = style_data["text_size"]
        st.session_state.e_text_spacing = style_data["line_spacing"]
        st.session_state.e_text_align = style_data["alignment"]

        # Compute the hash to prevent it from appearing immediately stale.
        state_data = {
            "content": st.session_state.content_edited,
            "bg_square": st.session_state.bg_square_path,
            "bg_landscape": st.session_state.bg_landscape_path,
            "text_color": style_data["text_color"],
            "text_outline": style_data["text_outline"],
            "text_size": style_data["text_size"],
            "line_spacing": style_data["line_spacing"],
            "alignment": style_data["alignment"]
        }
        st.session_state.ensemble_input_hash = hashlib.sha256(json.dumps(state_data, sort_keys=True).encode()).hexdigest()

def get_pipeline_slug(topic: str) -> str:
    clean = re.sub(r"[^\w\s-]", "", topic.lower())
    return re.sub(r"[-\s]+", "-", clean).strip("-")

def reset_session(new_topic: Optional[str] = None):
    # Delete temporary images from disk
    for path_key in ["bg_candidate_path", "bg_square_path", "bg_landscape_path"]:
        path = st.session_state.get(path_key)
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
    if st.session_state.get("rendered_images"):
        for path in st.session_state.rendered_images.values():
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception:
                    pass
    
    # Clear all session state keys except the new-session name box
    clear_active_session_pointer()
    for key in list(st.session_state.keys()):
        if key not in ["new_session_name_input"]:
            try:
                del st.session_state[key]
            except KeyError:
                pass
            
    if new_topic:
        print(f"\n[Core] Starting new session: '{new_topic}'")
        st.session_state.run_topic_str = new_topic
        st.session_state.run_slug = get_pipeline_slug(new_topic)
        
        # Create the directory so it shows up in dropdowns immediately
        session_dir = PROJECT_ROOT / "output" / st.session_state.run_slug
        session_dir.mkdir(parents=True, exist_ok=True)
        print(f"[Core] Created session directory: {session_dir}")
        
        save_active_session_pointer(st.session_state.run_slug)
        print(f"[Core] Active session pointer updated to: {st.session_state.run_slug}\n")
    else:
        print("\n[Core] Resetting to empty session state.\n")
        
    st.rerun()

_BG_KEYS = {
    "subject": "bg_subject", "style": "bg_style", "mood": "bg_mood",
    "palette": "bg_palette", "detail": "bg_detail",
    "palette_lock": "bg_lock", "seed": "bg_seed",
}


def background_spec_from_state():
    """Current Background panel controls as a BackgroundSpec."""
    from pipeline.bg_prompt import BackgroundSpec

    return BackgroundSpec.from_dict({
        field: st.session_state[key]
        for field, key in _BG_KEYS.items() if key in st.session_state
    })


def restore_background_controls(traits: dict | None):
    """Put a saved background's controls back into the panel widgets."""
    spec = (traits or {}).get("spec")
    if not spec:
        return
    for field, key in _BG_KEYS.items():
        if field in spec:
            st.session_state[key] = spec[field]
    if (traits or {}).get("manual_prompt"):
        st.session_state.bg_override = True
        st.session_state.bg_override_text = traits.get("sd_prompt", "")


# Content and hashtag prompt widgets: session-state key -> (prompts.json section, field, default)
PROMPT_WIDGETS = {
    "c_intent": ("content", "intent_prompt", DEFAULT_CONTENT_INTENT),
    "c_negative": ("content", "negative_prompt", DEFAULT_CONTENT_NEGATIVE),
    "c_max_len": ("content", "max_caption_length", DEFAULT_CONTENT_MAX_LEN),
    "h_intent": ("hashtags", "intent_prompt", DEFAULT_H_INTENT),
    "h_negative": ("hashtags", "negative_prompt", DEFAULT_H_NEGATIVE),
    "h_max": ("hashtags", "max_hashtags", DEFAULT_H_MAX),
}


def init_prompt_widgets():
    """Give the prompt widgets their defaults through session state (once)."""
    for key, (_, _, default) in PROMPT_WIDGETS.items():
        st.session_state.setdefault(key, default)


def save_session_prompts():
    """Store the current content/hashtag prompts in the active session folder (prompts.json)."""
    slug = st.session_state.get("run_slug")
    if not slug:
        return
    data: dict = {}
    for key, (section, field, default) in PROMPT_WIDGETS.items():
        data.setdefault(section, {})[field] = st.session_state.get(key, default)
    session_dir = PROJECT_ROOT / "output" / slug
    session_dir.mkdir(parents=True, exist_ok=True)
    (session_dir / "prompts.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def restore_session_prompts(session_path: Path):
    """Load a session's prompts.json into the widgets; sessions without one get the defaults."""
    saved: dict = {}
    path = session_path / "prompts.json"
    if path.exists():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            saved = {}
    for key, (section, field, default) in PROMPT_WIDGETS.items():
        st.session_state[key] = saved.get(section, {}).get(field, default)


def save_pipeline_state(c_intent, c_negative, c_max_len, h_intent, h_negative, h_max):
    
    state = {
        "content": {
            "intent_prompt": c_intent,
            "negative_prompt": c_negative,
            "max_caption_length": c_max_len,
            "topic": st.session_state.get("run_topic_str", "")
        },
        "background": background_spec_from_state().to_dict(),
        "hashtags": {
            "intent_prompt": h_intent,
            "negative_prompt": h_negative,
            "max_hashtags": h_max,
            "topic": st.session_state.get("run_topic_str", "")
        }
    }
    save_session_prompts()
    state_path = PROJECT_ROOT / "output" / "pipeline_state.json"
    state_path.parent.mkdir(exist_ok=True)
    with open(state_path, "w") as f:
        json.dump(state, f, indent=2)
