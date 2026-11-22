import altair as alt
import pandas as pd
import streamlit as st

from ui_helpers import (
    DECISION_COLORS,
    DEFAULT_COLOR,
    PRIORITY_COLORS,
    REVIEW_COLORS,
    SENTIMENT_COLORS,
    api_request,
    color_cell,
    color_for,
    hero,
    is_open_escalation,
    needs_review,
    pretty,
    setup_page,
    show_chart,
)

setup_page("Overview", "📊")
hero(
    "SupportFlow AI",
    "Intelligent customer support and order resolution decision engine",
    "ShopEase · Overview",
)

tickets, error = api_request("GET", "/tickets")
if error:
    st.error(error)
    st.stop()

if not tickets:
    st.info(
        "No tickets yet. Submit one on the New Message page, "
        "or run seed_demo.py to add sample data."
    )
    st.stop()

df = pd.DataFrame(tickets)
for column in ["intent", "sentiment", "priority", "decision", "review_status"]:
    if column not in df.columns:
        df[column] = None

# ---------- Key numbers ----------
total = len(tickets)
auto_count = sum(1 for t in tickets if t.get("decision") == "auto_resolve")
pending_count = sum(1 for t in tickets if needs_review(t))
escalated_count = sum(1 for t in tickets if is_open_escalation(t))
high_count = sum(
    1 for t in tickets
    if str(t.get("priority", "")).lower() in ("high", "urgent", "critical")
)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total tickets", total)
c2.metric("Auto-resolved", f"{auto_count / total:.0%}")
c3.metric("Awaiting review", pending_count)
c4.metric(
    "Open escalations",
    escalated_count,
    help="Escalated tickets that are not yet approved or rejected.",
)
c5.metric("High priority", high_count)

st.write("")


# ---------- Chart helpers ----------
def count_table(series):
    labels = series.apply(lambda value: pretty(value))
    counts = labels.value_counts().reset_index()
    counts.columns = ["label", "count"]
    return counts


def donut(series, color_map):
    data = count_table(series)
    domain = list(data["label"])
    colors = [color_for(label, color_map) for label in domain]
    chart = (
        alt.Chart(data)
        .mark_arc(innerRadius=60)
        .encode(
            theta=alt.Theta("count:Q"),
            color=alt.Color(
                "label:N",
                scale=alt.Scale(domain=domain, range=colors),
                legend=alt.Legend(title=None),
            ),
            tooltip=["label", "count"],
        )
        .properties(height=280)
    )
    show_chart(chart)


def bars(series, color_map=None):
    data = count_table(series)
    domain = list(data["label"])
    if color_map:
        colors = [color_for(label, color_map) for label in domain]
    else:
        colors = [DEFAULT_COLOR] * len(domain)
    chart = (
        alt.Chart(data)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=38)
        .encode(
            x=alt.X("label:N", sort="-y", title=None,
                    axis=alt.Axis(labelAngle=0, labelLimit=110)),
            y=alt.Y("count:Q", title=None, axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                "label:N",
                scale=alt.Scale(domain=domain, range=colors),
                legend=None,
            ),
            tooltip=["label", "count"],
        )
        .properties(height=280)
    )
    show_chart(chart)


# ---------- Charts ----------
left, right = st.columns(2)
with left:
    st.subheader("Decisions")
    donut(df["decision"], DECISION_COLORS)
with right:
    st.subheader("Customer intents")
    bars(df["intent"])

left, right = st.columns(2)
with left:
    st.subheader("Sentiment")
    bars(df["sentiment"], SENTIMENT_COLORS)
with right:
    st.subheader("Review status")
    donut(df["review_status"], REVIEW_COLORS)

st.subheader("Priority levels")
bars(df["priority"], PRIORITY_COLORS)

# ---------- Recent tickets ----------
st.subheader("Recent tickets")
recent = pd.DataFrame(
    [
        {
            "Ticket ID": t.get("id"),
            "Customer": t.get("customer_name"),
            "Intent": pretty(t.get("intent")),
            "Sentiment": pretty(t.get("sentiment")),
            "Priority": pretty(t.get("priority"), "Medium"),
            "Decision": pretty(t.get("decision")),
            "Review Status": pretty(t.get("review_status"), "Not Required"),
        }
        for t in tickets[:10]
    ]
)

styler = recent.style
apply_style = styler.map if hasattr(styler, "map") else styler.applymap
st.dataframe(
    apply_style(
        color_cell,
        subset=["Sentiment", "Priority", "Decision", "Review Status"],
    ),
    hide_index=True,
)

if st.button("Refresh data"):
    st.rerun()

st.divider()
st.caption("SupportFlow AI | Final-Year Project Prototype | ShopEase")