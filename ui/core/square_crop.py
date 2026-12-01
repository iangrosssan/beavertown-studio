"""Square crop editor: drag the landscape inside a square frame, zoom with Ctrl+wheel/pinch or buttons.

Built on ``st.components.v2`` (no extra dependency). The crop travels as
fractions of the landscape ({x, y, s}, see pipeline.background) and is only
sent back to Python when a drag or zoom ends, so the app doesn't rerun on
every mouse move.
"""
from __future__ import annotations

import base64
import io

import streamlit as st
from PIL import Image

from pipeline.background import MIN_CROP_SIDE

_HTML = """
<div class="sq-wrap">
  <div class="sq-vp"><img class="sq-img" draggable="false" alt="" />
    <div class="sq-grid"></div></div>
  <div class="sq-bar">
    <button class="sq-out" title="Zoom out">−</button>
    <span class="sq-zoom"></span>
    <button class="sq-in" title="Zoom in">+</button>
    <button class="sq-reset" title="Center, no zoom">Reset</button>
  </div>
  <div class="sq-hint">Drag to move · Ctrl + scroll, pinch or +/− to zoom</div>
</div>
"""

_CSS = """
.sq-wrap { width: 100%; max-width: 560px; margin: 0 auto; font-family: inherit; }
.sq-vp { position: relative; width: 100%; aspect-ratio: 1 / 1; overflow: hidden;
  border-radius: 6px; cursor: grab; touch-action: none; background: #111;
  outline: 1px solid var(--st-border-color, #444); }
.sq-vp.dragging { cursor: grabbing; }
.sq-img { position: absolute; left: 0; top: 0; max-width: none; user-select: none;
  pointer-events: none; }
.sq-grid { position: absolute; inset: 0; pointer-events: none;
  background:
    linear-gradient(to right, transparent calc(33.33% - 0.5px), rgba(255,255,255,.35) calc(33.33% - 0.5px), rgba(255,255,255,.35) calc(33.33% + 0.5px), transparent calc(33.33% + 0.5px), transparent calc(66.66% - 0.5px), rgba(255,255,255,.35) calc(66.66% - 0.5px), rgba(255,255,255,.35) calc(66.66% + 0.5px), transparent calc(66.66% + 0.5px)),
    linear-gradient(to bottom, transparent calc(33.33% - 0.5px), rgba(255,255,255,.35) calc(33.33% - 0.5px), rgba(255,255,255,.35) calc(33.33% + 0.5px), transparent calc(33.33% + 0.5px), transparent calc(66.66% - 0.5px), rgba(255,255,255,.35) calc(66.66% - 0.5px), rgba(255,255,255,.35) calc(66.66% + 0.5px), transparent calc(66.66% + 0.5px)); }
.sq-bar { display: flex; gap: 8px; align-items: center; justify-content: center; margin-top: 8px; }
.sq-bar button { min-width: 36px; height: 32px; padding: 0 10px; border-radius: 6px; cursor: pointer;
  border: 1px solid var(--st-border-color, #555); background: transparent;
  color: var(--st-text-color, inherit); font: inherit; }
.sq-bar button:hover { border-color: var(--st-primary-color, #f63366); }
.sq-zoom { min-width: 48px; text-align: center; color: var(--st-text-color, inherit); }
.sq-hint { text-align: center; font-size: 0.8rem; opacity: .65; margin-top: 4px;
  color: var(--st-text-color, inherit); }
"""

