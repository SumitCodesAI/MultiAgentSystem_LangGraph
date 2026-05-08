# Multi-Agent System with LangGraph (Learning Project)

This repository is a simple, beginner-friendly project to learn and showcase a **multi-agent workflow** using **LangGraph**.

## Project

1. **Content Team Pipeline** (Planner -> Researcher -> Writer -> Reviewer)
- Input: topic
- Output: polished learning note/blog draft
- Great for showing role-based collaboration

## LangGraph Basics

LangGraph is a framework to build agent workflows as a graph.

- **State**: shared data passed between all agents
- **Node**: a step/agent function that reads state and returns updates
- **Edge**: fixed transition from one node to another
- **Conditional edge**: dynamic transition based on current state
- **START/END**: special graph entry and exit points

In this project, each agent does one job and updates shared state. The reviewer decides whether to loop for improvement or finalize.

## Design and Architecture

### Architecture diagram

![LangGraph Multi-Agent Architecture](docs/architecture.jpg)

### High-level flow

```mermaid
flowchart TD
    A[START] --> B[Planner Agent\nLLM: build section plan]
    A        --> C[Researcher Agent\nLLM: gather key points]
    B --> D[Writer Agent\nLLM: write Markdown draft]
    C --> D
    D --> E[Reviewer Agent\nLLM: score + feedback]
    E -->|score < 80 and iterations < 2| D
    E -->|score >= 80 or iterations >= 2| F[Finalizer Agent\nLLM: polish final draft]
    F --> G[END]

    style B fill:#dbeafe
    style C fill:#dbeafe
    style D fill:#dbeafe
    style E fill:#fef9c3
    style F fill:#dcfce7
```

> Each blue node calls the LLM. This project is LLM-only and requires a valid OpenAI API key.

### Node responsibilities

| Agent | LLM prompt role | Writes to state |
|---|---|---|
| **Planner** | Given topic + constraints, produce a 5-section plan | `plan` |
| **Researcher** | Return 4–6 bullet-point key facts about the topic | `research_notes` |
| **Writer** | Write a full Markdown draft using plan + notes; address reviewer feedback if present | `draft` |
| **Reviewer** | Score draft 0–100 and return one-line feedback in `SCORE: / FEEDBACK:` format | `quality_score`, `review_notes`, `iterations` |
| **Finalizer** | Polish the draft for final publication | `final_output` |

### State model used in this project

The shared state includes:

- `topic`, `audience`, `constraints`
- `plan`, `research_notes`, `draft`
- `review_notes`, `quality_score`, `iterations`
- `final_output`

### Routing logic

After the reviewer runs:

- If `quality_score >= 80`: finalize
- Else if `iterations >= 2`: finalize (safety stop)
- Else: route back to writer for one more improvement cycle

This is the core multi-agent pattern shown by this project: **generate -> review -> improve -> finalize**.

## Implementation Walkthrough

| File | Purpose |
|---|---|
| `src/multi_agent_graph.py` | All 5 agent functions + graph assembly + routing logic |
| `src/llm_client.py` | LLM helper — OpenAI-only wrapper; raises an error when key is missing |
| `src/run_demo.py` | CLI entry point — parses `--topic` and `--audience`, prints final output |
| `.env.example` | Template for API credentials |
| `docs/LOW_LEVEL_DESIGN.md` | Detailed low-level design — exact LLM call locations, prompts, routing logic |

Execution sequence:

1. `run_demo(...)` loads `.env` and creates initial state.
2. `build_graph()` compiles the LangGraph workflow.
3. **Planner and Researcher run in parallel** (fan-out from START) — each calls LLM independently.
4. **Writer waits for both** to complete (fan-in join) — uses `plan` + `research_notes`, calls LLM → writes `draft`.
5. Reviewer calls LLM → writes `quality_score`, `review_notes`, `iterations`.
6. Router: if score ≥ 80 or iterations ≥ 2 → Finalizer, else → Writer again (feedback loop).
7. Finalizer calls LLM to polish → writes `final_output`.

## Why this is a good GitHub showcase

- Simple enough for beginners to read and explain in interviews
- Each agent has one clear responsibility
- Real LangGraph workflow with conditional routing and a review loop
- Uses real LLM calls in each agent with clean separation of concerns

## Setup

**Requirements:** Python 3.10 or later

```bash
# 1. Clone the repo
git clone https://github.com/<your-username>/MultiAgentSystem_LangGraph.git
cd MultiAgentSystem_LangGraph

# 2. Create and activate a virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

## LLM Configuration (required)

This project is strictly LLM-based. You must provide a valid OpenAI API key.

If no key is found, the app fails fast with:

```text
OPENAI_API_KEY is not set. Add it in your .env file before running the project.
```

Each agent sends a real prompt to OpenAI and returns AI-generated content.  
Quality score is judged by the LLM reviewer.

### Step-by-step: set up your own key

1. Copy the example env file:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

2. Open `.env` and add your OpenAI key:

```
OPENAI_API_KEY=sk-...
```

Get a key at [platform.openai.com/api-keys](https://platform.openai.com/api-keys).

3. Save the file and run the demo — agents will now call OpenAI automatically.

> **Note:** `.env` is listed in `.gitignore` and will never be committed to GitHub.

The LLM client is in `src/llm_client.py`.

## How to run

`run_demo.py` is the only entry point needed. It runs the full multi-agent pipeline and prints the result.

**Default run** (uses a built-in topic, no arguments needed):

```bash
python src/run_demo.py
```

**Custom topic and audience:**

```bash
python src/run_demo.py --topic "Building a simple multi-agent system with LangGraph" --audience "new developers"
```

## Expected output

The script prints:
- Final quality score
- Reviewer feedback
- Final generated project note

Example output shape:

```text
Final quality score: 100
Review notes: Looks good. Ready to finalize.

# Multi-Agent LangGraph Demo
...
```

## Next upgrades (optional)

- [x] Replace deterministic agent text with LLM calls (OpenAI-only)
- [ ] Add memory/checkpointing
- [ ] Expose as a small FastAPI endpoint
