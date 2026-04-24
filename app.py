"""Streamlit what-if UI — hub manager decision intelligence demo.

Reads top-down: the alert (what the manager sees) is the hero, followed by
the engine's working (capacity → finance trade-off → rationale), then the
WhatsApp preview, then an expander with the raw JSON and engineering notes.

Inputs live in the sidebar. Sliders are reactive — `cached_run` memoises by
input tuple so flipping a slider back is instant and the LLM only re-fires
on genuinely new input combinations.
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from main import run_pipeline

load_dotenv()

st.set_page_config(
    page_title="Hub Ops Decision Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)


WEATHER_OPTIONS = {
    "Clear": "clear",
    "Light Snow / Rain": "light",
    "Heavy Snow": "heavy_snow",
}
EVENT_OPTIONS = {
    "None": "none",
    "Minor": "minor",
    "Major (e.g. football match)": "major",
}

PRESETS = {
    "baseline": dict(
        drivers=10, orders=40, express=40,
        weather="Clear", event="None", zone=20,
    ),
    "brief": dict(
        drivers=10, orders=50, express=40,
        weather="Heavy Snow", event="Major (e.g. football match)", zone=40,
    ),
    "crunch": dict(
        drivers=8, orders=70, express=50,
        weather="Light Snow / Rain", event="Minor", zone=50,
    ),
}

BADGE_COLOR = {"High": "#d9534f", "Medium": "#f0ad4e", "Low": "#5cb85c"}


def _init_state() -> None:
    if "drivers" in st.session_state:
        return
    for k, v in PRESETS["brief"].items():
        st.session_state[k] = v


def _apply_preset(key: str) -> None:
    for k, v in PRESETS[key].items():
        st.session_state[k] = v


@st.cache_data(show_spinner=False)
def cached_run(num_drivers, num_orders, express_share, weather, event, zone_affected_share):
    """Cache by input tuple so slider drags don't re-call the LLM."""
    r = run_pipeline(
        num_drivers=num_drivers,
        num_orders=num_orders,
        express_share=express_share,
        weather=weather,
        event=event,
        zone_affected_share=zone_affected_share,
    )
    # Drop the dataclass-laden `scenario` from the cached value — UI doesn't need it.
    return {
        "alert": r["alert"],
        "risk": r["risk"],
        "finance": r["finance"],
        "llm_provider": r["llm_provider"],
    }


_init_state()


# --- Sidebar: inputs + presets ---
with st.sidebar:
    st.markdown("## Scenario")
    st.caption("Drag any control — the decision updates live.")

    st.markdown("**Quick presets**")
    pcol1, pcol2, pcol3 = st.columns(3)
    pcol1.button("Baseline", use_container_width=True,
                 on_click=_apply_preset, args=("baseline",),
                 help="Clear day, light load. Should report Low risk.")
    pcol2.button("Brief", use_container_width=True,
                 on_click=_apply_preset, args=("brief",),
                 help="Heavy snow + major event — the brief's worked example.")
    pcol3.button("Crunch", use_container_width=True,
                 on_click=_apply_preset, args=("crunch",),
                 help="Peak load with thin headcount.")

    st.divider()

    st.slider("Drivers available", 5, 15, key="drivers")
    st.slider("Pending orders", 20, 80, key="orders")
    st.slider("Express orders (%)", 0, 100, key="express")
    st.selectbox("Weather", list(WEATHER_OPTIONS.keys()), key="weather")
    st.selectbox("Local event", list(EVENT_OPTIONS.keys()), key="event")
    st.slider("Orders in affected zone (%)", 0, 100, key="zone")


# --- Run pipeline (cached on inputs) ---
with st.spinner("Computing decision…"):
    result = cached_run(
        num_drivers=st.session_state.drivers,
        num_orders=st.session_state.orders,
        express_share=st.session_state.express / 100,
        weather=WEATHER_OPTIONS[st.session_state.weather],
        event=EVENT_OPTIONS[st.session_state.event],
        zone_affected_share=st.session_state.zone / 100,
    )

