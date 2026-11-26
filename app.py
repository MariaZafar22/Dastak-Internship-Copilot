from datetime import date

import streamlit as st

from agent import config
from agent.brain import GeminiBrain, RuleBrain
from agent.core import Agent
from agent.db import Database
from agent.demo import seed_demo
from agent.memory import ConversationMemory
from agent.tools import ToolRegistry

st.set_page_config(page_title="Dastak", page_icon="🚪", layout="wide")
st.markdown(
    "<style>h1,h2,h3{font-weight:800!important}.stChatMessage{border-radius:14px}</style>",
    unsafe_allow_html=True,
)

STAGE_ICONS = {"Understand": "🧠", "Decide": "🧭", "Tool": "🔧", "Respond": "💬", "Error": "⚠️", "Stopped": "⛔"}
EXAMPLES = [
    "What is due this week?",
    "Show my applications",
    "Give me a pipeline summary",
    "Draft a follow-up email for Northwind AI",
    "Check github MariaZafar22/NoteWise-Study-Companion",
]


@st.cache_resource
def get_db():
    return Database(config.DB_PATH)


db = get_db()
has_key = bool(config.gemini_key())

# ---------------------------------------------------------------- sidebar: controls
with st.sidebar:
    st.header("🚪 Dastak")
    choice = st.radio(
        "Agent brain",
        ["Gemini (function calling)", "Demo (offline rules)"],
        index=0 if has_key else 1,
        help="Demo mode understands simple commands and needs no API key.",
    )
    use_gemini = choice.startswith("Gemini") and has_key
    if choice.startswith("Gemini") and not has_key:
        st.warning("No GEMINI_API_KEY found, so demo mode is active.")
    if st.button("Load demo data", use_container_width=True):
        added = seed_demo(db, date.today())
        st.success(f"Added {added} sample applications." if added else "Demo data already loaded.")
    if st.button("Reset conversation", use_container_width=True):
        for key in ("messages", "agent_gemini", "agent_demo"):
            st.session_state.pop(key, None)
        st.rerun()

mode_key = "agent_gemini" if use_gemini else "agent_demo"
if mode_key not in st.session_state:
    brain = GeminiBrain() if use_gemini else RuleBrain()
    st.session_state[mode_key] = Agent(
        brain, ToolRegistry(db), ConversationMemory(config.MEMORY_WINDOW)
    )
agent = st.session_state[mode_key]
messages = st.session_state.setdefault("messages", [])

# ---------------------------------------------------------------- main
st.title("🚪 Dastak")
st.caption("Your internship copilot  ·  Understand → Decide → Use tool → Process → Respond")

queued = st.session_state.pop("queued", None)
typed = st.chat_input("Ask me to add, update, find or summarise your applications")
prompt = queued or typed

if prompt:
    messages.append({"role": "user", "content": prompt})
    with st.spinner("Agent is working..."):
        result = agent.run(prompt)
    messages.append({"role": "assistant", "content": result["answer"], "steps": result["steps"]})

# ---------------------------------------------------------------- sidebar: live data
with st.sidebar:
    st.divider()
    counts = db.counts()
    st.metric("Applications tracked", sum(counts.values()))
    rows = db.list()
    if rows:
        st.dataframe(
            [{"Company": r["company"], "Role": r["role"], "Status": r["status"], "Deadline": r["deadline"] or "-"} for r in rows],
            hide_index=True,
        )
    st.caption(f"Brain: {agent.brain.label}")

if not messages:
    st.info("Try one of these, or type your own request. Press **Load demo data** in the sidebar for sample applications.")
    cols = st.columns(len(EXAMPLES))
    for col, example in zip(cols, EXAMPLES):
        if col.button(example, use_container_width=True):
            st.session_state["queued"] = example
            st.rerun()

for message in messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("steps"):
            with st.expander(f"🔎 Agent steps ({len(message['steps'])})"):
                for step in message["steps"]:
                    icon = STAGE_ICONS.get(step["stage"], "•")
                    if step["stage"] == "Tool":
                        status = "ok" if step["result"].get("ok") else "error"
                        st.markdown(f"{icon} **Tool result** `{step['name']}` → {status}")
                    elif step["stage"] == "Respond":
                        st.markdown(f"{icon} **Respond**")
                    else:
                        st.markdown(f"{icon} **{step['stage']}**: `{step['detail']}`")
