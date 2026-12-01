import json
from datetime import datetime, timedelta

import streamlit as st

from pipeline.publisher import get_output_dir
from pipeline.social_publish import (available_languages, check_meta, default_caption,
                                     find_media, publish_session, validate_schedule)

IG_CAPTION_MAX = 2200
IG_HASHTAG_MAX = 30


def _account() -> str:
    return "beavertown"


@st.dialog("Confirm publication")
def _confirm_dialog(plan: dict):
    st.write("This will be **public** on:")
    for line in plan["summary"]:
        st.write(f"- {line}")
    if plan["kwargs"]["instagram"]:
        st.caption("The Instagram post is visible as soon as it is published.")
    if plan["kwargs"]["fb_schedule_at"]:
        st.caption("The scheduled Facebook post stays hidden until its time and can be "
                   "cancelled from Meta Business Suite → Planner.")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Cancel", width="stretch"):
            st.rerun()
    with col2:
        if st.button("Publish", type="primary", width="stretch"):
            with st.spinner("Publishing to Meta..."):
                try:
                    st.session_state.publish_results = publish_session(**plan["kwargs"])
                except Exception as e:  # surfaced in the tab, not swallowed
                    st.session_state.publish_results = e
            st.rerun()


def render_publish_tab():
    st.header("🚀 Publish Workstation")
    st.caption("Send the exported assets of this session to Facebook and Instagram.")

    slug = st.session_state.get("run_slug")
    if not slug:
        st.info("Load or create a session first.")
        return
    session_dir = get_output_dir(slug)
    langs = available_languages(session_dir)
    if not langs:
        st.warning("🔒 **Publish Locked**")
        st.write("Run **🚀 Final Approve & Publish to Disk** in the Ensemble tab first: "
                 f"nothing has been exported to `output/{session_dir.name}/` yet.")
        return

    account = _account()

    # --- Connection -------------------------------------------------------
    with st.expander(f"🔌 Meta connection — account `{account}`", expanded=False):
        if st.button("Check connection", key="pub_check_meta"):
            with st.spinner("Checking Meta credentials (read-only)..."):
                try:
                    st.session_state.meta_report = check_meta(account)
                except Exception as e:
                    st.session_state.meta_report = e
        report = st.session_state.get("meta_report")
        if isinstance(report, Exception):
            st.error(f"Check failed: {report}")
        elif report is not None:
            (st.success if report.ok else st.error)(
                f"{'Connected' if report.ok else 'Not ready'}: {report.identity or ''}")
            for c in report.items:
                mark = "✔" if c.ok else ("✘" if c.required else "!")
                st.write(f"{mark} **{c.name}** — {c.detail}")
        else:
            st.caption("Not checked yet in this session.")

    # --- What to publish ---------------------------------------------------
    lang = st.selectbox("Language", langs, key="pub_lang")
    media = find_media(session_dir, lang)

    timing = st.radio("When", ["Publish now", "Schedule (Facebook only)"], horizontal=True, key="pub_timing")
    scheduling = timing.startswith("Schedule")

    s_col1, s_col2 = st.columns(2)
    with s_col1:
        do_fb = st.checkbox("Facebook Page", value=media.facebook_post is not None,
                            disabled=media.facebook_post is None, key="pub_fb")
    with s_col2:
        do_ig = st.checkbox("Instagram", value=media.instagram_post is not None and not scheduling,
                            disabled=media.instagram_post is None or scheduling, key="pub_ig")
        if scheduling:
            st.caption("The Instagram API has no scheduling, so it only supports *Publish now*.")
    do_ig = do_ig and not scheduling

    ig_carousel = False
    if do_ig and media.instagram_slides:
        fmt = st.radio("Instagram format",
                       ["Single image", f"Carousel ({len(media.instagram_carousel)} images)"],
                       horizontal=True, key="pub_ig_fmt")
        ig_carousel = fmt.startswith("Carousel")

    fb_when = None
    if scheduling:
        default_dt = datetime.now().astimezone() + timedelta(hours=1)
        d_col, t_col = st.columns(2)
        with d_col:
            day = st.date_input("Date", value=default_dt.date(), key="pub_date")
        with t_col:
            hour = st.time_input("Time (local)", value=default_dt.time().replace(second=0, microsecond=0),
                                 key="pub_time")
        fb_when = datetime.combine(day, hour).astimezone()
        problem = validate_schedule(fb_when)
        if problem:
            st.error(problem)

    caption_key = f"pub_caption_{slug}_{lang}"
    source_key = f"{caption_key}_source"  # approved copy the box was last filled from
    approved = default_caption(session_dir, lang)
    if caption_key not in st.session_state:
        st.session_state[caption_key] = approved
        st.session_state[source_key] = approved
    elif st.session_state.get(source_key) != approved:
        if st.session_state[caption_key] == st.session_state.get(source_key):
            # not edited here: follow the newly approved copy/hashtags
            st.session_state[caption_key] = approved
            st.session_state[source_key] = approved
        else:
            st.warning("The approved copy or hashtags changed since you edited this caption.")
            if st.button("Replace with the approved copy", key=f"{caption_key}_reload"):
                st.session_state[caption_key] = approved
                st.session_state[source_key] = approved
                st.rerun()
    caption = st.text_area("Caption", key=caption_key, height=200)
    n_tags = sum(1 for w in caption.split() if w.startswith("#"))
    st.caption(f"{len(caption)} characters · {n_tags} hashtags")
    if do_ig and len(caption) > IG_CAPTION_MAX:
        st.error(f"Instagram captions are limited to {IG_CAPTION_MAX} characters.")
    if do_ig and n_tags > IG_HASHTAG_MAX:
        st.error(f"Instagram allows at most {IG_HASHTAG_MAX} hashtags.")

    # --- Preview -----------------------------------------------------------
    previews = []
    if do_fb and media.facebook_post:
        previews.append(("Facebook", [media.facebook_post]))
    if do_ig:
        previews.append(("Instagram", media.instagram_carousel if ig_carousel else [media.instagram_post]))
    for label, paths in previews:
        st.write(f"**{label}**")
        cols = st.columns(min(len(paths), 5))
        for i, p in enumerate(paths):
            with cols[i % len(cols)]:
                st.image(str(p), caption=p.name, width="stretch")

    # --- Publish -----------------------------------------------------------
    blocked = (not (do_fb or do_ig) or not caption.strip()
               or (scheduling and (fb_when is None or validate_schedule(fb_when)))
               or (do_ig and (len(caption) > IG_CAPTION_MAX or n_tags > IG_HASHTAG_MAX)))
    if st.button("🚀 Publish", type="primary", width="stretch", disabled=bool(blocked), key="pub_go"):
        summary = []
        if do_fb:
            summary.append("Facebook Page — " + (f"scheduled for {fb_when:%Y-%m-%d %H:%M}" if scheduling else "now"))
        if do_ig:
            summary.append("Instagram — now, " + (f"carousel of {len(media.instagram_carousel)}" if ig_carousel
                                                  else "single image"))
        _confirm_dialog({"summary": summary, "kwargs": dict(
            session_dir=session_dir, account=account, lang=lang, caption=caption,
            facebook=do_fb, instagram=do_ig, instagram_carousel=ig_carousel,
            fb_schedule_at=fb_when if scheduling else None)})

    results = st.session_state.get("publish_results")
    if isinstance(results, Exception):
        st.error(f"Publishing failed: {results}")
    elif results:
        for r in results:
            name = r.surface.capitalize()
            if not r.ok:
                st.error(f"✘ {name}: {r.detail}")
            elif r.scheduled_for:
                st.success(f"🗓️ {name} scheduled for {r.scheduled_for} (post {r.detail})")
            else:
                st.success(f"✔ {name} published: {r.detail}")

    log_path = session_dir / "publish_log.json"
    if log_path.exists():
        with st.expander("📜 Publish history"):
            for entry in reversed(json.loads(log_path.read_text(encoding="utf-8"))):
                st.write(f"**{entry['at'][:19].replace('T', ' ')} UTC** · `{entry['lang']}`")
                for r in entry["results"]:
                    st.write(f"- {'✔' if r['ok'] else '✘'} {r['surface']}: {r['detail']}")
