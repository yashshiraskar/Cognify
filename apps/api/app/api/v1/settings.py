from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.analyses import get_analysis_session
from app.core.auth import AuthContext, get_current_user
from app.core.errors import ApiError
from app.db.models.core import Profile, UserSettings
from app.db.repositories.settings import _UNSET, SettingsRepository
from app.schemas.api_settings import (
    SettingsResponse,
    SettingsUpdateRequest,
    canonicalize_agents,
    missing_required_agents,
)

router = APIRouter(prefix="/settings", tags=["settings"])


def _to_response(
    auth: AuthContext,
    profile: Profile,
    settings: UserSettings,
) -> SettingsResponse:
    return SettingsResponse(
        user_id=profile.id,
        email=auth.email,
        display_name=profile.display_name,
        default_depth=settings.default_depth,  # type: ignore[arg-type]
        default_agents=canonicalize_agents(list(settings.default_agents)),
        daily_limit=settings.daily_limit,
        created_at=settings.created_at,
        updated_at=max(profile.updated_at, settings.updated_at),
    )


def _not_found() -> ApiError:
    return ApiError(
        status_code=404,
        code="settings_not_found",
        message="User profile or settings could not be found.",
    )


@router.get("", response_model=SettingsResponse)
async def get_settings_endpoint(
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> SettingsResponse:
    loaded = await SettingsRepository(session).get_for_user(auth.user_id)
    if loaded is None:
        raise _not_found()
    profile, settings = loaded
    return _to_response(auth, profile, settings)


@router.patch("", response_model=SettingsResponse)
async def update_settings_endpoint(
    payload: SettingsUpdateRequest,
    auth: AuthContext = Depends(get_current_user),  # noqa: B008
    session: AsyncSession = Depends(get_analysis_session),  # noqa: B008
) -> SettingsResponse:
    repo = SettingsRepository(session)
    loaded = await repo.get_for_user(auth.user_id)
    if loaded is None:
        raise _not_found()

    profile, settings = loaded
    fields = payload.model_fields_set

    next_depth = payload.default_depth if "default_depth" in fields else settings.default_depth
    next_agents = (
        payload.default_agents
        if "default_agents" in fields
        else canonicalize_agents(list(settings.default_agents))
    )
    assert next_depth is not None
    assert next_agents is not None

    if "default_depth" in fields or "default_agents" in fields:
        missing = missing_required_agents(next_depth, next_agents)
        if missing:
            raise ApiError(
                status_code=422,
                code="validation_error",
                message=(
                    f"Missing required agents for depth '{next_depth}': "
                    f"{', '.join(missing)}."
                ),
                fields={
                    "default_agents": (
                        f"Required for {next_depth} depth: {', '.join(missing)}."
                    )
                },
            )

    profile, settings = await repo.update_for_user(
        profile,
        settings,
        display_name=payload.display_name if "display_name" in fields else _UNSET,
        default_depth=payload.default_depth if "default_depth" in fields else _UNSET,
        default_agents=payload.default_agents if "default_agents" in fields else _UNSET,
    )
    return _to_response(auth, profile, settings)
