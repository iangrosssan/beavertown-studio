import re
import streamlit as st
from pipeline.content import generate_content
from pipeline.publisher import save_text_content
from ui.core.state import (
    DEFAULT_TOPIC,
    DEFAULT_CONTENT_INTENT,
    DEFAULT_CONTENT_NEGATIVE,
    DEFAULT_CONTENT_MAX_LEN,
    DEFAULT_H_INTENT,
    DEFAULT_H_NEGATIVE,
    DEFAULT_H_MAX,
    get_pipeline_slug,
    save_pipeline_state,
    init_prompt_widgets,
    save_session_prompts,
    save_active_session_pointer
)

def render_content_tab():
    st.header("📝 Content Workstation")
    st.caption("Generate and refine your bilingual educational copy.")

    topic_input = st.text_input(
        "🎯 Topic", 
        value=st.session_state.run_topic_str or DEFAULT_TOPIC, 
        key="run_topic"
    )
    st.divider()

    # Content Settings
    st.subheader("⚙️ Content Strategy Parameters")
    init_prompt_widgets()  # defaults via session state; edits are saved to the session's prompts.json
    c_intent = st.text_area("Content Intent (Prompt)", height=100, key="c_intent", on_change=save_session_prompts)
    c_negative = st.text_area("Content Negative Prompt", height=80, key="c_negative", on_change=save_session_prompts)
    c_max_len = st.slider("Max Caption Length (chars)", 200, 1200, step=50, key="c_max_len", on_change=save_session_prompts)

    is_generating = st.session_state.get("is_generating", False)
    
    # Generate button
    if st.button("📝 Generate Content", type="primary", disabled=is_generating):
        if not topic_input.strip():
            st.error("Please enter a topic.")
        else:
            with st.spinner("Writing post and carousel content..."):
                try:
                    # Set topic and slug (locked on first content generate)
                    st.session_state.run_topic_str = topic_input
                    if not st.session_state.run_slug:
                        st.session_state.run_slug = get_pipeline_slug(topic_input)
                    
                    # Save state for content.py to read
                    save_pipeline_state(
                        c_intent, c_negative, c_max_len,
                        st.session_state.get("h_intent", DEFAULT_H_INTENT),
                        st.session_state.get("h_negative", DEFAULT_H_NEGATIVE),
                        st.session_state.get("h_max", DEFAULT_H_MAX)
                    )
                    
                    content_out = generate_content(topic_input)
                    st.session_state.content_raw = content_out.model_dump()
                    st.session_state.content_edited = content_out.model_dump()
                    st.session_state.content_approved = False
                    st.rerun()
                except Exception as e:
                    st.error(f"Text generation failed: {e}")

    # Editor fields if copy exists
    if st.session_state.content_edited:
        st.divider()
        st.subheader("✍️ Copy Editor")
        
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("🇬🇧 English")
            en_head = st.text_input("Headline (EN)", value=st.session_state.content_edited.get("headline_en", ""))
            en_cap = st.text_area("Caption (EN)", value=st.session_state.content_edited.get("caption_en", ""), height=200)
            
            raw_en_slides = st.session_state.content_edited.get("carousel_slides_en", [])
            fmt_en_slides = "\n---\n".join([f"{i+1}. {s}" for i, s in enumerate(raw_en_slides)])
            en_car = st.text_area("Carousel Slides (EN)", value=fmt_en_slides, height=300)
            
        with col2:
            st.subheader("🇪🇸 Spanish")
            es_head = st.text_input("Headline (ES)", value=st.session_state.content_edited.get("headline_es", ""))
            es_cap = st.text_area("Caption (ES)", value=st.session_state.content_edited.get("caption_es", ""), height=200)
            
            raw_es_slides = st.session_state.content_edited.get("carousel_slides_es", [])
            fmt_es_slides = "\n---\n".join([f"{i+1}. {s}" for i, s in enumerate(raw_es_slides)])
            es_car = st.text_area("Carousel Slides (ES)", value=fmt_es_slides, height=300)

        st.divider()
        
        c_actions1, c_actions2 = st.columns(2)
        with c_actions1:
            if st.button("✅ Approve Content", type="primary", width="stretch"):
                # Parse slides back to list
                def parse_slides(raw_text: str):
                    parts = raw_text.split("---")
                    parsed = []
                    for p in parts:
                        cleaned = re.sub(r'^\s*\d+\.\s*', '', p.strip())
                        if cleaned:
                            parsed.append(cleaned)
                    return parsed

                # Save edits
                st.session_state.content_edited["headline_en"] = en_head
                st.session_state.content_edited["caption_en"] = en_cap
                st.session_state.content_edited["carousel_slides_en"] = parse_slides(en_car)
                
                st.session_state.content_edited["headline_es"] = es_head
                st.session_state.content_edited["caption_es"] = es_cap
                st.session_state.content_edited["carousel_slides_es"] = parse_slides(es_car)
                
                # Ensure run_slug locks
                if not st.session_state.run_topic_str:
                    st.session_state.run_topic_str = topic_input
                if not st.session_state.run_slug:
                    st.session_state.run_slug = get_pipeline_slug(st.session_state.run_topic_str or "unnamed-topic")
                
                save_text_content(st.session_state.run_slug, st.session_state.content_edited)
                st.session_state.content_approved = True
                save_active_session_pointer(st.session_state.run_slug)
                st.success("✅ Content copy approved and saved!")
                st.rerun()
                
        with c_actions2:
            if st.button("🔄 Regenerate Copy", width="stretch"):
                st.session_state.content_approved = False
                st.session_state.content_raw = None
                st.session_state.content_edited = None
                st.rerun()