alert = result["alert"]
risk = result["risk"]
finance = result["finance"]
badge = BADGE_COLOR[alert["risk_level"]]


# --- Title ---
st.markdown("# Hub Ops Decision Intelligence")
st.caption(
    "Rule-based engine derives every number — the LLM only phrases the summary and the action. "
    "Every value below traces to a line of Python."
)


# --- Hero: the alert as a product ---
hero_left, hero_right = st.columns([1, 2.5], gap="large")

with hero_left:
    st.markdown(
        f"""
        <div style='background:{badge};color:white;padding:28px 20px;border-radius:14px;
                    text-align:center;box-shadow:0 2px 8px rgba(0,0,0,0.08);'>
          <div style='font-size:13px;opacity:0.85;letter-spacing:1.5px;'>RISK LEVEL</div>
          <div style='font-size:48px;font-weight:700;line-height:1.1;margin-top:8px;'>
            {alert['risk_level']}
          </div>
          <div style='font-size:14px;margin-top:14px;opacity:0.9;'>
            confidence {alert['confidence_score']}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with hero_right:
    st.markdown(
        f"""
        <div style='border-left:6px solid {badge};padding:18px 22px;background:#fafafa;
                    border-radius:8px;'>
          <div style='font-size:12px;color:#888;text-transform:uppercase;letter-spacing:1.2px;'>Why</div>
          <div style='font-size:18px;font-weight:500;line-height:1.45;color:#222;margin-top:4px;'>
            {alert['risk_summary']}
          </div>
          <div style='font-size:12px;color:#888;text-transform:uppercase;letter-spacing:1.2px;margin-top:18px;'>Action</div>
          <div style='font-size:18px;font-weight:600;line-height:1.45;color:#222;margin-top:4px;'>
            {alert['prescription']}
          </div>
          <div style='font-size:13px;color:#999;margin-top:16px;font-style:italic;'>
            {alert['estimated_impact']}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.write("")
st.caption(
    f"**Current scenario:** {st.session_state.drivers} drivers · {st.session_state.orders} orders "
    f"({st.session_state.express}% Express) · {st.session_state.weather} · {st.session_state.event} · "
    f"{st.session_state.zone}% in affected zone"
)

st.divider()


# --- Engine derivation ---
st.markdown("## Why the engine sees it this way")

st.markdown(f"**Weighted risk score:** {risk['risk_score']} / 100")
st.progress(min(risk['risk_score'], 100) / 100)

components = risk["risk_components"]
c1, c2, c3 = st.columns(3)
c1.metric("Weather (40%)", f"{components['weather']:.0f}",
          help="0=clear, 40=light snow/rain, 90=heavy snow")
c2.metric("Traffic / event (30%)", f"{components['traffic']:.0f}",
          help="0=none, 40=minor, 75=major")
c3.metric("Load (30%)", f"{components['load']:.0f}",
          help="capped at 100 when demand >= 2× capacity")

st.markdown("**Capacity vs demand**")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Effective capacity", f"{risk['effective_capacity']:.0f}",
          help=f"Raw capacity {risk['raw_capacity']} × weather × (1 − zone × event).")
m2.metric("Demand", risk["demand"])
m3.metric("Shortfall", f"{risk['shortfall']:.0f}",
          help="Orders that won't be served at current capacity.")
m4.metric("Express at risk", risk["express_at_risk"])

st.divider()


# --- Finance trade-off ---
st.markdown("## Finance trade-off — the decision calculus")
st.caption("Every option side-by-side. Engine picks minimum total cost. Chosen row highlighted.")

rows = finance["breakdown_by_option"]
chosen_n = finance["best_option_n_extra"]

df = pd.DataFrame([
    {
        "Extra drivers": r["n_extra"],
        "New capacity": round(r["new_capacity"], 1),
        "Missed Express": r["missed_express"],
        "Missed Standard": r["missed_standard"],
        "Extra-driver cost": r["extra_cost"],
        "Penalty cost": r["penalty_cost"],
        "Total cost": r["total_cost"],
    }
    for r in rows
])


