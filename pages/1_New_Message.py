import streamlit as st

from ui_helpers import (
    DECISION_COLORS,
    DECISION_EXPLANATIONS,
    PRIORITY_COLORS,
    SENTIMENT_COLORS,
    api_request,
    badge,
    hero,
    setup_page,
)

setup_page("New Message", "✉️")
hero(
    "Analyse a Customer Message",
    "See how the engine reads, decides and drafts a reply in real time",
    "Live engine",
)

SAMPLES = {
    "Damaged item": (
        "Riya Sharma", "ORD-1001",
        "My order arrived damaged and I want a refund immediately.",
    ),
    "Where is my order?": (
        "Aman Verma", "ORD-1002",
        "Hi, can you tell me where my order is? It has not arrived yet.",
    ),
    "Angry customer": (
        "Neha Singh", "ORD-1003",
        "This is the worst service ever. I was charged twice and nobody "
        "is helping me. I will take legal action.",
    ),
    "Cancel order": (
        "Karan Patel", "ORD-1004",
        "Please cancel my order, I ordered the wrong size.",
    ),
}


def load_sample(name, order, message):
    st.session_state["nm_name"] = name
    st.session_state["nm_order"] = order
    st.session_state["nm_msg"] = message


st.markdown('<div class="sf-label">Try a sample</div>', unsafe_allow_html=True)
sample_columns = st.columns(len(SAMPLES))
for column, (label, values) in zip(sample_columns, SAMPLES.items()):
    column.button(label, on_click=load_sample, args=values, key=f"s_{label}")

name_col, order_col = st.columns(2)
name = name_col.text_input("Customer name", key="nm_name")
order = order_col.text_input("Order ID", key="nm_order")
message = st.text_area("Customer message", key="nm_msg", height=140)

if st.button("Analyse message", type="primary"):
    if not (name.strip() and order.strip() and message.strip()):
        st.warning("Please fill in the name, order ID and message.")
    else:
        with st.spinner("Analysing message..."):
            result, error = api_request(
                "POST",
                "/tickets",
                json={
                    "customer_name": name.strip(),
                    "order_id": order.strip(),
                    "message": message.strip(),
                },
            )
        if error:
            st.error(error)
        else:
            st.session_state["nm_result"] = result

result = st.session_state.get("nm_result")
if result:
    st.divider()
    st.subheader(f"Result for Ticket #{result['ticket_id']}")

    c1, c2, c3, c4 = st.columns(4)
    for column, label, value, colors in [
        (c1, "Intent", result["intent"], None),
        (c2, "Sentiment", result["sentiment"], SENTIMENT_COLORS),
        (c3, "Priority", result["priority"], PRIORITY_COLORS),
        (c4, "Decision", result["decision"], DECISION_COLORS),
    ]:
        column.markdown(
            f'<div class="sf-label">{label}</div>{badge(value, colors)}',
            unsafe_allow_html=True,
        )

    st.write("")
    explanation = DECISION_EXPLANATIONS.get(result["decision"], "")
    if result["review_status"] == "pending_review":
        st.warning(f"{explanation} It is now in the Ticket Queue.")
    else:
        st.success(explanation)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Matched policies")
        if result["matched_policies"]:
            for policy in result["matched_policies"]:
                st.markdown(f"- {policy}")
        else:
            st.caption("No matching policies found.")
    with right:
        st.markdown("#### Drafted reply")
        with st.container(border=True):
            st.write(result["customer_response"]) 