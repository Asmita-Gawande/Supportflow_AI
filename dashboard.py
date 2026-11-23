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


def donut(title, series, color_map):
    with st.container(border=True):
        st.markdown(f"#### {title}")
        data = count_table(series)
        domain = list(data["label"])
        colors = [color_for(label, color_map) for label in domain]
        total_items = int(data["count"].sum())

        base = alt.Chart(data).encode(
            theta=alt.Theta("count:Q", stack=True),
            color=alt.Color(
                "label:N",
                scale=alt.Scale(domain=domain, range=colors),
                legend=alt.Legend(title=None),
            ),
            tooltip=[
                alt.Tooltip("label:N", title="Category"),
                alt.Tooltip("count:Q", title="Tickets"),
            ],
        )

        ring = base.mark_arc(innerRadius=68, outerRadius=102, cornerRadius=4)

        center_num = (
            alt.Chart(pd.DataFrame({"text": [str(total_items)]}))
            .mark_text(
                size=24,
                fontWeight="bold",
                font="JetBrains Mono, monospace",
                color="#F8FAFC",
                dy=-6,
            )
            .encode(text="text:N")
        )
        center_sub = (
            alt.Chart(pd.DataFrame({"text": ["TOTAL"]}))
            .mark_text(
                size=10,
                fontWeight="bold",
                font="Inter, sans-serif",
                color="#94A3B8",
                dy=14,
            )
            .encode(text="text:N")
        )

        show_chart((ring + center_num + center_sub).properties(height=255))


def bars(title, series, color_map=None):
    with st.container(border=True):
        st.markdown(f"#### {title}")
        data = count_table(series)
        domain = list(data["label"])
        if color_map:
            colors = [color_for(label, color_map) for label in domain]
        else:
            colors = [DEFAULT_COLOR] * len(domain)

        chart = (
            alt.Chart(data)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=32)
            .encode(
                x=alt.X(
                    "label:N",
                    sort="-y",
                    title=None,
                    axis=alt.Axis(labelAngle=0, labelLimit=120),
                ),
                y=alt.Y("count:Q", title=None, axis=alt.Axis(tickMinStep=1)),
                color=alt.Color(
                    "label:N",
                    scale=alt.Scale(domain=domain, range=colors),
                    legend=None,
                ),
                tooltip=[
                    alt.Tooltip("label:N", title="Category"),
                    alt.Tooltip("count:Q", title="Tickets"),
                ],
            )
            .properties(height=255)
        )
        show_chart(chart)


# ---------- Charts ----------
left, right = st.columns(2)
with left:
    donut("Decisions", df["decision"], DECISION_COLORS)
with right:
    bars("Customer intents", df["intent"])

left, right = st.columns(2)
with left:
    bars("Sentiment", df["sentiment"], SENTIMENT_COLORS)
with right:
    donut("Review status", df["review_status"], REVIEW_COLORS)

bars("Priority levels", df["priority"], PRIORITY_COLORS)

st.write("")

# ---------- Recent tickets ----------
hdr_col, btn_col = st.columns([5, 1])
with hdr_col:
    st.subheader("Recent tickets")
with btn_col:
    if st.button("↻ Refresh", use_container_width=True):
        st.rerun()

recent = pd.DataFrame(
    [
        {
            "Ticket ID": f"#{t.get('id')}",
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
    use_container_width=True,
)

st.divider()
st.caption("SupportFlow AI · ShopEase Intelligent Resolution Engine")