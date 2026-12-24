"""Design system: small, self-contained CSS using only our own class names (no reliance on Streamlit internals)."""
from __future__ import annotations

from html import escape

import streamlit as st

CSS = """
<style>
.uv-hero{padding:1.6rem 1.8rem;border:1px solid rgba(148,163,184,.18);border-radius:16px;
  background:linear-gradient(135deg,rgba(59,130,246,.10),rgba(15,23,42,.0) 60%);margin-bottom:1rem}
.uv-hero h1{margin:0 0 .3rem 0;font-size:2rem;letter-spacing:-.02em}
.uv-eyebrow{font-size:.72rem;letter-spacing:.18em;text-transform:uppercase;color:#7f8ea3;font-weight:600}
.uv-sub{color:#9aa8bb;margin:0;max-width:60ch}
.uv-card{border:1px solid rgba(148,163,184,.18);border-radius:12px;padding:.9rem 1.1rem;background:rgba(18,24,38,.55);height:100%}
.uv-card h4{margin:0 0 .35rem 0;font-size:.78rem;letter-spacing:.08em;text-transform:uppercase;color:#8d98a8;font-weight:600}
.uv-big{font-size:2rem;font-weight:700;line-height:1.1}
.uv-chip{display:inline-block;padding:.1rem .6rem;border-radius:99px;border:1px solid rgba(148,163,184,.25);font-size:.78rem;margin-right:.3rem;color:#c3cddb}
.uv-ok{color:#4cc38a}.uv-warn{color:#e5b34d}.uv-bad{color:#ef6b6b}.uv-mut{color:#8d98a8}
.uv-note{border-left:3px solid #e5b34d;background:rgba(229,179,77,.08);padding:.5rem .8rem;border-radius:6px;margin:.4rem 0}
@media (max-width:640px){.uv-hero{padding:1rem}.uv-hero h1{font-size:1.5rem}.uv-big{font-size:1.5rem}}
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(eyebrow: str, title: str, sub: str) -> None:
    st.markdown(f'<div class="uv-hero"><div class="uv-eyebrow">{escape(eyebrow)}</div><h1>{escape(title)}</h1><p class="uv-sub">{escape(sub)}</p></div>', unsafe_allow_html=True)


def card(title: str, body: str, big: bool = False, cls: str = "") -> None:
    inner = f'<div class="uv-big {cls}">{escape(body)}</div>' if big else f"<div>{escape(body)}</div>"
    st.markdown(f'<div class="uv-card"><h4>{escape(title)}</h4>{inner}</div>', unsafe_allow_html=True)


def chip(text: str) -> str:
    return f'<span class="uv-chip">{escape(text)}</span>'


def note(text: str) -> None:
    st.markdown(f'<div class="uv-note">{escape(text)}</div>', unsafe_allow_html=True)


def header(title: str, sub: str = "") -> None:
    inject(); st.title(title)
    if sub:
        st.caption(sub)
