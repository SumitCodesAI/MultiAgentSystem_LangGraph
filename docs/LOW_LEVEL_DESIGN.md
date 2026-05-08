# Low Level Design — Multi-Agent LangGraph System

## 1. File Structure

```
MultiAgentSystem_LangGraph/
├── src/
│   ├── run_demo.py           ← Entry point (CLI)
│   ├── multi_agent_graph.py  ← All agents + graph wiring
│   └── llm_client.py         ← OpenAI API wrapper
├── docs/
│   ├── LOW_LEVEL_DESIGN.md   ← This file
│   └── architecture.jpg      ← Architecture diagram
├── .env                      ← Your API key (git-ignored)
├── .env.example              ← Key template for new users
└── requirements.txt
```

---

## 2. Execution Entry Point

**File:** `src/run_demo.py`

```
python src/run_demo.py --topic "..." --audience "..."
          |
          ▼
      run_demo(topic, audience)     <-- defined in multi_agent_graph.py
          |
          ▼
      build_graph().invoke(initial_state)
```

`run_demo()` creates the initial state dictionary and hands it to the
compiled LangGraph workflow. From this point the graph takes control
and calls agents in order.

---

## 3. Where LLM Is Defined and Configured

**File:** `src/llm_client.py`

This is the **only file** that knows about OpenAI. No other file imports
the OpenAI library directly.

### 3.1 How the API key is loaded

```python
# line 14 — loads .env file into environment variables at import time
load_dotenv()

# line 17 — reads the model name (defaults to gpt-4o-mini if not set)
_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
```

### 3.2 How the client is created

```python
def _get_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")   # reads from .env
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set...")
    return OpenAI(api_key=api_key)           # key found → create client
```

**Decision point:** If `OPENAI_API_KEY` is missing or empty, `_get_client()`
raises an error immediately. This project is intentionally LLM-only.

### 3.3 The chat() function — the only public interface agents use

```python
def chat(system: str, user: str) -> str:
    client = _get_client()

    response = client.chat.completions.create(
        model=_MODEL,            # gpt-4o-mini by default
        messages=[
            {"role": "system", "content": system},  # agent's role/instructions
            {"role": "user",   "content": user},    # agent's actual input
        ],
        temperature=0.4,         # low temperature = more focused output
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("OpenAI returned an empty response.")
    return content
```

**Summary:** `chat()` takes two strings — a system prompt and a user prompt —
and returns the LLM's reply as a string.

---

## 4. Where chat() Is Imported in the Graph

**File:** `src/multi_agent_graph.py`

```python
from llm_client import chat
```

`chat` is imported once at the top of the file and is available to all 5 agent functions.
This works because `run_demo.py` runs from the `src/` directory, so `llm_client` is on the path.

---

## 5. How to Run

**Requirements:** Python 3.10+, an OpenAI API key in `.env`

```bash
# 1. Clone and enter the repo
git clone https://github.com/<your-username>/MultiAgentSystem_LangGraph.git
cd MultiAgentSystem_LangGraph

# 2. Create virtual environment and activate it
python -m venv .venv
.venv\Scripts\activate       # Windows
source .venv/bin/activate    # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your .env file and add your key
copy .env.example .env       # Windows
cp .env.example .env         # macOS / Linux
# Open .env and set:  OPENAI_API_KEY=sk-...

# 5. Run the pipeline
python src/run_demo.py

# Or with a custom topic
python src/run_demo.py --topic "Your topic here" --audience "beginners"
```

`run_demo.py` is the only entry point needed. It runs all 5 agents end-to-end and prints the final polished output. No separate test script is required.

---

## 6. Exact LLM Call in Each Agent

### 6.1 Planner Agent

**What it does:** Asks the LLM to produce a numbered 5-section content plan.

```python
llm_reply = chat(
    system="You are a project planner for technical learning content. "
           "Given a topic, audience, and constraints, produce a clear numbered "
           "section plan (5 sections) that a writer can follow. Be concise.",
    user=f"Topic: {topic}\nAudience: {audience}\nConstraints: {constraints}\n\n"
         "Return only the section plan."
)
plan = llm_reply
```

**Writes to state:** `plan`

---

### 6.2 Researcher Agent

**What it does:** Asks the LLM for 4–6 bullet-point key facts about the topic.

```python
llm_reply = chat(
    system="You are a research assistant for technical learning content. "
           "Given a topic, return 4–6 concise bullet-point key points a writer "
           "should include. Focus on clarity for beginners.",
    user=f"Topic: {topic}\n\nReturn only the bullet points."
)
research_notes = llm_reply
```

**Writes to state:** `research_notes`

---

### 6.3 Writer Agent

**What it does:** Asks the LLM to write a full Markdown draft using the plan
and research notes. On a second pass (review loop), it also receives the
reviewer's feedback and incorporates it.

```python
# feedback_section is only added when the writer is running for a 2nd time
feedback_section = ""
if previous_feedback and previous_feedback != "Looks good. Ready to finalize.":
    feedback_section = f"\nPrevious reviewer feedback to address:\n{previous_feedback}\n"

llm_reply = chat(
    system="You are a technical writer creating beginner-friendly learning content. "
           "Write a clear Markdown draft using the plan and research notes provided. "
           "Include: a project-purpose section, main content, and a brief explanation "
           "of why the project is easy to understand. "
           "If reviewer feedback is included, address it in the new draft.",
    user=f"Plan:\n{plan}\n\nResearch notes:\n{notes}\n{feedback_section}\n"
         "Write the Markdown draft now."
)
draft = llm_reply
```

