# 🚪 **Dastak: Internship Copilot**

**An AI agent that manages your internship applications through plain conversation. It understands what you want, picks the right tool, talks to a database and the GitHub API, remembers you between sessions, and refuses to do anything risky without your approval.**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![Gemini](https://img.shields.io/badge/LLM-Gemini%20Function%20Calling-4285F4) ![SQLite](https://img.shields.io/badge/Database-SQLite-003B57) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B) ![Tests](https://img.shields.io/badge/Tests-22%20passing-brightgreen)

---

> **Dastak** (دستک) means **“knock”** in Urdu. Opportunities knock, and this agent helps you be ready to open the door.

## **🎯 Why this project**

Tracking applications in notes and spreadsheets means missed deadlines and forgotten follow-ups. A chatbot could talk about it, but only an **agent** can actually do something about it: save the application, check the calendar, draft the email, and look up a repository. This project is a small but complete example of how a trustworthy agent is built, from the loop at its core to the guardrails around it.

## **🤖 Chatbot vs agent**

| | **Chatbot** | **Dastak agent** |
|---|---|---|
| **Output** | Text only | Text **plus real actions** |
| **Data** | What the model remembers | Live database and external API |
| **Steps** | One reply per question | **Multi-step** plans (date lookup, then save, then check deadlines) |
| **Memory** | Forgets after the chat | Short-term window **and** long-term database memory |
| **Safety** | Hopes for the best | Allowlist, validation, step limits, human confirmation |

## **🔁 The agent loop**

```mermaid
flowchart LR
    A[1. Understand task] --> B[2. Decide action]
    B --> C[3. Use tool]
    C --> D[4. Process result]
    D -->|needs more work| B
    D -->|done| E[5. Respond]
```

Every request runs through this loop in `agent/core.py`. The agent can chain several tools in one request, and every step is shown in the app under **🔎 Agent steps**, so nothing happens in secret.

**Example: "Add ML Intern at Northwind AI, due next Friday, then tell me what is due soon"**

1. **Understand**: needs a date, a save, and a deadline check
2. **Decide**: `get_current_date()` to resolve "next Friday"
3. **Use tool → Process**: today is Thursday, so the date is the following Friday
4. **Decide**: `add_application(company, role, deadline)`
5. **Decide**: `upcoming_deadlines(days=14)`
6. **Respond**: confirms the save and lists what is due

## **🧰 Tools**

| **Tool** | **What it does** | **Type** |
|---|---|---|
| `get_current_date` | Resolves "today", "tomorrow", "next Friday" | Helper |
| `add_application` | Saves a company, role, deadline and status | Database |
| `list_applications` | Lists everything, optionally by status | Database |
| `update_status` | Moves an application to Interview, Offer and so on | Database |
| `upcoming_deadlines` | Shows what is due soon and what is overdue | Database |
| `pipeline_summary` | Counts per status plus the next deadline | Analytics |
| `delete_application` | Deletes only after **human confirmation** | Guarded |
| `draft_followup_email` | Writes an email **draft** (never sends) | Automation |
| `check_github_repo` | Reads stars, forks and last update | **External API** |
| `remember_preference` | Saves facts such as your name or target role | Memory |
| `recall_preferences` | Reads those facts back | Memory |

## **🧠 Memory and state**

- **Working state**: the history of the current request, so each decision sees earlier tool results
- **Short-term memory**: a sliding window of recent messages (`MEMORY_WINDOW`) so follow-ups like "mark it as Interview" make sense
- **Long-term memory**: SQLite stores your applications and preferences, so the agent still knows you tomorrow
- **Pending-action state**: a deletion waits for approval in a *later* message

## **🛡️ Safety and limitations**

Safety is built in and covered by automated tests.

| **Risk** | **Guardrail** | **Test** |
|---|---|---|
| Model calls a tool that does not exist | Strict **allowlist** of tools | `test_unknown_tool_and_bad_arguments` |
| Model sends wrong or extra arguments | Schema validation before every call | `test_unknown_tool_and_bad_arguments` |
| SQL injection through user text | Parameterised queries only | `test_sql_injection_is_stored_as_plain_text` |
| Model deletes data on its own | **Human-in-the-loop**: confirmation only counts in the next user message | `test_delete_needs_confirmation_in_a_later_turn` |
| Endless tool loops | Step limit and duplicate-call blocking | `test_step_limit_stops_runaway_agent` |
| Unsafe URLs (SSRF) | Only `owner/name` accepted, host fixed to `api.github.com` | `test_github_tool_validation_and_errors` |
| Prompt injection inside tool output | Tool results treated as data, never as instructions | `test_prompt_injection_in_tool_output_stays_data` |
| Emails sent by mistake | Drafts only, no send capability exists | `test_email_is_draft_only_and_uses_saved_name` |
| API, quota or network failure | Errors caught and explained, the app never crashes | `test_model_failure_is_handled_gracefully` |

**Honest limitations**

- The language model can still misunderstand a request, so important actions always show their result
- Demo mode understands only simple commands and is meant for exploring the app
- Dates must be real calendar dates, and the agent resolves relative words through the date tool
- A single local SQLite file means one user, not a multi-user service
- GitHub allows a limited number of anonymous requests per hour

## **🗂️ Project structure**

```
Dastak-Internship-Copilot/
├── app.py                 # Streamlit chat app with live agent steps
├── cli.py                 # Terminal chat
├── requirements.txt
├── .env.example
├── screenshots/
├── agent/
│   ├── core.py            # The agent loop
│   ├── brain.py           # Gemini function calling + offline demo brain
│   ├── tools.py           # 11 tools, allowlist and validation
│   ├── db.py              # SQLite (applications + preferences)
│   ├── memory.py          # Short-term conversation window
│   ├── demo.py            # Fictional sample data
│   └── config.py
└── tests/
    └── test_agent.py      # 22 tests covering tools, loop and guardrails
```

## **🚀 Getting started**

**1. Clone and install**

```bash
git clone https://github.com/MariaZafar22/Dastak-Internship-Copilot.git
cd Dastak-Internship-Copilot
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

**2. Add your Gemini key** (optional, demo mode works without it)

```bash
copy .env.example .env       # Windows
# cp .env.example .env       # macOS / Linux
```

Open `.env` and set `GEMINI_API_KEY`. A free key is available from [Google AI Studio](https://aistudio.google.com/apikey).

**3. Run**

```bash
streamlit run app.py
```

Press **Load demo data** in the sidebar, then try the example prompts. Or chat in the terminal:

```bash
python cli.py --steps
```

## **💬 Things to try**

- *What is due this week?*
- *Add Data Intern at Zephyr, deadline 30 December 2026*
- *Mark Northwind AI as Interview and draft a thank-you email*
- *Give me a pipeline summary*
- *Check github MariaZafar22/NoteWise-Study-Companion*
- *Remember that my name is Maria* (then ask for an email draft)
- *Delete Cedar Systems* (the agent will ask you to confirm first)

## **🧪 Tests**

```bash
python -m pytest -q
```

22 tests cover every tool, the multi-step loop, memory, the Gemini message format and each guardrail above.

## **🛠️ Tech stack**

**Python** · **Google Gemini (native function calling)** · **SQLite** · **Streamlit** · **GitHub REST API** · **pytest**

## **🔮 Next ideas**

- Calendar sync and reminder notifications
- Reading job posts from a link and filling the application automatically
- A second agent that reviews drafts before they reach you

---

**👩‍💻 Built by Maria Zafar**

**GitHub:** [MariaZafar22](https://github.com/MariaZafar22) · **LinkedIn:** [MariaZafar22](https://linkedin.com/in/MariaZafar22)

*A smart agent is not the one that can do everything, but the one that knows when to stop and ask.*
