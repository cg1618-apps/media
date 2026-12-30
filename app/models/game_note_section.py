"""Game note section ORM model - a note section one game defines for itself."""

import uuid

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.database import Base, get_taipei_now


class GameNoteSection(Base):
    """
    One 專屬系統 Unique Systems section: a title and the fields its rows have.

    The registry (app/utils/note_sections.py) holds the sections every game
    shares; this holds the ones a single game needs. Its rows are ordinary
    `note` rows whose `section` is `custom:<system_id>`
    (app/services/domain/game_note_sections.py), so `note` has no column for
    it. Deleting the game takes the section, and the game's notes with it;
    deleting the section alone deletes its rows in the router.

    `fields` is an ordered list of
    {key, label, type, options, personal, group, removed}. `key` is minted by
    the server and never changes, so a renamed field keeps its values, and a
    removed field stays in the list so its values can come back. Every section
    also has a Name, which is not listed.

    Column order is the Google Sheets column order.
    """

    __tablename__ = "game_note_section"
    __table_args__ = (
        CheckConstraint("btrim(title) <> ''", name="ck_game_note_section_title"),
        Index("ix_game_note_section_game", "game_id"),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    game_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    title = Column(String, nullable=False)
    fields = Column(JSONB, nullable=False, default=list, server_default="[]")
    sort_index = Column(Integer, nullable=False, default=0, server_default="0")

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)
