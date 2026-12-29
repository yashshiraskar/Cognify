"""SQLAlchemy 2 ORM models for core user and project tables."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

_DEFAULT_AGENTS_SQL = (
    "ARRAY['planner','research','financial','strategist','devils_advocate','judge','verifier']"
)


class Profile(TimestampMixin, Base):
    """Maps to `public.profiles`. FK to `auth.users(id)` lives in the SQL migration."""

    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint(
            "char_length(display_name) between 1 and 80",
            name="ck_profiles_display_name_len",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class UserSettings(TimestampMixin, Base):
    """Maps to `public.user_settings`."""

    __tablename__ = "user_settings"
    __table_args__ = (
        CheckConstraint(
            "default_depth in ('quick', 'standard', 'deep')",
            name="ck_user_settings_default_depth",
        ),
        CheckConstraint("daily_limit >= 0", name="ck_user_settings_daily_limit"),
    )

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    default_depth: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="standard",
        server_default=text("'standard'"),
    )
    default_agents: Mapped[list[str]] = mapped_column(
        ARRAY(Text),
        nullable=False,
        default=lambda: [
            "planner",
            "research",
            "financial",
            "strategist",
            "devils_advocate",
            "judge",
            "verifier",
        ],
        server_default=text(_DEFAULT_AGENTS_SQL),
    )
    daily_limit: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=10,
        server_default=text("10"),
    )


class Project(TimestampMixin, Base):
    """Maps to `public.projects`."""

    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_projects_id_user_id"),
        CheckConstraint("char_length(name) between 1 and 100", name="ck_projects_name_len"),
        CheckConstraint(
            "context_summary is null or char_length(context_summary) <= 2000",
            name="ck_projects_context_summary_len",
        ),
        Index("idx_projects_user_created", "user_id", desc("created_at")),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    context_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
