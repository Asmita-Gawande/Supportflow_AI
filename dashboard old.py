import html
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st

API_URL = "http://127.0.0.1:8001"

st.set_page_config(
    page_title="SupportFlow AI",
    page_icon="🤖",
    layout="wide"
)


# -------------------- STYLING --------------------

def load_css():
    """Load style.css (kept in the same folder as this file)."""
    css_path = Path(__file__).parent / "style.css"

    if css_path.exists():
        st.markdown(
            f"<style>{css_path.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True
        )


load_css()

GREEN = "#10B981"
AMBER = "#F59E0B"
RED = "#EF4444"
INDIGO = "#6366F1"
CYAN = "#22D3EE"
GRAY = "#64748B"

DECISION_COLORS = {
    "Auto Resolve": GREEN,
    "Human Review": AMBER,
    "Escalate": RED,
    "Unknown": GRAY
}

PRIORITY_COLORS = {
    "High": RED,
    "Medium": AMBER,
    "Low": GREEN,
    "Unknown": GRAY
}

INTENT_PALETTE = [INDIGO, CYAN, "#A78BFA", "#34D399", "#F472B6", "#FBBF24"]

# Text colours used in the Ticket History table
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
    "Unknown": GRAY
}


# -------------------- HELPER FUNCTIONS --------------------

def fetch_tickets():
    response = requests.get(
        f"{API_URL}/tickets",
        timeout=15
    )
    response.raise_for_status()

    data = response.json()
    return data if isinstance(data, list) else []


def safe_text(value, fallback="Not available"):
    if value is None or not str(value).strip():
        return fallback
    return str(value)


def pretty(value, fallback="Unknown"):
    """Turn 'auto_resolve' into 'Auto Resolve'."""
    return safe_text(value, fallback).replace("_", " ").title()


def badge(text, color):
    """A small coloured label (pill) shown as HTML."""
    safe = html.escape(str(text))
    return (
        f'<span class="sf-badge" style="color:{color};'
        f'border-color:{color}66;background:{color}1A;">{safe}</span>'
    )


def submit_review(ticket_id, action, edited_response=None):
    return requests.patch(
        f"{API_URL}/tickets/{ticket_id}/review",
        json={
            "action": action,
            "edited_response": edited_response
        },
        timeout=15
    )


def count_frame(records, field, label, prettify=False):
    """Create a chart-ready count table from the actual ticket records."""
    counts = {}

    for record in records:
        value = record.get(field)

        if value is None or not str(value).strip():
            value = "Unknown"
        else:
            value = str(value).strip()

        if prettify:
            value = value.replace("_", " ").title()

        counts[value] = counts.get(value, 0) + 1

    return pd.DataFrame(
        [
            {label: name, "Tickets": count}
            for name, count in sorted(counts.items())
        ],
        columns=[label, "Tickets"]
    )


def chart_colors(names, color_map=None):
    """Pick one colour for each bar."""
    if color_map:
        return [color_map.get(name, GRAY) for name in names]

    colors = []
    palette_index = 0

    for name in names:
        if name == "Unknown":
            colors.append(GRAY)
        else:
            colors.append(INTENT_PALETTE[palette_index % len(INTENT_PALETTE)])
            palette_index += 1

    return colors


def render_bar_chart(frame, label, color_map=None):
    names = frame[label].tolist()
    colors = chart_colors(names, color_map)

    chart = (
        alt.Chart(frame)
        .mark_bar(
            cornerRadiusTopLeft=6,
            cornerRadiusTopRight=6,
            size=38
        )
        .encode(
            x=alt.X(
                f"{label}:N",
                sort=None,
                title=None,
                axis=alt.Axis(
                    labelAngle=0,
                    labelColor="#9CA3AF",
                    labelFontSize=11,
                    labelLimit=100,
                    ticks=False,
                    domain=False
                )
            ),
            y=alt.Y(
                "Tickets:Q",
                title=None,
                axis=alt.Axis(
                    tickMinStep=1,
                    labelColor="#9CA3AF",
                    gridColor="#1F2A44",
                    domain=False,
                    ticks=False
                )
            ),
            color=alt.Color(
                f"{label}:N",
                scale=alt.Scale(domain=names, range=colors),
                legend=None
            ),
            tooltip=[
                alt.Tooltip(f"{label}:N"),
                alt.Tooltip("Tickets:Q")
            ]
        )
        .properties(height=280)
        .configure_view(strokeWidth=0)
    )

    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        # Older Streamlit versions use a different option name
        st.altair_chart(chart, use_container_width=True)


