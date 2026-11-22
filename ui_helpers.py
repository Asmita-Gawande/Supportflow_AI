import html
from pathlib import Path

import requests
import streamlit as st

API_URL = "http://127.0.0.1:8001"

GREEN = "#10B981"
AMBER = "#F59E0B"
RED = "#EF4444"
INDIGO = "#6366F1"
CYAN = "#22D3EE"
GRAY = "#64748B"
DEFAULT_COLOR = "#818CF8"

DECISION_COLORS = {
    "auto_resolve": GREEN,
    "human_review": AMBER,
    "escalate": RED,
}
PRIORITY_COLORS = {
    "low": GREEN,
    "medium": AMBER,
    "high": RED,
    "urgent": RED,
    "critical": RED,
}
SENTIMENT_COLORS = {
    "positive": GREEN,
    "neutral": GRAY,
    "negative": RED,
    "angry": RED,
}
REVIEW_COLORS = {
    "not_required": GRAY,
    "pending_review": AMBER,
    "approved": GREEN,
    "rejected": RED,
}

# Text colours used in tables (keys are the prettified labels)
CELL_COLORS = {
    "Auto Resolve": GREEN,
    "Approved": GREEN,
    "Low": GREEN,
    "Positive": GREEN,
    "Human Review": AMBER,
    "Pending Review": AMBER,
    "Medium": AMBER,
    "Escalate": RED,
    "Rejected": RED,
    "High": RED,
    "Negative": RED,
    "New": CYAN,
    "Neutral": GRAY,
    "Not Required": GRAY,
    "Unknown": GRAY,
}

DECISION_EXPLANATIONS = {
    "auto_resolve": "The system can safely answer this customer automatically.",
    "human_review": "A support agent must check and approve the draft before it is sent.",
    "escalate": "This case is sensitive or urgent and goes to a senior agent.",
}

EXTRA_CSS = """
section[data-testid="stSidebar"] {
    background: #0D1428;
    border-right: 1px solid #1F2A44;
}
.sf-brand {
    font-size: 1.3rem;
    font-weight: 700;
    color: #F9FAFB;
    letter-spacing: -0.3px;
}
.sf-brand-sub {
    font-size: 0.8rem;
    color: #9CA3AF;
    margin-bottom: 0.4rem;
}
.sf-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #9CA3AF;
    margin-bottom: 0.3rem;
}
button[data-baseweb="tab"] {
    font-weight: 600;
}
"""


# -------------------- Text and colour helpers --------------------

def pretty(value, fallback="Unknown"):
    """Turn 'auto_resolve' into 'Auto Resolve'."""
    if value is None or not str(value).strip():
        return fallback
    return str(value).replace("_", " ").title()


def color_for(label, color_map=None):
    """Find a colour for a label such as 'auto_resolve' or 'Auto Resolve'."""
    key = str(label).strip().lower().replace(" ", "_")
    return (color_map or {}).get(key, DEFAULT_COLOR)


def color_cell(value):
    """Colour the text of a table cell based on its meaning."""
    color = CELL_COLORS.get(str(value))
    if not color:
        return ""
    return f"color: {color}; font-weight: 600;"


def badge(text, color_map=None):
    label = pretty(text)
    color = color_for(label, color_map)
    return (
        f'<span class="sf-badge" '
        f'style="color:{color};border-color:{color}66;background:{color}1F">'
        f"{html.escape(label)}</span>"
    )


# -------------------- Ticket rules --------------------

def needs_review(ticket):
    """True if a human still has to look at this ticket."""
    return (
        ticket.get("review_status") == "pending_review"
        or (
            ticket.get("decision") in ("human_review", "escalate")
            and ticket.get("review_status") in (None, "", "not_required")
        )
    )


def is_open_escalation(ticket):
    return (
        ticket.get("decision") == "escalate"
        and ticket.get("review_status") not in ("approved", "rejected")
    )


# -------------------- API helpers --------------------

def api_request(method, path, **kwargs):
    """Call the FastAPI backend. Returns (data, error_message)."""
    try:
        response = requests.request(
            method, f"{API_URL}{path}", timeout=90, **kwargs
        )
    except requests.exceptions.RequestException:
        return None, "Cannot reach the API. Is uvicorn running on port 8001?"

    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        return None, f"API error {response.status_code}: {detail}"

    return response.json(), None


def api_online():
    try:
        return requests.get(f"{API_URL}/", timeout=3).status_code == 200
    except requests.exceptions.RequestException:
        return False


# -------------------- Page layout --------------------

def show_chart(chart):
    """Apply the dark theme to an Altair chart and display it."""
    chart = (
        chart.configure_view(strokeWidth=0)
        .configure_axis(
            labelColor="#9CA3AF",
            gridColor="#1F2A44",
            domain=False,
            ticks=False,
        )
        .configure_legend(labelColor="#E5E7EB")
    )
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


def hero(title, subtitle, pill):
    st.markdown(
        f"""
        <div class="sf-hero">
            <div>
                <div class="sf-title">{html.escape(title)}</div>
                <div class="sf-subtitle">{html.escape(subtitle)}</div>
            </div>
            <div class="sf-pill">{html.escape(pill)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def setup_page(title, icon):
    st.set_page_config(
        page_title=f"{title} | SupportFlow AI",
        page_icon=icon,
        layout="wide",
    )
    css = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}\n{EXTRA_CSS}</style>", unsafe_allow_html=True)

    with st.sidebar:
        st.markdown(
            '<div class="sf-brand">SupportFlow AI</div>'
            '<div class="sf-brand-sub">ShopEase decision engine</div>',
            unsafe_allow_html=True,
        )
        st.divider()
        if api_online():
            st.success("API online")
        else:
            st.error("API offline. Start uvicorn.")