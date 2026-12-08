"""MalUnmatchedName ORM model: a MAL credit name no studio or person matched."""

import uuid

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.database import Base, get_taipei_now


class MalUnmatchedName(Base):
    """
    One studio (Anime, Anime Movie) or author / illustrator (Manga, Book) a
    MAL fetch named that matched no studio or person, or several by name -
    held for the Control Center's MAL names not matched review instead of
    being created (credits.fill_mal_credits).

    `kind` is "none" (nothing matched) or "several" (several rows answer to
    the name; `candidate_ids` holds their system_ids). `mal_name` is MAL's
    spelling as MAL writes it ("Oda, Eiichiro" for a person). `role` is the
    credit role the name was fetched for; the studio or person side is the
    role's target (credit_roles.CREDIT_ROLES).

    The row goes when the review links or creates the studio or person, or
    when a later fetch of the media entry finds it. Per-machine state, like
    external_api_usage: it is not a sheet tab, so Backup and Pull never
    carry it, and the next Fill holds the names again.
    """

    __tablename__ = "mal_unmatched_name"
    __table_args__ = (
        CheckConstraint("kind IN ('none', 'several')", name="ck_mal_unmatched_name_kind"),
        UniqueConstraint("media_id", "role", "mal_name", name="uq_mal_unmatched_name"),
    )

    system_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    media_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    mal_id = Column(Integer, nullable=True)
    mal_name = Column(String, nullable=False)
    mal_link = Column(String, nullable=True)
    candidate_ids = Column(JSONB, nullable=True)
    created_at = Column(DateTime, default=get_taipei_now, nullable=False)
