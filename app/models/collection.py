"""Collection ORM model — the optional umbrella tier above Franchise."""

import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Sequence,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base, get_taipei_now
from app.models.base import NameFallbackMixin


class Collection(Base, NameFallbackMixin):
    """
    Optional umbrella tier above Franchise. Groups several distinct franchises
    that share an IP or creator (e.g. "Marvel" over MCU / X-Men / Spider-Man,
    "Type-Moon" over Fate/stay night / Tsukihime / Kara no Kyoukai).

    Deliberately inert: no derivation, no duplicate detection, no stats.
    Media entries never reference a Collection directly - they reach it only
    through Franchise.collection_id.
    """

    __tablename__ = "collection"
    __table_args__ = (
        UniqueConstraint(
            "public_id",
            name="uq_collection_public_id",
            # Deferred so a Pull can permute public_id across rows inside
            # one transaction: the sheet can hand row A an id row B still
            # holds until the restore reaches B. Only the end state has to
            # be unique, and it is still checked, at COMMIT.
            deferrable=True,
            initially="DEFERRED",
        ),
    )
    _name_fields = [
        "collection_name_en",
        "collection_name_cn",
        "collection_name_roman",
        "collection_name_jp",
        "collection_name_alt",
    ]

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    # Short, stable, per-table id shown in SPA URLs; system_id remains the
    # join key and never leaves the API.
    public_id = Column(
        Integer,
        Sequence("collection_public_id_seq"),
        # server_default as well as the Sequence: the sequence lets
        # SQLAlchemy fill this in, the DEFAULT lets a raw INSERT do it too.
        server_default=text("nextval('collection_public_id_seq'::regclass)"),
        nullable=False,
    )
    collection_name_en = Column(String, nullable=True)
    collection_name_cn = Column(String, nullable=True)
    collection_name_roman = Column(String, nullable=True)
    collection_name_jp = Column(String, nullable=True)
    collection_name_alt = Column(String, nullable=True)

    # Cover is chosen by pointing at one member Franchise; the actual image is
    # then resolved through that franchise's existing cover logic.
    # use_alter breaks the collection <-> franchise FK cycle so that
    # Base.metadata.create_all()/drop_all() can order the DDL.
    cover_franchise_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "franchise.system_id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_collection_cover_franchise_id",
        ),
        nullable=True,
    )
    # Umbrellas like 迪士尼 group unrelated standalone works, where a
    # built-in release order across the members would be meaningless.
    no_built_in_orders = Column(Boolean, default=False, nullable=True)
    # Single-Entry Groups: when this collection holds exactly one franchise,
    # the id of the one that was reviewed and kept. The collection is listed
    # again as soon as its lone franchise is any other id. A plain
    # franchise.system_id with no FK, like franchise.alone_reviewed_media_id:
    # a stale id simply matches nothing.
    alone_reviewed_franchise_id = Column(UUID(as_uuid=True), nullable=True)

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    # Relationships
    # Two FKs join collection and franchise, so foreign_keys is required on both
    # sides for SQLAlchemy to pick the right one.
    franchises = relationship(
        "Franchise",
        back_populates="collection",
        foreign_keys="[Franchise.collection_id]",
    )
    cover_franchise = relationship("Franchise", foreign_keys=[cover_franchise_id])
