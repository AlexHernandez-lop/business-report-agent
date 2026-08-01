import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.graph import run_pipeline  # noqa: E402

st.set_page_config(
    page_title="Business Report Agent",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------
# Background:      #FBF9F7  (warm off-white, not stark white)
# Surface:         #FFFFFF
# Border:          #ECE5DF
# Text primary:    #1E1B18
# Text secondary:  #726A63
# Coral (accent):  #FF6B52 -> #E8385C  (gradient, low to high intensity)
# Display face:    Sora      | Body face: Inter | Data face: JetBrains Mono

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [data-testid="stAppViewContainer"] {
    background-color: #FBF9F7;
    font-family: 'Inter', sans-serif;
    color: #1E1B18;
}

[data-testid="stHeader"] { background-color: transparent; }
#MainMenu, footer { visibility: hidden; }

.block-container { padding-top: 2.5rem; max-width: 1180px; }

h1, h2, h3, .app-title { font-family: 'Sora', sans-serif; }

.app-kicker {
    font-family: 'Inter', sans-serif;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #E8385C;
    margin-bottom: 0.4rem;
}

.app-title {
    font-size: 2.1rem;
    font-weight: 700;
    color: #1E1B18;
    margin-bottom: 0.15rem;
    line-height: 1.15;
}

.app-subtitle {
    font-family: 'Inter', sans-serif;
    font-size: 0.98rem;
    color: #726A63;
    margin-bottom: 2rem;
}

/* Text input styled as a rounded search / ask bar */
[data-testid="stTextInput"] input {
    border-radius: 14px !important;
    border: 1.5px solid #ECE5DF !important;
    padding: 0.85rem 1.1rem !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.98rem !important;
    background-color: #FFFFFF !important;
    color: #1E1B18 !important;
    box-shadow: 0 1px 2px rgba(30, 27, 24, 0.03);
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
[data-testid="stTextInput"] input::placeholder {
    color: #A39A92 !important;
    opacity: 1 !important;
}
[data-testid="stTextInput"] input:focus {
    border-color: #FF6B52 !important;
    box-shadow: 0 0 0 3px rgba(255, 107, 82, 0.14) !important;
}

/* Primary button: coral gradient */
button[kind="primary"] {
    background: linear-gradient(135deg, #FF6B52 0%, #E8385C 100%) !important;
    border: none !important;
    border-radius: 12px !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    padding: 0.6rem 1.5rem !important;
    box-shadow: 0 4px 14px rgba(232, 56, 92, 0.24);
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}
button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(232, 56, 92, 0.32);
}

/* Bordered containers used as cards */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px !important;
    border: 1px solid #ECE5DF !important;
    background-color: #FFFFFF !important;
    box-shadow: 0 1px 3px rgba(30, 27, 24, 0.04);
}

[data-testid="stExpander"] {
    border-radius: 12px !important;
    border: 1px solid #ECE5DF !important;
    background-color: #FFFFFF !important;
}

.card-label {
    font-family: 'Inter', sans-serif;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #726A63;
    margin-bottom: 0.6rem;
}

.confidence-badge {
    display: inline-flex;
    align-items: baseline;
    gap: 0.3rem;
    padding: 0.55rem 1rem;
    border-radius: 999px;
    font-family: 'Sora', sans-serif;
    font-weight: 700;
    font-size: 1.4rem;
    margin-bottom: 0.35rem;
}

.confidence-caption {
    font-family: 'Inter', sans-serif;
    font-size: 0.85rem;
    color: #726A63;
}

.source-item {
    display: block;
    padding: 0.5rem 0;
    border-bottom: 1px solid #F1ECE7;
    font-family: 'Inter', sans-serif;
    font-size: 0.86rem;
    color: #4A453F;
    text-decoration: none;
    word-break: break-all;
}
.source-item:last-child { border-bottom: none; }
.source-item:before {
    content: "";
    display: inline-block;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: linear-gradient(135deg, #FF6B52, #E8385C);
    margin-right: 0.55rem;
}

[data-testid="stVerticalBlockBorderWrapper"] p,
[data-testid="stVerticalBlockBorderWrapper"] li {
    font-family: 'Inter', sans-serif;
    line-height: 1.65;
    color: #1E1B18;
}
[data-testid="stVerticalBlockBorderWrapper"] h1,
[data-testid="stVerticalBlockBorderWrapper"] h2,
[data-testid="stVerticalBlockBorderWrapper"] h3 {
    font-family: 'Sora', sans-serif;
}

[data-testid="stJson"] {
    border-radius: 10px;
    border: 1px solid #ECE5DF;
    font-family: 'JetBrains Mono', monospace;
}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown('<div class="app-kicker">Multi-Agent Business Intelligence</div>', unsafe_allow_html=True)
st.markdown('<div class="app-title">Business Report Agent</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="app-subtitle">A supervisor coordinates specialized workers for data, '
    'external context, and visualization &mdash; then arbitrates between them before writing '
    'the final report.</div>',
    unsafe_allow_html=True,
)

query = st.text_input(
    "Business question",
    placeholder="Why did industrial product sales drop in LATAM-North in Q3 2025?",
    label_visibility="collapsed",
)

generate = st.button("Generate report", type="primary")


def confidence_style(confidence: float) -> tuple[str, str]:
    """Returns (label, css_gradient) scaled by confidence intensity."""
    if confidence >= 0.75:
        return "High", "linear-gradient(135deg, #FF6B52 0%, #E8385C 100%)"
    if confidence >= 0.4:
        return "Medium", "linear-gradient(135deg, #FFB199 0%, #F0708A 100%)"
    return "Low", "linear-gradient(135deg, #F3D9D2 0%, #EFC0CC 100%)"


if generate and query:
    with st.spinner("The supervisor is coordinating the workers..."):
        state = run_pipeline(query)

    col_main, col_side = st.columns([2, 1], gap="medium")

    with col_main:
        with st.container(border=True):
            st.markdown('<div class="card-label">Executive Report</div>', unsafe_allow_html=True)
            report_text = state.get("final_report", "No report was generated.")
            # Streamlit's markdown renderer treats a pair of literal "$" as
            # LaTeX math delimiters (KaTeX), so currency figures like
            # "$98,608.86 ... $130,349.21" get parsed as a formula instead
            # of plain text. Escaping every "$" as "\$" forces it to render
            # as a literal dollar sign.
            st.markdown(report_text.replace("$", r"\$"))

    with col_side:
        confidence = state.get("confidence", 0) or 0
        label, gradient = confidence_style(confidence)

        with st.container(border=True):
            st.markdown('<div class="card-label">Report Confidence</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="confidence-badge" style="background:{gradient}; color:#FFFFFF;">'
                f'{confidence:.0%}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(f'<div class="confidence-caption">{label} confidence</div>', unsafe_allow_html=True)

        chart_path = state.get("viz_result", {}).get("chart_path")
        if chart_path:
            with st.container(border=True):
                st.markdown('<div class="card-label">Chart</div>', unsafe_allow_html=True)
                st.image(chart_path)

        sources = state.get("sources", [])
        if sources:
            with st.container(border=True):
                st.markdown('<div class="card-label">Sources</div>', unsafe_allow_html=True)
                for s in sources:
                    st.markdown(f'<a class="source-item" href="{s}" target="_blank">{s}</a>', unsafe_allow_html=True)

    with st.expander("Full trace (observability)"):
        st.json(state.get("trace", []))
