from __future__ import annotations

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from llm_client import chat


class LearningProjectState(TypedDict, total=False):
    topic: str
    audience: str
    constraints: str
    plan: str
    research_notes: str
    draft: str
    review_notes: str
    quality_score: int
    iterations: int
    final_output: str


def planner_agent(state: LearningProjectState) -> LearningProjectState:
    topic = state["topic"]
    audience = state.get("audience", "beginners")
    constraints = state.get("constraints", "simple and practical")

    llm_reply = chat(
        system=(
            "You are a project planner for technical learning content. "
            "Given a topic, audience, and constraints, produce a clear numbered "
            "section plan (5 sections) that a writer can follow. Be concise."
        ),
        user=(
            f"Topic: {topic}\n"
            f"Audience: {audience}\n"
            f"Constraints: {constraints}\n\n"
            "Return only the section plan."
        ),
    )
    return {"plan": llm_reply}


def researcher_agent(state: LearningProjectState) -> LearningProjectState:
    topic = state["topic"]

    llm_reply = chat(
        system=(
            "You are a research assistant for technical learning content. "
            "Given a topic, return 4–6 concise bullet-point key points a writer "
            "should include. Focus on clarity for beginners."
        ),
        user=f"Topic: {topic}\n\nReturn only the bullet points.",
    )
    return {"research_notes": llm_reply}


def writer_agent(state: LearningProjectState) -> LearningProjectState:
    plan = state.get("plan", "")
    notes = state.get("research_notes", "")
    previous_feedback = state.get("review_notes", "")

    feedback_section = ""
    if previous_feedback and previous_feedback != "Looks good. Ready to finalize.":
        feedback_section = f"\nPrevious reviewer feedback to address:\n{previous_feedback}\n"

    llm_reply = chat(
        system=(
            "You are a technical writer creating beginner-friendly learning content. "
            "Write a clear Markdown draft using the plan and research notes provided. "
            "Include: a project-purpose section, main content, and a brief explanation "
            "of why the project is easy to understand. "
            "If reviewer feedback is included, address it in the new draft."
        ),
        user=(
            f"Plan:\n{plan}\n\n"
            f"Research notes:\n{notes}\n"
            f"{feedback_section}\n"
            "Write the Markdown draft now."
        ),
    )
    return {"draft": llm_reply}


def reviewer_agent(state: LearningProjectState) -> LearningProjectState:
    draft = state.get("draft", "")
    iteration_count = state.get("iterations", 0) + 1

    llm_reply = chat(
        system=(
            "You are a strict technical content reviewer. "
            "Review the draft and respond in EXACTLY this format:\n"
            "SCORE: <integer 0-100>\n"
            "FEEDBACK: <one or two sentences of actionable feedback>\n\n"
            "Score above 80 only if the draft is clear, complete, and well-structured."
        ),
        user=f"Draft to review:\n\n{draft}",
    )

    score_match = re.search(r"SCORE:\s*(\d+)", llm_reply)
    feedback_match = re.search(r"FEEDBACK:\s*(.+)", llm_reply, re.DOTALL)
    score = int(score_match.group(1)) if score_match else 70
    score = max(0, min(100, score))
    feedback_text = feedback_match.group(1).strip() if feedback_match else llm_reply.strip()

    return {
        "quality_score": score,
        "review_notes": feedback_text,
        "iterations": iteration_count,
    }


def finalizer_agent(state: LearningProjectState) -> LearningProjectState:
    draft = state.get("draft", "")
    score = state.get("quality_score", 0)
    notes = state.get("review_notes", "")

    llm_reply = chat(
        system=(
            "You are a content editor. Polish the draft for final publication. "
            "Fix any grammar, improve flow, and make sure it reads naturally. "
            "Return the full polished Markdown document only."
        ),
        user=f"Draft:\n\n{draft}",
    )

    final_output = (
        f"Final quality score: {score}\n"
        f"Review notes: {notes}\n\n"
        f"{llm_reply}"
    )
    return {"final_output": final_output}


def reviewer_router(state: LearningProjectState) -> str:
    score = state.get("quality_score", 0)
    iterations = state.get("iterations", 0)

    if score >= 80 or iterations >= 2:
        return "finalizer"
    return "writer"


def build_graph():
    graph = StateGraph(LearningProjectState)

    graph.add_node("planner", planner_agent)
    graph.add_node("researcher", researcher_agent)
    graph.add_node("writer", writer_agent)
    graph.add_node("reviewer", reviewer_agent)
    graph.add_node("finalizer", finalizer_agent)

    graph.add_edge(START, "planner")
    graph.add_edge(START, "researcher")
    graph.add_edge("planner", "writer")
    graph.add_edge("researcher", "writer")
    graph.add_edge("writer", "reviewer")

    graph.add_conditional_edges(
        "reviewer",
        reviewer_router,
        {
            "writer": "writer",
            "finalizer": "finalizer",
        },
    )

    graph.add_edge("finalizer", END)
    return graph.compile()


def run_demo(topic: str, audience: str = "beginners") -> LearningProjectState:
    app = build_graph()
    initial_state: LearningProjectState = {
        "topic": topic,
        "audience": audience,
        "constraints": "simple, easy to explain, GitHub-ready",
        "iterations": 0,
    }
    return app.invoke(initial_state)
