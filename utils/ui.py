"""Shared interface pieces: styling, page headers, the result readout and the disclaimer."""
from __future__ import annotations

import html

import streamlit as st

from config import ASSETS_DIR, DISCLAIMER, DISEASES, SHORT_DISCLAIMER
from utils.helpers import fmt_pct

INK = "#12343B"
TEAL = "#0E7C86"
AMBER = "#B45309"
SAGE = "#2F7D5B"
MUTED = "#5E7275"

CSS = f"""
<style>
  .block-container {{ padding-top: 2.2rem; max-width: 1180px; }}
  footer, #MainMenu {{ visibility: hidden; }}
  [data-testid="stMetricValue"], .num {{ font-variant-numeric: tabular-nums; }}
  h1, h2, h3 {{ color: {INK}; letter-spacing: -0.01em; }}

  .page-sub {{ color: {MUTED}; font-size: 1rem; margin: -0.6rem 0 1.4rem 0; max-width: 70ch; }}

  .disclaimer {{ border-left: 3px solid {AMBER}; background: #FBF6EE; color: #5A3A12;
                 padding: 0.6rem 0.9rem; border-radius: 0 6px 6px 0; font-size: 0.88rem;
                 line-height: 1.45; margin: 0.4rem 0 1rem 0; }}

  .readout {{ background: #FFFFFF; border: 1px solid #D3DFDC; border-left: 6px solid var(--accent);
              border-radius: 4px 8px 8px 4px; padding: 1.2rem 1.4rem 1.1rem 1.4rem; margin: 0.6rem 0 1rem 0; }}
  .readout .r-top {{ display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap;
                     align-items: baseline; }}
  .readout .r-disease {{ font-weight: 650; color: {INK}; font-size: 1.05rem; }}
  .readout .r-meta {{ color: {MUTED}; font-size: 0.85rem; }}
  .readout .r-body {{ display: flex; align-items: flex-end; gap: 1.6rem; margin-top: 0.7rem; flex-wrap: wrap; }}
  .readout .r-pct {{ font-size: 3.3rem; line-height: 1; font-weight: 700; color: var(--state);
                     font-variant-numeric: tabular-nums; }}
  .readout .r-pct-cap {{ color: {MUTED}; font-size: 0.82rem; margin-top: 0.3rem; }}
  .readout .r-state {{ font-size: 1.12rem; font-weight: 600; color: var(--state); max-width: 46ch; }}
  .readout .r-scale {{ position: relative; height: 10px; border-radius: 5px; margin: 1.3rem 0 0.35rem 0;
                       background: linear-gradient(90deg, #DCEBE5 0%, #DCEBE5 50%, #F6E3CC 50%, #F6E3CC 100%); }}
  .readout .r-fill {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 5px;
                      background: var(--state); opacity: 0.85; }}
  .readout .r-tick {{ position: absolute; left: 50%; top: -5px; bottom: -5px; width: 2px; background: {INK}; }}
  .readout .r-axis {{ display: flex; justify-content: space-between; color: {MUTED}; font-size: 0.75rem; }}

  .tag {{ display: inline-block; padding: 0.1rem 0.55rem; border-radius: 999px; font-size: 0.8rem;
          font-weight: 600; border: 1px solid currentColor; }}
  .tag-pos {{ color: {AMBER}; background: #FBF1E4; }}
  .tag-neg {{ color: {SAGE}; background: #E9F4EE; }}

  .auth-brand h1 {{ font-size: 2.3rem; line-height: 1.15; margin-bottom: 0.6rem; }}
  .auth-brand p {{ color: {MUTED}; font-size: 1.02rem; max-width: 46ch; }}
  .module-line {{ border-top: 1px solid #D3DFDC; padding: 0.75rem 0; display: grid;
                  grid-template-columns: 12px 1fr; gap: 0.8rem; align-items: start; }}
  .module-line .dot {{ width: 10px; height: 10px; border-radius: 50%; margin-top: 0.45rem; }}
  .module-line b {{ color: {INK}; }}
  .module-line span {{ color: {MUTED}; font-size: 0.92rem; }}

  .rec h4 {{ margin: 0 0 0.15rem 0; font-size: 0.98rem; color: {INK}; }}
  .rec p {{ margin: 0 0 0.8rem 0; color: #33484B; font-size: 0.93rem; line-height: 1.5; }}

  [data-testid="stSidebar"] .sb-brand {{ font-weight: 700; font-size: 1.08rem; color: #FFFFFF;
                                          line-height: 1.25; }}
  [data-testid="stSidebar"] .sb-sub {{ color: #A9C6C2; font-size: 0.8rem; margin-bottom: 0.4rem; }}
  [data-testid="stSidebar"] .sb-user {{ color: #E4EFEC; font-size: 0.9rem; }}
  [data-testid="stSidebar"] .sb-role {{ color: #A9C6C2; font-size: 0.8rem; }}

  @media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; animation: none !important; }} }}
</style>
"""


