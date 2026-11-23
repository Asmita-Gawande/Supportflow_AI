import streamlit as st

from ui_helpers import hero, setup_page

setup_page("Policy Search", "📚")
hero(
    "Policy Search",
    "Semantic search across the ShopEase policy knowledge base",
    "pgvector · MiniLM",
)

st.caption(
    "Search by meaning, not exact words. For example, 'can I send "
    "something back after a month?' will find the return policy."
)

EXAMPLES = [
    "My refund has not arrived",
    "Can I return something after a month?",
    "My package was delivered to the wrong address",
    "I want to cancel my order",
]


def use_example(text):
    st.session_state["ps_query"] = text


st.markdown('<div class="sf-label">Quick Presets · Try an example</div>', unsafe_allow_html=True)
example_columns = st.columns(len(EXAMPLES))
for column, example in zip(example_columns, EXAMPLES):
    column.button(
        example,
        on_click=use_example,
        args=(example,),
        key=f"ex_{example}",
        use_container_width=True,
    )

st.write("")

with st.container(border=True):
    q_col, limit_col = st.columns([4, 1])
    with q_col:
        query = st.text_input(
            "Describe a situation or question",
            key="ps_query",
            placeholder="e.g. My package was delivered to the wrong address",
        )
    with limit_col:
        limit = st.segmented_control(
            "Max results",
            options=[3, 5, 8],
            default=3,
        ) or 3

    if st.button("Search policies", type="primary"):
        if not query.strip():
            st.warning("Please type a question first.")
        else:
            try:
                from semantic_search import search_similar_policies

                with st.spinner("Searching the knowledge base..."):
                    results = search_similar_policies(query.strip(), limit=limit)
                st.session_state["ps_results"] = results
                st.session_state["ps_searched"] = query.strip()
            except Exception as error:
                st.error(f"Search failed: {error}")
                st.stop()

results = st.session_state.get("ps_results")

if results is not None:
    st.divider()
    st.subheader(f"Results for: {st.session_state['ps_searched']}")

    if not results:
        st.info("No matching policies found.")

    for number, item in enumerate(results, start=1):
        match = max(0.0, min(1.0, 1 - item["distance"]))

        with st.container(border=True):
            title_col, score_col = st.columns([4, 1])
            title_col.markdown(f"#### {number}. {item['policy']}")
            score_col.metric("Match", f"{match:.0%}")
            st.progress(match)
            st.write(item["section"])
            st.caption(f"Vector distance: {item['distance']:.4f}")