_JS = """
export default function (component) {
  const { data, parentElement, setStateValue } = component;
  const vp = parentElement.querySelector('.sq-vp');
  const img = parentElement.querySelector('.sq-img');
  const zoomLabel = parentElement.querySelector('.sq-zoom');
  const aspect = data.width / data.height;          // landscape width / height
  const minS = data.min_side;
  let c = { ...data.crop };
  let sendTimer = null;

  const clamp = () => {
    c.s = Math.min(Math.max(c.s, minS), 1);
    c.x = Math.min(Math.max(c.x, 0), 1 - c.s / aspect);
    c.y = Math.min(Math.max(c.y, 0), 1 - c.s);
  };
  const draw = () => {
    const W = vp.clientWidth || 1;
    const dispH = W / c.s, dispW = dispH * aspect;
    img.style.width = dispW + 'px';
    img.style.height = dispH + 'px';
    img.style.transform = `translate(${-c.x * dispW}px, ${-c.y * dispH}px)`;
    zoomLabel.textContent = Math.round(100 / c.s) + '%';
  };
  const send = (delay) => {
    clearTimeout(sendTimer);
    sendTimer = setTimeout(() => setStateValue('crop', { ...c }), delay);
  };
  const zoom = (factor, fx = 0.5, fy = 0.5) => {
    // keep the point under (fx, fy) of the frame fixed while zooming
    const ax = c.x + fx * c.s / aspect, ay = c.y + fy * c.s;
    c.s = c.s / factor; clamp();
    c.x = ax - fx * c.s / aspect; c.y = ay - fy * c.s; clamp();
    draw(); send(350);
  };

  if (img.dataset.src !== data.src_key) { img.src = data.src; img.dataset.src = data.src_key; }
  clamp(); draw();

  let drag = null;
  const onDown = (e) => {
    drag = { px: e.clientX, py: e.clientY, x: c.x, y: c.y };
    vp.setPointerCapture(e.pointerId); vp.classList.add('dragging');
  };
  const onMove = (e) => {
    if (!drag) return;
    const W = vp.clientWidth, dispH = W / c.s, dispW = dispH * aspect;
    c.x = drag.x - (e.clientX - drag.px) / dispW;
    c.y = drag.y - (e.clientY - drag.py) / dispH;
    clamp(); draw();
  };
  const onUp = () => {
    if (!drag) return;
    drag = null; vp.classList.remove('dragging'); send(0);
  };
  const onWheel = (e) => {
    // plain scroll keeps scrolling the page; Ctrl/⌘ + scroll (and trackpad pinch) zooms
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    const r = vp.getBoundingClientRect();
    zoom(e.deltaY < 0 ? 1.08 : 1 / 1.08, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height);
  };
  const zin = () => zoom(1.15), zout = () => zoom(1 / 1.15);
  const reset = () => { c = { ...data.reset }; clamp(); draw(); send(0); };
  const ro = new ResizeObserver(draw);

  vp.addEventListener('pointerdown', onDown);
  vp.addEventListener('pointermove', onMove);
  vp.addEventListener('pointerup', onUp);
  vp.addEventListener('pointercancel', onUp);
  vp.addEventListener('wheel', onWheel, { passive: false });
  parentElement.querySelector('.sq-in').addEventListener('click', zin);
  parentElement.querySelector('.sq-out').addEventListener('click', zout);
  parentElement.querySelector('.sq-reset').addEventListener('click', reset);
  ro.observe(vp);

  return () => {
    clearTimeout(sendTimer);
    ro.disconnect();
    vp.removeEventListener('pointerdown', onDown);
    vp.removeEventListener('pointermove', onMove);
    vp.removeEventListener('pointerup', onUp);
    vp.removeEventListener('pointercancel', onUp);
    vp.removeEventListener('wheel', onWheel);
    parentElement.querySelector('.sq-in').removeEventListener('click', zin);
    parentElement.querySelector('.sq-out').removeEventListener('click', zout);
    parentElement.querySelector('.sq-reset').removeEventListener('click', reset);
  };
}
"""

_component = st.components.v2.component("square_crop", html=_HTML, css=_CSS, js=_JS)


@st.cache_data(show_spinner=False, max_entries=4)
def _preview_data_url(path: str, mtime: float, max_width: int = 1600) -> tuple[str, int, int]:
    with Image.open(path) as im:
        w, h = im.size
        im = im.convert("RGB")
        im.thumbnail((max_width, max_width))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(), w, h


def square_crop_editor(landscape_path: str, crop: dict, reset: dict, key: str, on_change):
    """Render the editor; returns the crop dict last sent by the browser (or None)."""
    import os

    src, w, h = _preview_data_url(landscape_path, os.path.getmtime(landscape_path))
    result = _component(
        key=key,
        data={
            "src": src, "src_key": f"{landscape_path}:{os.path.getmtime(landscape_path)}",
            "width": w, "height": h, "crop": crop, "reset": reset,
            "min_side": MIN_CROP_SIDE,
        },
        default={"crop": None},
        on_crop_change=on_change,
    )
    return result.crop
