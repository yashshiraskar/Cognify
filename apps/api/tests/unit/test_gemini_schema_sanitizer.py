"""Offline tests for the Gemini structured-output schema sanitizer."""

import asyncio
import json
from datetime import date
from typing import Any

import pytest
from google.genai import errors as genai_errors
from google.genai import models as genai_models
from pydantic import BaseModel, ValidationError

from app.llm.base import LLMError, LLMRequest
from app.llm.budget import BudgetManager
from app.llm.executor import execute_structured_call
from app.llm.gemini import (
    STRIPPED_SCHEMA_KEYWORDS,
    GeminiProvider,
    build_gemini_response_schema,
    build_generation_config,
)
from app.schemas.analysis import PlanOutput
from app.schemas.evidence import Claim, Objection, ResearchOutput
from app.schemas.report import (
    BaselineOutput,
    DevilsAdvocateOutput,
    FinancialLLMOutput,
    FinancialScenarioInput,
    JudgeOutput,
    RevisionOutput,
    StrategistOutput,
)

ALL_SCHEMAS: tuple[type[BaseModel], ...] = (
    PlanOutput,
    ResearchOutput,
    FinancialLLMOutput,
    StrategistOutput,
    DevilsAdvocateOutput,
    RevisionOutput,
    JudgeOutput,
    BaselineOutput,
)


def _find_forbidden_keys(node: Any, path: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            loc = f"{path}.{key}" if path else key
            if key in STRIPPED_SCHEMA_KEYWORDS or key in ("$defs", "$ref"):
                hits.append(loc)
            if key == "properties" and isinstance(value, dict):
                # Do not mistake model field names (e.g., `title`) for schema keywords.
                for prop_name, prop_schema in value.items():
                    hits.extend(_find_forbidden_keys(prop_schema, f"{loc}.{prop_name}"))
            else:
                hits.extend(_find_forbidden_keys(value, loc))
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            hits.extend(_find_forbidden_keys(item, f"{path}[{idx}]"))
    return hits


def _collect_keys(node: Any, target: str) -> list[Any]:
    values: list[Any] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key == target:
                values.append(value)
            values.extend(_collect_keys(value, target))
    elif isinstance(node, list):
        for item in node:
            values.extend(_collect_keys(item, target))
    return values


@pytest.mark.parametrize("schema", ALL_SCHEMAS, ids=lambda s: s.__name__)
def test_sanitizer_removes_all_fsm_heavy_keywords_and_preserves_structure(
    schema: type[BaseModel],
) -> None:
    original_json_schema = json.dumps(schema.model_json_schema(), sort_keys=True)
    sanitized = build_gemini_response_schema(schema)

    # All 12 specified keywords removed recursively
    assert _find_forbidden_keys(sanitized) == []

    # Structural fields preserved
    assert sanitized["type"] == "object"
    assert isinstance(sanitized["properties"], dict)
    assert set(sanitized["properties"].keys()) == set(schema.model_fields.keys())
    if "required" in sanitized:
        assert isinstance(sanitized["required"], list)

    # Serializes cleanly through SDK 3.12.0 MLDev wire transformer with NO re-injected keys
    req = LLMRequest(
        system_instruction="sys",
        prompt="prompt",
        model="gemini-3.8-flash",
        max_output_tokens=2048,
    )
    cfg = build_generation_config(req, schema)
    mldev = genai_models._GenerateContentConfig_to_mldev(None, cfg)
    wire = mldev["responseJsonSchema"]
    assert _find_forbidden_keys(wire) == []
    assert set(wire["properties"].keys()) == set(schema.model_fields.keys())

    # Original Pydantic JSON Schema remains completely unchanged
    assert json.dumps(schema.model_json_schema(), sort_keys=True) == original_json_schema


def test_sanitizer_preserves_enums_nested_arrays_and_nullable_fields() -> None:
    judge = build_gemini_response_schema(JudgeOutput)
    assert judge["properties"]["recommended_option_id"]["nullable"] is True
    assert judge["properties"]["options"]["type"] == "array"
    assert judge["properties"]["options"]["items"]["type"] == "object"
    # Real model field named `title` MUST be preserved!
    assert "title" in judge["properties"]["options"]["items"]["properties"]
    assert "pros" in judge["properties"]["options"]["items"]["properties"]
    assert "title" in judge["properties"]["risks_and_opportunities"]["items"]["properties"]

    claim_type_enum = judge["properties"]["claims"]["items"]["properties"]["claim_type"]["enum"]
    assert claim_type_enum == ["source-cited", "assumption", "estimate", "opinion"]

    severity_enums = _collect_keys(build_gemini_response_schema(DevilsAdvocateOutput), "enum")
    assert ["low", "medium", "high"] in severity_enums

    # Non-null multi-branch union / anyOf structure preserved cleanly.
    class UnionModel(BaseModel):
        value: str | int

    sanitized_union = build_gemini_response_schema(UnionModel)
    assert "anyOf" in sanitized_union["properties"]["value"]
    assert len(sanitized_union["properties"]["value"]["anyOf"]) == 2


def test_pydantic_validation_remains_strict_after_sanitization() -> None:
    # Enum / literal restrictions intact
    with pytest.raises(ValidationError):
        Claim(id="C1", text="Bad claim type.", claim_type="verified", source_ids=["S1"])
    with pytest.raises(ValidationError):
        Objection(id="O1", target_claim_id="C1", argument="Bad sev", severity="critical")
    # Numeric bounds intact
    with pytest.raises(ValidationError):
        FinancialScenarioInput(
            name="Neg",
            cash_on_hand_usd=-1,
            monthly_revenue_usd=0,
            monthly_expenses_usd=100,
        )
    # Array min_length intact
    with pytest.raises(ValidationError):
        StrategistOutput(summary="Too few options.", options=[])
    # String min_length intact
    with pytest.raises(ValidationError):
        BaselineOutput(
            summary="short",
            recommendation="Valid recommendation text.",
            rationale="Valid rationale text.",
            options=[
                {"id": "a", "title": "Opt A", "summary": "First option"},
                {"id": "b", "title": "Opt B", "summary": "Second option"},
            ],
            would_change_if=["New facts"],
            limitations=["Synthetic only"],
        )


def test_http_400_remains_non_retryable_and_releases_reservation() -> None:
    calls = 0

    class FakeModels:
        async def generate_content(self, *, model, contents, config):
            nonlocal calls
            calls += 1
            raise genai_errors.APIError(
                400,
                {
                    "error": {
                        "code": 400,
                        "message": "INVALID_ARGUMENT",
                        "status": "INVALID_ARGUMENT",
                    }
                },
            )

    class FakeAio:
        models = FakeModels()

    class FakeClient:
        aio = FakeAio()

    provider = GeminiProvider(api_key="dummy-key", client=FakeClient())  # type: ignore[arg-type]
    budget = BudgetManager(cap_usd=0.50, as_of=date(2026, 12, 28))

    async def run() -> None:
        with pytest.raises(LLMError) as exc_info:
            await execute_structured_call(
                provider=provider,
                budget=budget,
                agent_key="baseline",
                prompt_version="baseline_v1",
                model="gemini-3.8-flash",
                system_instruction="sys",
                prompt="prompt",
                schema=BaselineOutput,
                max_output_tokens=4096,
                backoff_base_seconds=0.001,
            )
        assert exc_info.value.retryable is False
        assert exc_info.value.code == "gemini_400"
        assert calls == 1  # Zero transient retries
        summary = await budget.summary()
        assert summary.active_reserved_usd == 0.0
        assert summary.spent_usd == 0.0

    asyncio.run(run())
