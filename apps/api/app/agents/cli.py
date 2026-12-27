"""Minimal command-line entry point for inspecting Cognify runs in terminal.

Live Gemini calls require explicit LLM_API_KEY and are never invoked by unit tests.
"""

import argparse
import asyncio
import json

from app.agents.runner import run_decision_pipeline
from app.core.config import get_settings
from app.llm.factory import build_provider
from app.schemas.analysis import AnalysisRequest


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a Cognify decision analysis.")
    parser.add_argument("--question", required=True, help="Decision question (20-4,000 chars).")
    parser.add_argument("--category", default="business")
    parser.add_argument("--depth", default="standard", choices=["quick", "standard", "deep"])
    args = parser.parse_args()

    settings = get_settings()
    provider = build_provider(settings)
    request = AnalysisRequest(
        question=args.question,
        category=args.category,
        depth=args.depth,
    )
    result = asyncio.run(run_decision_pipeline(request, provider=provider, settings=settings))
    print(
        json.dumps(
            {
                "report": result.report.model_dump(mode="json"),
                "budget": result.budget_summary.model_dump(mode="json"),
                "execution_log": result.execution_log,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