def color_cell(value):
    """Colour the text of a table cell based on its meaning."""
    color = CELL_COLORS.get(str(value))

    if not color:
        return ""

    return f"color: {color}; font-weight: 600;"


# -------------------- HEADER --------------------

st.markdown(
    """
    <div class="sf-hero">
        <div>
            <div class="sf-title">SupportFlow AI</div>
            <div class="sf-subtitle">
                Intelligent Customer Support &amp; Order Resolution Decision Engine
            </div>
        </div>
        <span class="sf-pill">ShopEase Support Desk</span>
    </div>
    """,
    unsafe_allow_html=True
)

header_col1, header_col2 = st.columns([5, 1])

with header_col2:
    if st.button("Refresh Dashboard", width="stretch"):
        st.rerun()

notice = st.session_state.pop("review_notice", None)

if notice:
    st.success(notice)

st.divider()


# -------------------- LOAD TICKETS --------------------

try:
    tickets = fetch_tickets()

except requests.RequestException as error:
    st.error(
        "Cannot connect to SupportFlow AI. "
        "Please check that FastAPI is running on port 8001."
    )
    st.code(str(error))
    st.stop()


# -------------------- KEY METRICS --------------------

total_tickets = len(tickets)

auto_resolved = sum(
    1 for ticket in tickets
    if ticket.get("decision") == "auto_resolve"
)

pending_review = sum(
    1 for ticket in tickets
    if ticket.get("review_status") == "pending_review"
)

