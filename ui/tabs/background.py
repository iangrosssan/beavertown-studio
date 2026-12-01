import os
import random

import streamlit as st

from PIL import Image

from pipeline.background import (
    clamp_square_crop,
    crop_square,
    default_square_crop,
    generate_background_pair,
)
from pipeline.bg_prompt import (
    CLIP_MAX_TOKENS,
    DETAILS,
    MOODS,
    PALETTES,
    STYLES,
    BackgroundSpec,
    apply_palette_lock,
    build_prompt,
    count_clip_tokens,
)
from pipeline.publisher import save_master_bg
from utils.files import save_temp_image
from utils.vram_manager import vram_context
from ui.core.square_crop import square_crop_editor
from ui.core.state import (
    get_pipeline_slug,
    save_active_session_pointer,
    background_spec_from_state,
)

_LABELS = {"style": STYLES, "mood": MOODS, "palette": PALETTES, "detail": DETAILS}


def _choice(label: str, options: dict, key: str, help: str):
    # pills wrap onto several lines on narrow screens; segmented_control gets clipped
    value = st.pills(
        label, list(options), format_func=lambda k: options[k].label,
        key=key, help=help,
    )
    if value is None:  # clicking the active pill deselects it; keep the last choice
        value = st.session_state.get(f"{key}_last", next(iter(options)))
        st.session_state[key] = value
    st.session_state[f"{key}_last"] = value
    return value


def _describe_changes(old: dict | None, new: BackgroundSpec) -> list[str]:
    if not old:
        return []
    changes = []
    for field, value in new.to_dict().items():
        before = old.get(field)
        if before == value:
            continue
        if field in _LABELS:
            opts = _LABELS[field]
            before = opts[before].label if before in opts else before
            value = opts[value].label
        changes.append(f"**{field.replace('_', ' ').capitalize()}**: {before} → {value}")
    return changes


def _current_square_crop() -> dict:
    traits = st.session_state.get("bg_traits") or {}
    return traits.get("square_crop") or default_square_crop()


def _on_square_crop_change():
    """Re-cut the 1800x1800 square from the landscape whenever the editor sends a new crop."""
    crop = (st.session_state.get("bg_square_crop_widget") or {}).get("crop")
    landscape_path = st.session_state.get("bg_landscape_path")
    if not crop or not landscape_path or not os.path.exists(landscape_path):
        return
    with Image.open(landscape_path) as land:
        land = land.convert("RGB")
        crop = clamp_square_crop(crop, *land.size)
        square = crop_square(land, crop)

    old = st.session_state.get("bg_square_path")
    new_path = save_temp_image(square, "bg_square")
    # only delete our own temp files, never a session's saved master
    if old and os.path.basename(old).startswith("social_pipe_bg_square") and os.path.exists(old):
        os.remove(old)
    st.session_state.bg_square_path = new_path
    st.session_state.bg_candidate_path = new_path
    traits = dict(st.session_state.get("bg_traits") or {})
    traits["square_crop"] = crop
    st.session_state.bg_traits = traits
    if st.session_state.get("bg_approved"):
        st.session_state.bg_approved = False
        st.session_state.bg_crop_needs_approval = True


