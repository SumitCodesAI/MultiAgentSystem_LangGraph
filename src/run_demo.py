from __future__ import annotations

import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

import argparse

from multi_agent_graph import run_demo


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a simple multi-agent LangGraph learning project demo."
    )
    parser.add_argument(
        "--topic",
        default="How to build a multi-agent system with LangGraph",
        help="Topic for the project output.",
    )
    parser.add_argument(
        "--audience",
        default="beginners",
        help="Target audience for generated output.",
    )

    args = parser.parse_args()

    result = run_demo(topic=args.topic, audience=args.audience)

    print("=" * 80)
    print("MULTI-AGENT LANGGRAPH OUTPUT")
    print("=" * 80)
    print(result.get("final_output", "No output generated."))


if __name__ == "__main__":
    main()