def _highlight_chosen(row: pd.Series) -> list[str]:
    if row["Extra drivers"] == chosen_n:
        return ["background-color: #d4edda; font-weight: 600;"] * len(row)
    return [""] * len(row)


styled = df.style.apply(_highlight_chosen, axis=1).format({
    "Extra-driver cost": "£{:,.0f}",
    "Penalty cost": "£{:,.0f}",
    "Total cost": "£{:,.0f}",
})
st.dataframe(styled, use_container_width=True, hide_index=True)

chosen_row = next(r for r in rows if r["n_extra"] == chosen_n)
gap = finance["next_best_total_cost"] - chosen_row["total_cost"]
gap_pct = (gap / chosen_row["total_cost"] * 100) if chosen_row["total_cost"] > 0 else 100

st.info(
    f"**Engine's choice: {chosen_n} extra driver{'s' if chosen_n != 1 else ''}** "
    f"(total cost £{chosen_row['total_cost']:.0f}). "
    f"That's £{gap:.0f} ({gap_pct:.0f}%) below the next-best option "
    f"(£{finance['next_best_total_cost']:.0f}). Confidence {alert['confidence_score']} reflects this gap."
)

st.divider()


# --- WhatsApp preview ---
st.markdown("## What the hub manager actually sees")

tab_live, tab_static = st.tabs(["Live preview (reactive)", "Static reference (whatsapp_preview.html)"])

with tab_live:
    st.markdown(
        f"""
        <div style='background:#e5ddd5;padding:28px;border-radius:8px;
                    font-family:Helvetica,Arial,sans-serif;display:flex;justify-content:center;'>
          <div style='background:#dcf8c6;padding:14px 16px;border-radius:8px;
                      max-width:480px;box-shadow:0 1px 0.5px rgba(0,0,0,0.13);'>
            <div style='font-weight:600;margin-bottom:6px;color:#075e54;'>Hub Ops Alert</div>
            <div style='font-size:14px;line-height:1.55;color:#222;'>
              <b>Risk:</b> <span style='color:{badge};font-weight:600;'>{alert['risk_level']}</span><br/>
              <b>Why:</b> {alert['risk_summary']}<br/>
              <b>Impact:</b> {alert['estimated_impact']}<br/>
              <b>Action:</b> {alert['prescription']}<br/>
              <span style='color:#666;font-size:12px;'>Confidence: {alert['confidence_score']}</span>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with tab_static:
    st.caption("Hardcoded mock from `whatsapp_preview.html` — the brief's literal example output.")
    try:
        html_path = Path(__file__).parent / "whatsapp_preview.html"
        st.components.v1.html(html_path.read_text(encoding="utf-8"), height=620, scrolling=False)
    except Exception as e:
        st.warning(f"Could not load whatsapp_preview.html: {e}")

st.divider()


# --- Engineering footprint ---
with st.expander("Engineering footprint — raw JSON · provider chain · assumptions"):
    st.markdown("**Final alert JSON** (the 5-key shape the brief requires):")
    st.code(json.dumps(alert, indent=2, ensure_ascii=False), language="json")

    provider_label = {
        "groq": "Groq (primary)",
        "anthropic": "Anthropic Claude (fallback)",
        "fallback": "Templated strings — no LLM key reachable",
    }.get(result.get("llm_provider", "fallback"), result.get("llm_provider"))
    st.markdown(f"**LLM provider this run:** {provider_label}")
    st.caption("Provider chain: Groq → Anthropic → templated fallback. Pipeline never crashes.")

    st.markdown(
        "**Determinism** — mock data uses seed `42` in `data/mock_data.py`, so identical "
        "inputs always produce identical orders. **Single source of truth** — every constant "
        "(penalties, multipliers, risk weights) lives in `config.py`."
    )
