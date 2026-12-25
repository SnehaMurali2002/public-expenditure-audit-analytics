import streamlit as st
from auditor_engine import ask, explain, bq_client, gemini_client

st.set_page_config(page_title="Ask the Auditor", page_icon="🔍", layout="wide")


@st.cache_resource
def get_clients():
    return bq_client(), gemini_client()


bq, gem = get_clients()

st.title("Ask the Auditor")
st.caption("Ask about FY 2025-26 payments in plain English. "
           "Synthetic data for portfolio purposes.")

EXAMPLES = [
    "Which 5 vendors have the highest risk score, and in which city?",
    "How many payments were flagged for each red-flag rule?",
    "How much was spent each month, in crore?",
    "Which department has the highest value at risk?",
    "Which city has the most High or Critical risk vendors?",
    "Which rule has the lowest precision?",
]

if "question" not in st.session_state:
    st.session_state.question = ""

clicked = False
with st.sidebar:
    st.header("Try these")
    for ex in EXAMPLES:
        if st.button(ex):
            st.session_state.question = ex
            clicked = True
    st.markdown("---")
    st.caption("Safety: read-only SELECT queries, one statement, "
               "and a 200 MB limit for each question.")

question = st.text_input("Your question", key="question", max_chars=300,
                         placeholder="For example: Which vendors in Salem look riskiest?")
go = st.button("Ask", type="primary")

if (go or clicked) and question.strip():
    with st.spinner("Thinking..."):
        try:
            sql, df = ask(question, bq, gem)
            note = explain(question, df, gem) if len(df) else "No rows matched your question."
        except Exception as e:
            st.error("Sorry, I couldn't answer that. Try asking it a different way.")
            with st.expander("Details"):
                st.write(str(e))
            st.stop()

    st.subheader("Answer")
    st.write(note)
    st.dataframe(df)

    numbers = df.select_dtypes("number").columns
    words = df.select_dtypes(exclude="number").columns
    if len(numbers) >= 1 and len(words) >= 1 and 2 <= len(df) <= 30:
        st.bar_chart(df.set_index(words[0])[numbers[0]])

    with st.expander("See the SQL that was run"):
        st.code(sql, language="sql")