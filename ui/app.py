import importlib
import os
import sys
import uuid
from pathlib import Path

# Add project root to sys.path before local imports
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# transformers warns that torchvision isn't installed and falls back to PIL image
# processors; the app doesn't need torchvision, so keep only real errors.
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

import streamlit as st
import pipeline.background
import pipeline.carousel
import pipeline.content
import pipeline.hashtags
import pipeline.publisher
import pipeline.text_overlay
import utils.files
import utils.vram_manager
import ui.core.state
import ui.tabs.content
import ui.tabs.background
import ui.tabs.hashtags
import ui.tabs.ensemble
import ui.tabs.publish
import pipeline.social_publish
from ui.core.state import (
    get_active_session_pointer,
    load_session_by_slug,
    install_example_session,
    save_active_session_pointer,
    reset_session
)
from ui.tabs.content import render_content_tab
from ui.tabs.background import render_background_tab
from ui.tabs.hashtags import render_hashtags_tab
from ui.tabs.ensemble import render_ensemble_tab
from ui.tabs.publish import render_publish_tab

# Hot reload modules to bypass Streamlit's aggressive caching
importlib.reload(pipeline.background)
importlib.reload(pipeline.carousel)
importlib.reload(pipeline.content)
importlib.reload(pipeline.text_overlay)
importlib.reload(pipeline.hashtags)
importlib.reload(pipeline.publisher)
importlib.reload(pipeline.social_publish)
importlib.reload(utils.vram_manager)
importlib.reload(utils.files)
importlib.reload(ui.core.state)
importlib.reload(ui.tabs.content)
importlib.reload(ui.tabs.background)
importlib.reload(ui.tabs.hashtags)
importlib.reload(ui.tabs.ensemble)
importlib.reload(ui.tabs.publish)

st.set_page_config(page_title="Beavertown Creator Studio", page_icon="🎨", layout="wide")

hide_instructions_css = """
<style>
div[data-testid="InputInstructions"] {
    display: none !important;
}
</style>
"""
st.markdown(hide_instructions_css, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# State Initialization
# ---------------------------------------------------------------------------
if "content_approved" not in st.session_state:
    st.session_state.content_approved = False
if "bg_approved" not in st.session_state:
    st.session_state.bg_approved = False
if "hashtags_approved" not in st.session_state:
    st.session_state.hashtags_approved = False
if "ensemble_input_hash" not in st.session_state:
    st.session_state.ensemble_input_hash = None
if "ensemble_approved" not in st.session_state:
    st.session_state.ensemble_approved = False
if "pipeline_id" not in st.session_state:
    st.session_state.pipeline_id = f"{uuid.uuid4().hex[:8]}"

# Generation block states (VRAM lock)
if "is_generating" not in st.session_state:
    st.session_state.is_generating = False
if "generation_type" not in st.session_state:
    st.session_state.generation_type = ""

# Topic and Slug
if "run_slug" not in st.session_state:
    st.session_state.run_slug = None
if "run_topic_str" not in st.session_state:
    st.session_state.run_topic_str = None

# Content Workstation
if "content_raw" not in st.session_state:
    st.session_state.content_raw = None
if "content_edited" not in st.session_state:
    st.session_state.content_edited = None

# Background Workstation
if "bg_square_path" not in st.session_state:
    st.session_state.bg_square_path = None
if "bg_landscape_path" not in st.session_state:
    st.session_state.bg_landscape_path = None
if "bg_candidate_path" not in st.session_state:
    st.session_state.bg_candidate_path = None
if "bg_traits" not in st.session_state:
    st.session_state.bg_traits = None
if "is_landscape" not in st.session_state:
    st.session_state.is_landscape = False
if "sd_prompt_editor" not in st.session_state:
    st.session_state.sd_prompt_editor = ""

# Hashtags Workstation
if "hashtags_raw" not in st.session_state:
    st.session_state.hashtags_raw = None
if "hashtags_edited" not in st.session_state:
    st.session_state.hashtags_edited = None

# Ensemble Workstation
if "rendered_images" not in st.session_state:
    st.session_state.rendered_images = {}

# ---------------------------------------------------------------------------
# Auto-load active session
# ---------------------------------------------------------------------------
if st.session_state.get("run_slug") is None:
    install_example_session()  # fresh checkout: start from the bundled Beavertown example
    active_slug = get_active_session_pointer()
    if active_slug:
        load_session_by_slug(active_slug)

@st.dialog("Create New Session")
def create_new_session_dialog():
    st.write("Enter a topic or name for the new session:")
    new_topic = st.text_input("Session Name", key="new_session_name_input")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Cancel", width="stretch"):
            st.rerun()
    with col2:
        if st.button("Create", type="primary", width="stretch"):
            if new_topic.strip():
                reset_session(new_topic.strip())
            else:
                st.error("Please enter a name.")

# ---------------------------------------------------------------------------
# Header & Top Popovers
# ---------------------------------------------------------------------------
st.caption("Modular Workstation Social Media Pipeline")
st.subheader("🦫 Beavertown Creator Studio")

with st.popover("📂 Sessions", use_container_width=True):
    st.header("📂 Load Previous Session")
    output_dir = PROJECT_ROOT / "output"
    prev_sessions = []
    if output_dir.exists():
        dirs = [d for d in output_dir.iterdir() if d.is_dir() and not d.name.startswith(".")]
        dirs.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        prev_sessions = [d.name for d in dirs]
        
    if prev_sessions:
        active_index = 0
        current_slug = st.session_state.get("run_slug")
        if current_slug in prev_sessions:
            active_index = prev_sessions.index(current_slug)
            
        selected_session = st.selectbox("Select Session Folder", prev_sessions, index=active_index, key="load_session_select")
        if st.button("📥 Load Selected Session", type="secondary", width="stretch"):
            print(f"[App] User triggered load for session: {selected_session}")
            load_session_by_slug(selected_session)
            save_active_session_pointer(selected_session)
            st.success(f"📥 Session '{selected_session}' loaded!")
            st.rerun()
    else:
        st.info("No previous sessions found.")
    
    st.divider()
    if st.button("🆕 Start New Session", type="primary", width="stretch"):
        create_new_session_dialog()

# ---------------------------------------------------------------------------
# Tabs Orchestrator
# ---------------------------------------------------------------------------
tab_content = "📝✅ Content" if st.session_state.content_approved else "📝 Content"
tab_bg = "🖼️✅ Background" if st.session_state.bg_approved else "🖼️ Background"
tab_hash = "#️⃣✅ Hashtags" if st.session_state.hashtags_approved else "#️⃣ Hashtags"
can_ensemble = st.session_state.content_approved and st.session_state.bg_approved
tab_ens = "🧩🔓 Ensemble" if can_ensemble else "🧩🔒 Ensemble"
tab_pub = "🚀 Publish"

tab_labels = [tab_content, tab_bg, tab_hash, tab_ens, tab_pub]
# Labels change when a step is approved (✅/🔓), which Streamlit treats as new tabs
# and resets to the first one. Remember the open tab by position instead.
_prev_labels = st.session_state.get("_main_tab_labels") or []
_open = st.session_state.get("main_tabs")
_open_idx = _prev_labels.index(_open) if _open in _prev_labels else 0
st.session_state["_main_tab_labels"] = tab_labels
tabs = st.tabs(tab_labels, key="main_tabs", default=tab_labels[_open_idx], on_change="rerun")

with tabs[0]:
    render_content_tab()

with tabs[1]:
    render_background_tab()

with tabs[2]:
    render_hashtags_tab()

with tabs[3]:
    render_ensemble_tab()

with tabs[4]:
    render_publish_tab()
