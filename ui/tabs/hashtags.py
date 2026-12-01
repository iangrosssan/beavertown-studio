import streamlit as st
from pipeline.hashtags import generate_hashtags
from pipeline.publisher import save_hashtags_and_finalize
from ui.core.state import (
    get_pipeline_slug,
    save_pipeline_state,
    init_prompt_widgets,
    save_session_prompts,
    save_active_session_pointer,
    DEFAULT_H_INTENT,
    DEFAULT_H_NEGATIVE,
    DEFAULT_H_MAX,
    DEFAULT_CONTENT_INTENT,
    DEFAULT_CONTENT_NEGATIVE,
    DEFAULT_CONTENT_MAX_LEN,
)

def render_hashtags_tab():
    st.header("#️⃣ Hashtags Workstation")
    st.caption("Generate optimized SEO hashtags for your content.")

    st.subheader("⚙️ Hashtag Strategy Parameters")
    init_prompt_widgets()  # defaults via session state; edits are saved to the session's prompts.json
    h_intent = st.text_area("Hashtag Strategy Intent", height=100, key="h_intent", on_change=save_session_prompts)
    h_negative = st.text_area("Hashtag Negative Prompt", height=80, key="h_negative", on_change=save_session_prompts)
    h_max = st.slider("Max Hashtags", 5, 30, step=1, key="h_max", on_change=save_session_prompts)

    if not st.session_state.content_approved:
        st.warning("⚠️ Copy strategy is not yet approved. You can generate hashtags, but content copy helps focus the strategy.")

    is_generating = st.session_state.get("is_generating", False)
    
    if st.button("#️⃣ Generate Hashtags", type="primary", disabled=is_generating):
        with st.spinner("AI is generating optimized hashtags..."):
            try:
                # Save strategy configuration
                save_pipeline_state(
                    st.session_state.get("c_intent", DEFAULT_CONTENT_INTENT),
                    st.session_state.get("c_negative", DEFAULT_CONTENT_NEGATIVE),
                    st.session_state.get("c_max_len", DEFAULT_CONTENT_MAX_LEN),
                    h_intent, h_negative, h_max
                )
                
                # generate
                htag_out = generate_hashtags(
                    st.session_state.get("run_topic_str") or "beaver facts",
                    st.session_state.content_edited or {}
                )
                st.session_state.hashtags_raw = htag_out.model_dump()
                st.session_state.hashtags_edited = htag_out.model_dump()
                st.session_state.hashtags_approved = False
                st.rerun()
            except Exception as e:
                st.error(f"Hashtag generation failed: {e}")

    # Editor if generated
    if st.session_state.hashtags_edited:
        st.divider()
        st.subheader("✍️ Hashtags Editor")
        
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("🇬🇧 English")
            en_tags = st.text_area("Hashtags (EN)", value=", ".join(st.session_state.hashtags_edited.get("hashtags_en", [])), height=150)
            
        with col2:
            st.subheader("🇪🇸 Spanish")
            es_tags = st.text_area("Hashtags (ES)", value=", ".join(st.session_state.hashtags_edited.get("hashtags_es", [])), height=150)

        st.divider()
        
        h_actions1, h_actions2 = st.columns(2)
        with h_actions1:
            if st.button("✅ Approve Hashtags", type="primary", width="stretch"):
                st.session_state.hashtags_edited["hashtags_en"] = [t.strip() for t in en_tags.split(",") if t.strip()]
                st.session_state.hashtags_edited["hashtags_es"] = [t.strip() for t in es_tags.split(",") if t.strip()]
                
                # Ensure run_slug locks
                if not st.session_state.run_slug:
                    st.session_state.run_slug = get_pipeline_slug(st.session_state.get("run_topic_str", "unnamed-topic"))
                
                save_hashtags_and_finalize(st.session_state.run_slug, st.session_state.hashtags_edited)
                st.session_state.hashtags_approved = True
                save_active_session_pointer(st.session_state.run_slug)
                st.success("✅ Hashtags approved!")
                st.rerun()
        with h_actions2:
            if st.button("🔄 Discard Hashtags", width="stretch"):
                st.session_state.hashtags_raw = None
                st.session_state.hashtags_edited = None
                st.session_state.hashtags_approved = False
                st.rerun()