def inject_css() -> None:
    st.html(CSS)


def esc(value) -> str:
    """Escape user-supplied text before it is placed in HTML (NFR-SEC-07)."""
    return html.escape("" if value is None else str(value))


def page_header(title: str, subtitle: str | None = None) -> None:
    st.title(title, anchor=False)
    if subtitle:
        st.html(f'<p class="page-sub">{esc(subtitle)}</p>')


def disclaimer(full: bool = False) -> None:
    """Disclaimer box is switched off (removed on request); calls elsewhere are kept so it can be turned back on."""
    return


def result_tag(label: int) -> str:
    return ('<span class="tag tag-pos">Higher likelihood</span>' if label == 1
            else '<span class="tag tag-neg">Lower likelihood</span>')


def result_readout(disease: str, label: int, probability: float | None, model_name: str,
                   model_version: str, prediction_id: int | None = None, created_at: str | None = None) -> None:
    """The result card: wording, probability, scale with the 50% decision threshold, model and ID."""
    d = DISEASES[disease]
    state = AMBER if label == 1 else SAGE
    wording = d["positive"] if label == 1 else d["negative"]
    pct = 0.0 if probability is None else max(0.0, min(1.0, float(probability))) * 100
    meta = [f"Model: {model_name} ({model_version})"]
    if prediction_id:
        meta.append(f"Prediction #{prediction_id}")
    if created_at:
        meta.append(created_at)
    st.html(f"""
    <div class="readout" style="--accent:{d['color']}; --state:{state}">
      <div class="r-top">
        <div class="r-disease">{esc(d['label'])} model result</div>
        <div class="r-meta">{esc(' | '.join(meta))}</div>
      </div>
      <div class="r-body">
        <div>
          <div class="r-pct">{fmt_pct(probability)}</div>
          <div class="r-pct-cap">Estimated probability of the positive class</div>
        </div>
        <div class="r-state">{result_tag(label)}<br>{esc(wording)}.</div>
      </div>
      <div class="r-scale" role="img" aria-label="Probability {pct:.1f} percent; decision threshold 50 percent">
        <div class="r-fill" style="width:{pct:.1f}%"></div><div class="r-tick"></div>
      </div>
      <div class="r-axis"><span>0%</span><span>50% decision threshold</span><span>100%</span></div>
    </div>""")


def recommendations_block(recs: list[dict]) -> None:
    """Pre-written health-awareness text (FR-REC)."""
    if not recs:
        return
    body = "".join(f'<div class="rec"><h4>{esc(r["title"])}</h4><p>{esc(r["text"])}</p></div>' for r in recs)
    st.html(body)


def sidebar_brand(auth: dict | None) -> None:
    st.logo(str(ASSETS_DIR / "logo.svg"), size="large", icon_image=str(ASSETS_DIR / "icon.svg"))
    with st.sidebar:
        if auth:
            role = "Administrator" if auth["role"] == "admin" else "Registered user"
            st.html(f'<div class="sb-user">{esc(auth["full_name"])}</div>'
                    f'<div class="sb-role">{role} | @{esc(auth["username"])}</div>')


def db_error(exc: Exception | None = None) -> None:
    """Generic database message (NFR-REL-01, NFR-SEC-05)."""
    st.error("The database is not reachable right now. Check that MySQL is running in XAMPP, then "
             "reload the page. Your session will continue once the connection returns.")