escalated = sum(
    1 for ticket in tickets
    if ticket.get("decision") == "escalate"
    and ticket.get("review_status") not in ("approved", "rejected")
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Tickets", total_tickets)
col2.metric("Auto-Resolved", auto_resolved)
col3.metric("Pending Review", pending_review)
col4.metric(
    "Open Escalations",
    escalated,
    help="Escalated tickets that have not yet been approved or rejected."
)

st.divider()


# -------------------- ANALYTICS CHARTS --------------------

st.subheader("Support Analytics")
st.caption(
    "Distribution of the tickets currently stored in the database."
)

chart1, chart2, chart3 = st.columns(3)

intent_chart = count_frame(
    tickets, "intent", "Intent", prettify=True
)
decision_chart = count_frame(
    tickets, "decision", "Decision", prettify=True
)
priority_chart = count_frame(
    tickets, "priority", "Priority", prettify=True
)

with chart1:
    st.markdown("#### Ticket Intents")

    if not intent_chart.empty:
        render_bar_chart(intent_chart, "Intent")
    else:
        st.info("No intent data available yet.")

with chart2:
    st.markdown("#### Decision Distribution")

    if not decision_chart.empty:
        render_bar_chart(decision_chart, "Decision", DECISION_COLORS)
    else:
        st.info("No decision data available yet.")

with chart3:
    st.markdown("#### Priority Distribution")

    if not priority_chart.empty:
        render_bar_chart(priority_chart, "Priority", PRIORITY_COLORS)
    else:
        st.info("No priority data available yet.")

st.divider()


# -------------------- CREATE A CUSTOMER TICKET --------------------

st.subheader("Analyze a Customer Message")

with st.form("ticket_form", clear_on_submit=True):
    customer_name = st.text_input(
        "Customer Name",
        value="Demo Customer"
    )

    order_id = st.text_input(
        "Order ID",
        value="ORD-DEMO-001"
    )

    message = st.text_area(
        "Customer Message",
        placeholder="Example: My refund has not arrived...",
        height=120
    )

    submitted = st.form_submit_button(
        "Analyze Message",
        type="primary"
    )

if submitted:
    if not customer_name.strip() or not message.strip():
        st.warning("Please enter the customer name and message.")

    else:
        try:
            response = requests.post(
                f"{API_URL}/tickets",
                json={
                    "customer_name": customer_name.strip(),
                    "message": message.strip(),
                    "order_id": order_id.strip()
                },
                timeout=90
            )
            response.raise_for_status()

            st.session_state["last_ticket_result"] = response.json()
            st.rerun()

        except requests.RequestException as error:
            st.error(f"Ticket processing failed: {error}")

            if getattr(error, "response", None) is not None:
                st.code(error.response.text)


# -------------------- LATEST TICKET RESULT --------------------

last_result = st.session_state.get("last_ticket_result")

if last_result:
    st.subheader(
        f"Latest Result: Ticket "
        f"#{last_result.get('ticket_id', 'N/A')}"
    )

    result1, result2, result3 = st.columns(3)

    result1.metric(
        "Detected Intent",
        safe_text(last_result.get("intent"), "Unknown").title()
    )

    result2.metric(
        "Priority",
        safe_text(last_result.get("priority"), "Unknown").upper()
    )

    result3.metric(
        "Decision",
        pretty(last_result.get("decision"))
    )

    st.markdown("#### Matched Policies")

    policies = last_result.get("matched_policies") or []

    if policies:
        st.markdown(
            "".join(badge(policy, INDIGO) for policy in policies),
            unsafe_allow_html=True
        )
    else:
        st.info("No matching policy sections were returned.")

    st.markdown("#### Proposed Customer Response")

    st.info(
        safe_text(
            last_result.get("customer_response"),
            "No response was generated."
        )
    )

    st.caption(
        "The response is a draft. No email or refund is sent automatically."
    )

    if st.button("Clear Latest Result"):
        del st.session_state["last_ticket_result"]
        st.rerun()


# -------------------- HUMAN REVIEW QUEUE --------------------

st.divider()
st.subheader("Human Review Queue")

review_tickets = [
    ticket for ticket in tickets
    if (
        ticket.get("review_status") == "pending_review"
        or (
            ticket.get("decision") in ("human_review", "escalate")
            and ticket.get("review_status") in (None, "", "not_required")
        )
    )
]

if review_tickets:
    st.warning(
        f"{len(review_tickets)} ticket(s) need human attention."
    )

    for ticket in review_tickets:
        ticket_id = ticket.get("id", ticket.get("ticket_id"))

        priority = pretty(ticket.get("priority"), "medium")
        decision_label = pretty(ticket.get("decision"))
        sentiment_label = pretty(ticket.get("sentiment"))

        original_response = (
            ticket.get("customer_response")
            or
            "Hello, we apologize for the inconvenience. "
            "Our support team will review your case and "
            "provide an update after verifying the details."
        )

        with st.expander(
            f"Ticket #{ticket_id}  |  {priority.upper()}  |  {decision_label}"
        ):

            st.markdown(
                badge(decision_label, CELL_COLORS.get(decision_label, GRAY))
                + badge(
                    f"{priority} priority",
                    CELL_COLORS.get(priority, GRAY)
                )
                + badge(
                    f"{sentiment_label} sentiment",
                    CELL_COLORS.get(sentiment_label, GRAY)
                ),
                unsafe_allow_html=True
            )

            st.write(
                "**Customer:**",
                safe_text(ticket.get("customer_name"))
            )
            st.write(
                "**Order ID:**",
                safe_text(ticket.get("order_id"))
            )
            st.write(
                "**Customer Message:**",
                safe_text(ticket.get("message"))
            )
            st.write(
                "**Detected Intent:**",
                pretty(ticket.get("intent"))
            )

            st.markdown("#### Proposed Customer Response")

            edited_response = st.text_area(
                "Review or edit the response",
                value=original_response,
                key=f"response_{ticket_id}",
                height=130
            )

            approve_col, reject_col = st.columns(2)

            with approve_col:
                if st.button(
                    "Approve & Save",
                    key=f"approve_{ticket_id}",
                    type="primary",
                    width="stretch"
                ):
                    response_text = (edited_response or "").strip()

                    if not response_text:
                        st.warning("Enter a response before approving.")
                    else:
                        try:
                            result = submit_review(
                                ticket_id,
                                "approve",
                                response_text
                            )
                            result.raise_for_status()

                            st.session_state["review_notice"] = (
                                f"Ticket #{ticket_id} approved and saved."
                            )
                            st.rerun()

                        except requests.RequestException as error:
                            st.error("Approval could not be saved.")

                            if getattr(error, "response", None) is not None:
                                st.code(error.response.text)
                            else:
                                st.code(str(error))

            with reject_col:
                if st.button(
                    "Reject Ticket",
                    key=f"reject_{ticket_id}",
                    width="stretch"
                ):
                    response_text = (edited_response or "").strip()

                    try:
                        result = submit_review(
                            ticket_id,
                            "reject",
                            response_text or None
                        )
                        result.raise_for_status()

                        st.session_state["review_notice"] = (
                            f"Ticket #{ticket_id} rejected and saved."
                        )
                        st.rerun()

                    except requests.RequestException as error:
                        st.error("Rejection could not be saved.")

                        if getattr(error, "response", None) is not None:
                            st.code(error.response.text)
                        else:
                            st.code(str(error))

else:
    st.success("No tickets currently require human review.")


# -------------------- TICKET HISTORY --------------------

st.divider()
st.subheader("Ticket History")

if tickets:
    table_data = [
        {
            "Ticket ID": ticket.get("id", ticket.get("ticket_id")),
            "Customer": safe_text(ticket.get("customer_name")),
            "Order ID": safe_text(ticket.get("order_id")),
            "Intent": pretty(ticket.get("intent")),
            "Sentiment": pretty(ticket.get("sentiment")),
            "Priority": pretty(ticket.get("priority"), "medium"),
            "Decision": pretty(ticket.get("decision")),
            "Status": pretty(ticket.get("status"), "new"),
            "Review Status": pretty(
                ticket.get("review_status"), "not_required"
            )
        }
        for ticket in tickets
    ]

    df = pd.DataFrame(table_data)

    filter1, filter2 = st.columns(2)

    with filter1:
        intents = sorted(
            df["Intent"].dropna().astype(str).unique().tolist()
        )
        selected_intent = st.selectbox(
            "Filter by Intent",
            ["All"] + intents
        )

    with filter2:
        decisions = sorted(
            df["Decision"].dropna().astype(str).unique().tolist()
        )
        selected_decision = st.selectbox(
            "Filter by Decision",
            ["All"] + decisions
        )

    filtered_df = df.copy()

    if selected_intent != "All":
        filtered_df = filtered_df[
            filtered_df["Intent"] == selected_intent
        ]

    if selected_decision != "All":
        filtered_df = filtered_df[
            filtered_df["Decision"] == selected_decision
        ]

    styler = filtered_df.style
    apply_style = styler.map if hasattr(styler, "map") else styler.applymap

    styled_df = apply_style(
        color_cell,
        subset=["Sentiment", "Priority", "Decision", "Status", "Review Status"]
    )

    st.dataframe(
        styled_df,
        width="stretch",
        hide_index=True
    )

else:
    st.info("No tickets found. Submit a customer message to get started.")


# -------------------- FOOTER --------------------

st.divider()
st.caption("SupportFlow AI | Final-Year Project Prototype | ShopEase")