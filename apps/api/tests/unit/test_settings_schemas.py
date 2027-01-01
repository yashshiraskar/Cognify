import pytest
from pydantic import ValidationError

from app.schemas.api_settings import (
    CANONICAL_AGENT_KEYS,
    SettingsUpdateRequest,
    canonicalize_agents,
    missing_required_agents,
)


def test_settings_update_trims_display_name() -> None:
    payload = SettingsUpdateRequest(display_name="  Ada Lovelace  ")
    assert payload.display_name == "Ada Lovelace"


@pytest.mark.parametrize(
    "bad_name",
    ["", "   ", None, "a" * 81, 123],
)
def test_settings_update_rejects_invalid_display_name(bad_name: object) -> None:
    with pytest.raises(ValidationError):
        SettingsUpdateRequest.model_validate({"display_name": bad_name})


def test_settings_update_rejects_empty_payload() -> None:
    with pytest.raises(ValidationError):
        SettingsUpdateRequest.model_validate({})


@pytest.mark.parametrize(
    "extra_payload",
    [
        {"daily_limit": 999},
        {"user_id": "00000000-0000-0000-0000-000000000001"},
        {"email": "override@example.com"},
        {"unknown_field": True},
    ],
)
def test_settings_update_forbids_server_owned_and_unknown_fields(
    extra_payload: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        SettingsUpdateRequest.model_validate(extra_payload)


def test_settings_update_rejects_null_depth_and_agents() -> None:
    with pytest.raises(ValidationError):
        SettingsUpdateRequest.model_validate({"default_depth": None})
    with pytest.raises(ValidationError):
        SettingsUpdateRequest.model_validate({"default_agents": None})


def test_settings_update_rejects_invalid_depth() -> None:
    with pytest.raises(ValidationError):
        SettingsUpdateRequest.model_validate({"default_depth": "ultra"})


def test_settings_update_canonicalizes_and_deduplicates_agents() -> None:
    payload = SettingsUpdateRequest.model_validate(
        {
            "default_depth": "quick",
            "default_agents": [
                "verifier",
                "judge",
                "planner",
                "research",
                "strategist",
                "planner",
            ],
        }
    )
    assert payload.default_agents == [
        "planner",
        "research",
        "strategist",
        "judge",
        "verifier",
    ]


def test_settings_update_rejects_unknown_agent_keys() -> None:
    with pytest.raises(ValidationError, match="Unknown agent keys"):
        SettingsUpdateRequest.model_validate(
            {
                "default_agents": [
                    "planner",
                    "research",
                    "strategist",
                    "judge",
                    "verifier",
                    "not_an_agent",
                ]
            }
        )


def test_settings_update_enforces_required_agents_for_standard_and_deep() -> None:
    quick_agents = ["planner", "research", "strategist", "judge", "verifier"]
    for depth in ("standard", "deep"):
        with pytest.raises(ValidationError, match="devils_advocate"):
            SettingsUpdateRequest.model_validate(
                {"default_depth": depth, "default_agents": quick_agents}
            )


def test_settings_update_allows_quick_without_optional_agents() -> None:
    quick_agents = ["planner", "research", "strategist", "judge", "verifier"]
    payload = SettingsUpdateRequest.model_validate(
        {"default_depth": "quick", "default_agents": quick_agents}
    )
    assert payload.default_depth == "quick"
    assert payload.default_agents == quick_agents


def test_settings_update_rejects_missing_core_required_agent() -> None:
    with pytest.raises(ValidationError, match="verifier"):
        SettingsUpdateRequest.model_validate(
            {
                "default_depth": "quick",
                "default_agents": ["planner", "research", "strategist", "judge"],
            }
        )


def test_helpers_canonical_order_and_missing_required() -> None:
    assert canonicalize_agents(["verifier", "planner", "verifier"]) == ["planner", "verifier"]
    assert missing_required_agents("quick", ["planner", "research", "strategist", "judge"]) == [
        "verifier"
    ]
    assert missing_required_agents("standard", list(CANONICAL_AGENT_KEYS)) == []
