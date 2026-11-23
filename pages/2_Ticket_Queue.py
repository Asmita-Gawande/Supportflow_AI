import pandas as pd
import streamlit as st

from ui_helpers import (
    DECISION_COLORS,
    PRIORITY_COLORS,
    SENTIMENT_COLORS,
    api_request,
    badge,
    color_cell,
    hero,
    needs_review,
    pretty,
    setup_page,
)

setup_page("Ticket Queue", "🎫")
hero(
    "Ticket Queue",
    "Human review of cases the engine is not allowed to close on its own",
    "Human in the Loop",
)

# Style secondary buttons inside review cards as clean red-outlined ghost buttons
st.markdown(
    """
    <style>
    [data-testid="stVerticalBlockBorderWrapper"] .stButton > button:not([kind="primary"]) {
        background: transparent !important;
        border: 1px solid rgba(239, 68, 68, 0.5) !important;
        color: #F87171 !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"] .stButton > button:not([kind="primary"]):hover {
        background: rgba(239, 68, 68, 0.12) !important;
        border-color: #EF4444 !important;
        box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.2) !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

flash = st.session_state.pop("flash", None)
if flash:
    kind, text = flash
    (st.success if kind == "success" else st.error)(text)

tickets, error = api_request("GET", "/tickets")
if error:
    st.error(error)
    st.stop()

pending = [ticket for ticket in tickets if needs_review(ticket)]

pending_tab, all_tab = st.tabs(
    [f"Pending review ({len(pending)})", "All tickets"]
)

# ---------- Pending review ----------
with pending_tab:
    if not pending:
        st.success("Nothing waiting. The review queue is empty.")
    else:
        st.caption(f"{len(pending)} ticket(s) waiting for a decision")

        for ticket in pending:
            tid = ticket["id"]
            original_response = (
                ticket.get("customer_response")
                or "Hello, we apologize for the inconvenience. Our support "
                   "team will review your case and provide an update after "
                   "verifying the details."
            )

            with st.container(border=True):
                st.markdown(
                    f"#### Ticket <span class='sf-mono'>#{tid}</span> · "
                    f"{ticket.get('customer_name')} · "
                    f"<span class='sf-mono'>{ticket.get('order_id') or '-'}</span>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    badge(ticket.get("decision"), DECISION_COLORS)
                    + badge(ticket.get("priority"), PRIORITY_COLORS)
                    + badge(ticket.get("sentiment"), SENTIMENT_COLORS)
                    + badge(ticket.get("intent")),
                    unsafe_allow_html=True,
                )
                st.write("")
                st.markdown(
                    '<div class="sf-label">Customer message</div>',
                    unsafe_allow_html=True,
                )
                st.info(ticket.get("message"))

                edited = st.text_area(
                    "Reply to customer (you can edit it)",
                    value=original_response,
                    key=f"resp_{tid}",
                    height=130,
                )
                note = st.text_input(
                    "Reviewer note (saved if you reject)",
                    key=f"note_{tid}",
                    placeholder="Optional internal note explaining rejection...",
                )

                approve_col, reject_col, _ = st.columns([1.2, 1.2, 4])

                if approve_col.button(
                    "✓ Approve", key=f"ap_{tid}", type="primary", use_container_width=True
                ):
                    _, err = api_request(
                        "PATCH",
                        f"/tickets/{tid}/review",
                        json={"action": "approve", "edited_response": edited},
                    )
                    st.session_state["flash"] = (
                        ("error", err) if err
                        else ("success", f"Ticket #{tid} approved and saved.")
                    )
                    st.rerun()

                if reject_col.button(
                    "✕ Reject", key=f"rj_{tid}", use_container_width=True
                ):
                    _, err = api_request(
                        "PATCH",
                        f"/tickets/{tid}/review",
                        json={
                            "action": "reject",
                            "edited_response": note.strip() or None,
                        },
                    )
                    st.session_state["flash"] = (
                        ("error", err) if err
                        else ("success", f"Ticket #{tid} rejected and saved.")
                    )
                    st.rerun()

# ---------- All tickets ----------
with all_tab:
    if not tickets:
        st.info("No tickets yet.")
    else:
        table = pd.DataFrame(
            [
                {
                    "Ticket ID": f"#{t.get('id')}",
                    "Customer": t.get("customer_name"),
                    "Order ID": t.get("order_id") or "-",
                    "Intent": pretty(t.get("intent")),
                    "Sentiment": pretty(t.get("sentiment")),
                    "Priority": pretty(t.get("priority"), "Medium"),
                    "Decision": pretty(t.get("decision")),
                    "Status": pretty(t.get("status"), "New"),
                    "Review Status": pretty(
                        t.get("review_status"), "Not Required"
                    ),
                }
                for t in tickets
            ]
        )

        f1, f2 = st.columns(2)
        intents = sorted(table["Intent"].unique())
        decisions = sorted(table["Decision"].unique())
        chosen_intent = f1.selectbox("Filter by intent", ["All"] + intents)
        chosen_decision = f2.selectbox(
            "Filter by decision", ["All"] + decisions
        )

        filtered = table.copy()
        if chosen_intent != "All":
            filtered = filtered[filtered["Intent"] == chosen_intent]
        if chosen_decision != "All":
            filtered = filtered[filtered["Decision"] == chosen_decision]

        st.caption(f"Showing {len(filtered)} of {len(table)} tickets")

        styler = filtered.style
        apply_style = styler.map if hasattr(styler, "map") else styler.applymap
        st.dataframe(
            apply_style(
                color_cell,
                subset=[
                    "Sentiment", "Priority", "Decision",
                    "Status", "Review Status",
                ],
            ),
            hide_index=True,
            use_container_width=True,
        )

        st.download_button(
            "Download as CSV",
            filtered.to_csv(index=False).encode("utf-8"),
            file_name="supportflow_tickets.csv",
            mime="text/csv",
        )