import html
import os
from pathlib import Path

import requests
import streamlit as st

API_URL = "http://127.0.0.1:8001"

# Lists that the API returns in pages. The dashboard fetches every page.
PAGED_PATHS = {"/tickets", "/tickets/pending-review"}
PAGE_SIZE = 500
MAX_PAGES = 20  # safety limit: at most 10,000 tickets

GREEN = "#10B981"
AMBER = "#F59E0B"
RED = "#EF4444"
INDIGO = "#6366F1"
CYAN = "#22D3EE"
GRAY = "#64748B"
DEFAULT_COLOR = "#818CF8"

CHART_BG = "transparent"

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


# -------------------- Text and colour helpers --------------------

def pretty(value, fallback="Unknown"):
    """Turn 'auto_resolve' into 'Auto Resolve'. Missing values become the fallback."""
    if value is None:
        return fallback
    if isinstance(value, float) and value != value:  # NaN (missing value)
        return fallback
    if not str(value).strip():
        return fallback
    return str(value).replace("_", " ").title()


def color_for(label, color_map=None):
    """Find a colour for a label such as 'auto_resolve' or 'Auto Resolve'."""
    key = str(label).strip().lower().replace(" ", "_")
    if key == "unknown":
        return GRAY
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
        f'style="color:{color};border-color:{color}55;background:{color}1A">'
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

def api_headers():
    """Login header. Only used when SUPPORTFLOW_API_KEY is set."""
    key = os.getenv("SUPPORTFLOW_API_KEY")
    return {"X-API-Key": key} if key else {}


def _single_request(method, path, **kwargs):
    """Make ONE call to the FastAPI backend. Returns (data, error_message)."""
    headers = {**api_headers(), **kwargs.pop("headers", {})}

    try:
        response = requests.request(
            method,
            f"{API_URL}{path}",
            timeout=90,
            headers=headers,
            **kwargs,
        )
    except requests.exceptions.RequestException:
        return None, "Cannot reach the API. Is uvicorn running on port 8001?"

    if response.status_code == 401:
        return None, (
            "Login failed (401). Set the same SUPPORTFLOW_API_KEY "
            "for both the API and the dashboard."
        )

    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        return None, f"API error {response.status_code}: {detail}"

    return response.json(), None


def _fetch_all_pages(path, **kwargs):
    """Collect every page of a paged list into one list."""
    all_items = []

    for page in range(MAX_PAGES):
        data, error = _single_request(
            "GET",
            path,
            params={"skip": page * PAGE_SIZE, "limit": PAGE_SIZE},
            **kwargs,
        )
        if error:
            return None, error

        if not isinstance(data, list):
            return data, None

        all_items.extend(data)

        if len(data) < PAGE_SIZE:
            break

    return all_items, None


def api_request(method, path, **kwargs):
    """Call the FastAPI backend. Returns (data, error_message)."""
    if (
        method.upper() == "GET"
        and path in PAGED_PATHS
        and "params" not in kwargs
    ):
        return _fetch_all_pages(path, **kwargs)

    return _single_request(method, path, **kwargs)


def api_online():
    try:
        return requests.get(f"{API_URL}/", timeout=3).status_code == 200
    except requests.exceptions.RequestException:
        return False


# -------------------- Page layout --------------------

def show_chart(chart):
    """Apply clean dark-mode styling to an Altair chart."""
    chart = (
        chart.configure(background=CHART_BG)
        .configure_view(strokeWidth=0)
        .configure_axis(
            labelColor="#94A3B8",
            labelFont="Inter, sans-serif",
            labelFontSize=12,
            gridColor="rgba(148, 163, 184, 0.08)",
            domain=False,
            ticks=False,
        )
        .configure_legend(
            labelColor="#E2E8F0",
            labelFont="Inter, sans-serif",
            labelFontSize=12,
            symbolType="circle",
            orient="right",
        )
    )
    try:
        st.altair_chart(chart, theme=None, use_container_width=True)
    except TypeError:
        st.altair_chart(chart, theme=None)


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
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

    with st.sidebar:
        st.markdown(
            '<div class="sf-brand"><span class="sf-brand-dot"></span>SupportFlow AI</div>'
            '<div class="sf-brand-sub">ShopEase decision engine</div>',
            unsafe_allow_html=True,
        )
        st.divider()
        if api_online():
            st.markdown(
                '<div class="sf-status-pill sf-status-online">● API Connected (8001)</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="sf-status-pill sf-status-offline">● API Offline · Start uvicorn</div>',
                unsafe_allow_html=True,
            )