**Writes to state:** `draft`

> **Note:** This is the only agent that can be called more than once.
> The review loop routes back here if the reviewer score is below 80.

---

### 6.4 Reviewer Agent

**What it does:** Asks the LLM to score the draft and return structured feedback.
The system prompt enforces a strict `SCORE: / FEEDBACK:` output format so the
response can be parsed reliably.

```python
llm_reply = chat(
    system="You are a strict technical content reviewer. "
           "Review the draft and respond in EXACTLY this format:\n"
           "SCORE: <integer 0-100>\n"
           "FEEDBACK: <one or two sentences of actionable feedback>\n\n"
           "Score above 80 only if the draft is clear, complete, and well-structured.",
    user=f"Draft to review:\n\n{draft}"
)

# Parse the structured response
score_match    = re.search(r"SCORE:\s*(\d+)", llm_reply)
feedback_match = re.search(r"FEEDBACK:\s*(.+)", llm_reply, re.DOTALL)
score        = int(score_match.group(1)) if score_match else 70
score        = max(0, min(100, score))   # clamp to 0–100 range
feedback_text = feedback_match.group(1).strip() if feedback_match else llm_reply.strip()
```

**Writes to state:** `quality_score`, `review_notes`, `iterations`

---

### 6.5 Finalizer Agent

**What it does:** Asks the LLM to polish the draft (fix grammar, improve flow)
for final publication.

```python
llm_reply = chat(
    system="You are a content editor. Polish the draft for final publication. "
           "Fix any grammar, improve flow, and make sure it reads naturally. "
           "Return the full polished Markdown document only.",
    user=f"Draft:\n\n{draft}"
)
    final_draft = llm_reply
```

**Writes to state:** `final_output` (score + notes + polished draft)

---

## 7. Routing Logic (No LLM Involved)

**File:** `src/multi_agent_graph.py` — `reviewer_router()` function

```python
def reviewer_router(state: LearningProjectState) -> str:
    score      = state.get("quality_score", 0)
    iterations = state.get("iterations", 0)

    if score >= 80 or iterations >= 2:
        return "finalizer"   # ← enough quality, or safety stop after 2 loops
    return "writer"          # ← needs improvement, loop back
```

This is pure Python logic — **no LLM call**. The decision is based entirely
on values already written to state by the reviewer agent.

---

## 8. Full Call Chain

```
run_demo.py
  └── run_demo(topic, audience)
        └── build_graph().invoke(initial_state)
              │
              ├── [PARALLEL FAN-OUT from START]
              │     ├── planner_agent(state)          ─┐  run simultaneously
              │     │     └── chat(system="planner...", user="Topic: ...")
              │     │           └── OpenAI API → gpt-4o-mini → returns plan text
              │     │
              │     └── researcher_agent(state)       ─┘
              │           └── chat(system="researcher...", user="Topic: ...")
              │                 └── OpenAI API → gpt-4o-mini → returns bullet points
              │
              ├── [FAN-IN JOIN] Writer waits for both plan + research_notes
              │     └── writer_agent(state)
              │           └── chat(system="writer...", user="Plan + Notes + [feedback]")
              │                 └── OpenAI API → gpt-4o-mini → returns Markdown draft
              │
              ├── reviewer_agent(state)
              │     └── chat(system="reviewer...", user="Draft: ...")
              │           └── OpenAI API → gpt-4o-mini → returns "SCORE: 85\nFEEDBACK: ..."
              │
              ├── reviewer_router(state)  ← NO LLM, pure logic
              │     ├── score >= 80 or iterations >= 2  → go to finalizer
              │     └── else  → loop back to writer (feedback loop, max 2 times)
              │
              └── finalizer_agent(state)
                    └── chat(system="editor...", user="Draft: ...")
                          └── OpenAI API → gpt-4o-mini → returns polished Markdown
```

---

## 9. Missing-Key Behavior

```
chat() → _get_client() → OPENAI_API_KEY not found → RuntimeError
```

The workflow stops immediately until the key is configured.

---

## 10. State Object — What Each Agent Reads and Writes

| Agent      | Reads from state                          | Writes to state                              |
|------------|-------------------------------------------|----------------------------------------------|
| Planner    | `topic`, `audience`, `constraints`        | `plan`                                       |
| Researcher | `topic`                                   | `research_notes`                             |
| Writer     | `plan`, `research_notes`, `review_notes`  | `draft`                                      |
| Reviewer   | `draft`, `iterations`                     | `quality_score`, `review_notes`, `iterations`|
| Router     | `quality_score`, `iterations`             | nothing (returns next node name)             |
| Finalizer  | `draft`, `quality_score`, `review_notes`  | `final_output`                               |

---

## 11. Key Design Decisions

| Decision | Reason |
|---|---|
| LLM logic isolated in `llm_client.py` | Easy to swap model or provider without touching agents |
| Planner + Researcher run in parallel | Neither depends on the other; fan-out reduces total latency |
| Writer uses fan-in join | Waits for both `plan` and `research_notes` before drafting |
| Reviewer feedback loop back to Writer | Iterative improvement; writer incorporates reviewer notes on 2nd pass |
| Fail-fast on missing `OPENAI_API_KEY` | Makes runtime behavior explicit and avoids silent non-LLM execution |
| Reviewer enforces `SCORE: / FEEDBACK:` format | Makes parsing reliable without complex output parsing |
| Max 2 review iterations | Prevents infinite loops if LLM keeps scoring low |
| Plain `from llm_client import chat` | No package tricks needed; `run_demo.py` runs from `src/` so the import resolves directly |
