import hashlib
import json
import os
import streamlit as st
from PIL import Image
from pipeline.text_overlay import generate_post_image
from pipeline.carousel import generate_carousel
from pipeline.publisher import save_composed_images
from utils.files import save_temp_image
from ui.core.state import PROJECT_ROOT

def render_ensemble_tab():
    st.header("🧩 Ensemble Workstation")
    st.caption("Review, compose, and publish your final multi-platform visual assets.")

    can_ensemble = st.session_state.content_approved and st.session_state.bg_approved
    
    if not can_ensemble:
        st.warning("🔒 **Ensemble Locked**")
        st.write("To unlock composition, please complete and approve the following parent workstations:")
        if not st.session_state.content_approved:
            st.write("- ❌ **Content Workstation** (Copy must be generated and approved)")
        else:
            st.write("- ✅ **Content Workstation** (Approved)")
            
        if not st.session_state.bg_approved:
            st.write("- ❌ **Background Workstation** (Visual backgrounds must be generated and approved)")
        else:
            st.write("- ✅ **Background Workstation** (Approved)")
            
    else:
        st.subheader("🎨 Text Overlay Style")

        # Defaults go through session state (loading a session also writes these keys);
        # giving the widgets a default as well makes Streamlit log a warning.
        for _k, _v in {"e_text_color": "#FFFFFF", "e_text_outline": "#14181C", "e_text_size": 64,
                       "e_text_spacing": 10, "e_text_align": "Top Right"}.items():
            st.session_state.setdefault(_k, _v)
        
        # Row 1: Colors
        text_col1, text_col2 = st.columns(2)
        with text_col1:
            e_text_color = st.color_picker("Text Color", key="e_text_color")
        with text_col2:
            e_text_outline = st.color_picker("Text Outline Color", key="e_text_outline")

        # Row 2: Typography
        typo_col1, typo_col2 = st.columns(2)
        with typo_col1:
            e_text_size = st.slider("Text Size", 20, 150, key="e_text_size")
        with typo_col2:
            e_text_spacing = st.slider("Line Spacing", 0, 100, key="e_text_spacing")

        # Row 3: Alignment Matrix
        st.write("Text Alignment")
        align_opts = ["Top Left", "Top Center", "Top Right", "Center Left", "Center", "Center Right", "Bottom Left", "Bottom Center", "Bottom Right"]
        e_text_align = st.selectbox("Position", align_opts, key="e_text_align", label_visibility="collapsed")

        # Calculate current composition hash
        state_data = {
            "content": st.session_state.content_edited,
            "bg_square": st.session_state.bg_square_path,
            "bg_landscape": st.session_state.bg_landscape_path,
            "text_color": e_text_color,
            "text_outline": e_text_outline,
            "text_size": e_text_size,
            "line_spacing": e_text_spacing,
            "alignment": e_text_align
        }
        current_hash = hashlib.sha256(json.dumps(state_data, sort_keys=True).encode()).hexdigest()
        
        is_stale = (st.session_state.ensemble_input_hash != current_hash)
        
        if is_stale:
            st.warning("⚠️ **Composition Out of Date:** Approved assets (copy or background) have changed since your last composition render. Please click below to compose and refresh.")
            st.session_state.rendered_images = {}

        if st.button("🧩 Compose All Platform Assets", type="primary", width="stretch"):
            with st.spinner("Composing visual assets across all configurations..."):
                try:
                    renders = {}
                    
                    # Load platforms config
                    platforms_path = PROJECT_ROOT / "config" / "platforms.json"
                    with open(platforms_path) as f:
                        platforms_config = json.load(f)

                    bg_square = None
                    bg_landscape = None
                    
                    if st.session_state.bg_square_path and os.path.exists(st.session_state.bg_square_path):
                        bg_square = Image.open(st.session_state.bg_square_path).convert("RGB")
                    if st.session_state.bg_landscape_path and os.path.exists(st.session_state.bg_landscape_path):
                        bg_landscape = Image.open(st.session_state.bg_landscape_path).convert("RGB")
                    
                    if bg_square is None and st.session_state.bg_candidate_path and os.path.exists(st.session_state.bg_candidate_path):
                        bg_square = Image.open(st.session_state.bg_candidate_path).convert("RGB")
                    if bg_landscape is None:
                        bg_landscape = bg_square

                    for platform_name, config in platforms_config.items():
                        width = config["width"]
                        height = config["height"]
                        
                        if platform_name == "instagram":
                            master_bg = bg_square
                        else:
                            master_bg = bg_landscape

                        for lang in config["languages"]:
                            # 1. Post
                            headline_key = f"headline_{lang}"
                            if headline_key in st.session_state.content_edited:
                                img = generate_post_image(
                                    master_bg=master_bg,
                                    platform_name=platform_name,
                                    platform_width=width,
                                    platform_height=height,
                                    headline=st.session_state.content_edited[headline_key],
                                    text_color=e_text_color,
                                    stroke_color=e_text_outline,
                                    text_size=e_text_size,
                                    line_spacing=e_text_spacing,
                                    alignment=e_text_align
                                )
                                path = save_temp_image(img, f"render_{platform_name}_{lang}")
                                renders[f"{platform_name}/{lang}/post.png"] = path

                            # 2. Carousel
                            if platform_name == "instagram":
                                slides_key = f"carousel_slides_{lang}"
                                if headline_key in st.session_state.content_edited and slides_key in st.session_state.content_edited:
                                    slides = generate_carousel(
                                        master_bg=master_bg,
                                        platform_name="instagram",
                                        platform_width=width,
                                        platform_height=height,
                                        headline=st.session_state.content_edited[headline_key],
                                        slides_text=st.session_state.content_edited[slides_key],
                                        text_color=e_text_color,
                                        stroke_color=e_text_outline,
                                        text_size=e_text_size,
                                        line_spacing=e_text_spacing,
                                        alignment=e_text_align
                                    )
                                    for i, slide_img in enumerate(slides, 1):
                                        if i == 1:
                                            # Skip slide_01.png since post.png serves as the title slide / cover
                                            continue
                                        slide_path = save_temp_image(slide_img, f"render_ig_{lang}_slide{i}")
                                        renders[f"instagram/{lang}/carousel/slide_{i:02d}.png"] = slide_path
                                        
                    st.session_state.rendered_images = renders
                    st.session_state.ensemble_input_hash = current_hash
                    st.rerun()
                except Exception as e:
                    st.error(f"Asset composition failed: {e}")

        # Render previews and publish
        if st.session_state.rendered_images and not is_stale:
            st.subheader("👀 Composition Preview Grid")
            
            # --- Filters ---
            all_networks = sorted(list(set([path.split("/")[0] for path in st.session_state.rendered_images.keys()])))
            all_langs = sorted(list(set([path.split("/")[1] for path in st.session_state.rendered_images.keys() if len(path.split("/")) > 1])))
            
            f_col1, f_col2 = st.columns(2)
            with f_col1:
                selected_networks = st.multiselect("Filter by Social Network", all_networks, default=all_networks)
            with f_col2:
                selected_langs = st.multiselect("Filter by Language", all_langs, default=all_langs)
                
            filtered_images = []
            for path, temp_path in st.session_state.rendered_images.items():
                parts = path.split("/")
                net = parts[0]
                lang = parts[1] if len(parts) > 1 else ""
                if net in selected_networks and (not lang or lang in selected_langs):
                    filtered_images.append((path, temp_path))
                    
            if not filtered_images:
                st.info("No images match the current filters.")
            else:
                # Display grid (max 4 per row) with CSS Lightbox & Carousel
                st.markdown("""
            <style>
            .lb-radio { display: none; }
            .lb-radio:checked + .my-lightbox {
                display: flex !important;
            }
            .my-lightbox {
                display: none;
                position: fixed;
                z-index: 999999;
                left: 0;
                top: 0;
                width: 100vw;
                height: 100vh;
                background-color: rgba(0,0,0,0.9);
                justify-content: center;
                align-items: center;
            }
            .lb-bg-catcher {
                position: absolute;
                top: 0; left: 0;
                width: 100%; height: 100%;
                z-index: 1;
                cursor: default;
            }
            .modal-img {
                max-width: 90vw;
                max-height: 90vh;
                object-fit: contain;
                border-radius: 8px;
                z-index: 2;
                position: relative;
            }
            .my-close {
                position: absolute;
                top: 20px;
                right: 40px;
                color: #ff4444;
                font-size: 50px;
                cursor: pointer;
                font-weight: bold;
                user-select: none;
                z-index: 3;
            }
            .my-close:hover { color: red; }
            .nav-btn {
                position: absolute;
                top: 50%;
                transform: translateY(-50%);
                font-size: 60px;
                color: white;
                font-weight: bold;
                cursor: pointer;
                user-select: none;
                padding: 20px;
                z-index: 3;
                text-shadow: 0 2px 10px rgba(0,0,0,0.5);
            }
            .nav-btn:hover { color: #ddd; }
            .prev-btn { left: 20px; }
            .next-btn { right: 20px; }
            </style>
            <!-- Hidden Close Radio (default state) -->
            <input type="radio" name="lightbox_gallery" id="lb_close" class="lb-radio" checked>
                """, unsafe_allow_html=True)
    
                images_items = filtered_images
                img_ids = [abs(hash(path)) for path, _ in images_items]
    
                for i in range(0, len(images_items), 4):
                    cols = st.columns(4)
                    chunk_indices = range(i, min(i+4, len(images_items)))
                    
                    for col, idx in zip(cols, chunk_indices):
                        relative_path, temp_path = images_items[idx]
                        with col:
                            import base64
                            with open(temp_path, "rb") as f:
                                b64 = base64.b64encode(f.read()).decode("utf-8")
                            src = f"data:image/png;base64,{b64}"
                            img_id = img_ids[idx]
                            prev_id = img_ids[(idx - 1) % len(img_ids)]
                            next_id = img_ids[(idx + 1) % len(img_ids)]
                            
                            html = f'''
                            <label for="lb_{img_id}">
                                <img src="{src}" style="width: 100%; border-radius: 8px; cursor: pointer; transition: 0.2s;" onmouseover="this.style.opacity=0.8" onmouseout="this.style.opacity=1" title="Click to enlarge">
                            </label>
                            <input type="radio" name="lightbox_gallery" id="lb_{img_id}" class="lb-radio lb-item-radio">
                            <div class="my-lightbox">
                                <label for="lb_close" class="lb-bg-catcher" title="Close"></label>
                                <label for="lb_close" class="my-close" title="Close">&times;</label>
                                <label for="lb_{prev_id}" class="nav-btn prev-btn" title="Previous">&#10094;</label>
                                <label for="lb_{next_id}" class="nav-btn next-btn" title="Next">&#10095;</label>
                                <img src="{src}" class="modal-img">
                            </div>
                            <div style="font-size:16px; color:black; font-weight:bold; margin-top:8px; text-align:center; word-wrap:break-word; background-color:#f0f2f6; padding:6px; border-radius:4px;">{relative_path}</div>
                            '''
                            st.markdown(html, unsafe_allow_html=True)
                
                # Inject keyboard listener
            st.iframe("""
            <script>
            const parentDoc = window.parent.document;
            
            if (window.parent._lightboxKeyHandler) {
                parentDoc.removeEventListener('keydown', window.parent._lightboxKeyHandler);
            }
            
            window.parent._lightboxKeyHandler = function(e) {
                const radios = Array.from(parentDoc.querySelectorAll('.lb-item-radio'));
                if (radios.length === 0) return;

                const checkedIndex = radios.findIndex(r => r.checked);
                if (checkedIndex === -1) return; // Lightbox is closed

                if (e.key === 'ArrowRight') {
                    const nextIndex = (checkedIndex + 1) % radios.length;
                    radios[nextIndex].checked = true;
                    e.preventDefault();
                } else if (e.key === 'ArrowLeft') {
                    const prevIndex = (checkedIndex - 1 + radios.length) % radios.length;
                    radios[prevIndex].checked = true;
                    e.preventDefault();
                } else if (e.key === 'Escape') {
                    const closeBtn = parentDoc.getElementById('lb_close');
                    if (closeBtn) closeBtn.checked = true;
                    e.preventDefault();
                }
            };
            
                parentDoc.addEventListener('keydown', window.parent._lightboxKeyHandler);
                </script>
                """, height=1, width=1)
            
            st.divider()
            
            if st.button("🚀 Final Approve & Publish to Disk", type="primary", width="stretch"):
                out_dir = save_composed_images(st.session_state.run_slug, st.session_state.rendered_images)
                
                # Save ensemble styling
                style_data = {
                    "text_color": e_text_color,
                    "text_outline": e_text_outline,
                    "text_size": e_text_size,
                    "line_spacing": e_text_spacing,
                    "alignment": e_text_align
                }
                with open(out_dir / "ensemble_style.json", "w") as f:
                    json.dump(style_data, f, indent=2)
                    
                st.session_state.ensemble_approved = True
                st.balloons()
                st.rerun()

        if st.session_state.ensemble_approved:
            st.success(f"🎉 **Pipeline Complete!** All educational assets have been cleanly exported to output/{st.session_state.run_slug}/")