def render_background_tab():
    st.header("🖼️ Background Workstation")
    st.caption(
        "Each control adds fixed words to the Stable Diffusion prompt. "
        "With the same seed, changing one control changes only that aspect of the image."
    )

    defaults = BackgroundSpec()
    for key, value in {
        "bg_subject": defaults.subject, "bg_style": defaults.style, "bg_mood": defaults.mood,
        "bg_palette": defaults.palette, "bg_detail": defaults.detail,
        "bg_lock": defaults.palette_lock, "bg_seed": defaults.seed,
    }.items():
        st.session_state.setdefault(key, value)

    st.subheader("🎯 What to show")
    st.text_input(
        "Subject", key="bg_subject",
        help="Describe only what is in the picture (objects, place). "
             "Style, colors and mood come from the controls below.",
        placeholder="a quiet house on a hill",
    )

    _choice("Style", STYLES, "bg_style", "The medium: sets how the image is drawn.")
    _choice("Mood", MOODS, "bg_mood", "Lighting and atmosphere.")
    _choice("Palette", PALETTES, "bg_palette", "Color scheme.")
    _choice("Detail", DETAILS, "bg_detail", "How busy the composition is.")

    lock_col, seed_col, dice_col = st.columns([2, 2, 1], vertical_alignment="bottom")
    with lock_col:
        st.toggle(
            "Enforce palette", key="bg_lock",
            help="Color-grades the result onto the palette's exact colors (45% blend). "
                 "Use it when the model drifts away from the chosen colors.",
        )
    with seed_col:
        st.number_input(
            "Seed", min_value=0, max_value=2**31 - 1, step=1, key="bg_seed",
            help="Same seed + same controls = same image. Keep it fixed while you "
                 "compare controls; change it for a new composition.",
        )
    with dice_col:
        if st.button("🎲 New seed", width="stretch"):
            st.session_state.bg_seed = random.randint(0, 2**31 - 1)
            st.rerun()

    spec = background_spec_from_state()
    built = build_prompt(spec)

    # Prompt preview: exactly what Stable Diffusion receives
    st.subheader("✨ Prompt sent to Stable Diffusion")
    override = st.toggle(
        "Write the prompt by hand", key="bg_override",
        help="Ignore the controls above and send your own text. Seed and palette lock still apply.",
    )
    if override:
        st.session_state.setdefault("bg_override_text", built.positive)
        positive = st.text_area("Positive prompt", key="bg_override_text", height=100)
        negative = built.negative
    else:
        positive = built.positive
        negative = built.negative
        rows = "\n".join(
            f"| {name} | {words or '—'} |" for name, words in built.parts.items()
        )
        st.markdown("| Control | Words added |\n|---|---|\n" + rows)

    with st.expander("Full prompt and negative prompt"):
        st.code(positive, language=None, wrap_lines=True)
        st.caption("Negative prompt (what to avoid):")
        st.code(negative, language=None, wrap_lines=True)
    tokens = count_clip_tokens(positive)
    if tokens is not None and tokens > CLIP_MAX_TOKENS:
        st.warning(
            f"The prompt is {tokens} tokens; Stable Diffusion only reads the first "
            f"{CLIP_MAX_TOKENS}. Shorten the subject so the last controls are not cut off."
        )

    st.session_state.sd_prompt_editor = positive
    st.session_state.sd_prompt_draft = positive
    st.session_state.bg_pending = {
        "sd_prompt": positive,
        "negative_prompt": negative,
        "seed": int(spec.seed),
        "spec": spec.to_dict(),
        "manual_prompt": bool(override),
    }

    last_spec = (st.session_state.get("bg_traits") or {}).get("spec")
    changes = _describe_changes(last_spec, spec)
    if st.session_state.get("bg_candidate_path") and changes:
        st.info("Changes since the current image: " + " · ".join(changes))

    st.divider()

    # Image generation logic
    is_generating = st.session_state.get("is_generating", False)
    gen_type = st.session_state.get("generation_type", "")
    
    if is_generating:
        if gen_type == "base":
            with st.spinner("Stable Diffusion generating backgrounds (3440x1800 & 1800x1800)..."):
                try:
                    plan = st.session_state.bg_pending
                    with vram_context("base") as pipe:
                        square_img, landscape_img = generate_background_pair(
                            pipe, plan["sd_prompt"],
                            negative_prompt=plan["negative_prompt"], seed=plan["seed"],
                        )
                    if plan["spec"].get("palette_lock"):
                        palette = plan["spec"]["palette"]
                        square_img = apply_palette_lock(square_img, palette)
                        landscape_img = apply_palette_lock(landscape_img, palette)
                    
                    sq_path = save_temp_image(square_img, "bg_square")
                    ls_path = save_temp_image(landscape_img, "bg_landscape")
                    
                    st.session_state.bg_square_path = sq_path
                    st.session_state.bg_landscape_path = ls_path
                    st.session_state.bg_candidate_path = ls_path
                    st.session_state.bg_traits = plan
                    st.session_state.is_landscape = True
                    st.session_state.is_generating = False
                    st.session_state.generation_type = ""
                    st.rerun()
                except Exception as e:
                    st.error(f"Stable Diffusion generation failed: {e}")
                    st.session_state.is_generating = False
                    st.session_state.generation_type = ""

    # Layout Grid
    gen_col1, gen_col2 = st.columns([2, 1])
    with gen_col1:
        if st.button("🎨 Generate Background Assets", type="primary", width="stretch", disabled=is_generating):
            if not st.session_state.bg_pending["sd_prompt"].strip():
                st.error("Please describe a subject first.")
            else:
                st.session_state.is_generating = True
                st.session_state.generation_type = "base"
                st.rerun()
                
        # Candidate Previews
        square_view = not st.session_state.get("is_landscape", False)
        landscape_path = st.session_state.get("bg_landscape_path")
        if square_view and landscape_path and os.path.exists(landscape_path):
            st.caption("Square (1800x1800): drag the image to frame it; zoom with +/−, Ctrl + scroll or pinch.")
            square_crop_editor(
                landscape_path,
                crop=_current_square_crop(),
                reset=default_square_crop(),
                key="bg_square_crop_widget",
                on_change=_on_square_crop_change,
            )
            if st.session_state.get("bg_crop_needs_approval"):
                st.info("The square changed: press **Approve & Use Background** again to save it.")
        elif st.session_state.bg_candidate_path and os.path.exists(st.session_state.bg_candidate_path):
            st.image(
                st.session_state.bg_candidate_path, 
                width="stretch", 
                caption="Square Preview (1800x1800)" if not st.session_state.get("is_landscape", False) else "Landscape Preview (3440x1800)"
            )

    with gen_col2:
        if st.session_state.bg_candidate_path and os.path.exists(st.session_state.bg_candidate_path):
            st.subheader("Visual Configurations")
            
            if st.session_state.bg_square_path and os.path.exists(st.session_state.bg_square_path):
                st.write("✅ 1:1 Square Active")
            if st.session_state.bg_landscape_path and os.path.exists(st.session_state.bg_landscape_path):
                st.write("✅ Landscape Expanded Active")
                
                col_t1, col_t2 = st.columns(2)
                with col_t1:
                    if st.button("🔍 View Square", width="stretch"):
                        st.session_state.bg_candidate_path = st.session_state.bg_square_path
                        st.session_state.is_landscape = False
                        st.rerun()
                with col_t2:
                    if st.button("🔍 View Landscape", width="stretch"):
                        st.session_state.bg_candidate_path = st.session_state.bg_landscape_path
                        st.session_state.is_landscape = True
                        st.rerun()

            st.divider()

            if st.button("✅ Approve & Use Background", type="primary", width="stretch", disabled=is_generating):
                # Ensure run_slug locks
                if not st.session_state.run_slug:
                    topic = st.session_state.get("run_topic_str", "unnamed-topic")
                    st.session_state.run_slug = get_pipeline_slug(topic)
                
                save_master_bg(
                    st.session_state.run_slug,
                    st.session_state.bg_square_path,
                    st.session_state.bg_landscape_path,
                    st.session_state.bg_traits
                )
                st.session_state.bg_approved = True
                st.session_state.bg_crop_needs_approval = False
                save_active_session_pointer(st.session_state.run_slug)
                st.success("✅ Background assets approved!")
                st.rerun()
            
            st.divider()
            if st.button("🗑️ Discard & Restart", width="stretch", disabled=is_generating):
                for path_key in ["bg_candidate_path", "bg_square_path", "bg_landscape_path"]:
                    path = st.session_state.get(path_key)
                    if path and os.path.exists(path):
                        try:
                            os.remove(path)
                        except Exception:
                            pass
                    st.session_state[path_key] = None
                st.session_state.bg_traits = None
                st.session_state.bg_approved = False
                st.session_state.is_landscape = False
                st.rerun()
