from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.core import Profile, UserSettings
from app.db.repositories.analyses import _require_user_id

_UNSET = object()


class SettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_for_user(
        self,
        user_id: UUID | str,
    ) -> tuple[Profile, UserSettings] | None:
        owner_id = _require_user_id(user_id)
        profile_result = await self._session.execute(
            select(Profile).where(Profile.id == owner_id)
        )
        profile = profile_result.scalar_one_or_none()
        if profile is None:
            return None

        settings_result = await self._session.execute(
            select(UserSettings).where(UserSettings.user_id == owner_id)
        )
        settings = settings_result.scalar_one_or_none()
        if settings is None:
            return None

        return profile, settings

    async def update_for_user(
        self,
        profile: Profile,
        settings: UserSettings,
        *,
        display_name: str | object = _UNSET,
        default_depth: str | object = _UNSET,
        default_agents: list[str] | object = _UNSET,
    ) -> tuple[Profile, UserSettings]:
        now = datetime.now(UTC)

        if display_name is not _UNSET:
            profile.display_name = display_name  # type: ignore[assignment]
            profile.updated_at = now

        if default_depth is not _UNSET:
            settings.default_depth = default_depth  # type: ignore[assignment]
            settings.updated_at = now

        if default_agents is not _UNSET:
            settings.default_agents = list(default_agents)  # type: ignore[arg-type]
            settings.updated_at = now

        await self._session.flush()
        return profile, settings
