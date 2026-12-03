"""System-support ORM models (options, config, logs, users)."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base, get_taipei_now


class SystemOption(Base):
    """
    One value in an open vocabulary - Tier 2 of the options design.

    Only values no code branches on live here. Anything the business logic
    compares against (airing status, watching status, my rating) is a Python
    constant in app/utils/constants.py instead, served read-only by
    app/routers/constants.py, so it cannot be renamed out from under the logic.
    """

    __tablename__ = "system_option"

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    category = Column(String, nullable=False, index=True)
    value = Column(String, nullable=False)
    sort_order = Column(Integer, nullable=False, default=0, server_default="0")
    remark = Column(Text, nullable=True)
    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    # One value per category, ignoring case and surrounding spaces: "Netflix"
    # and " netflix" are one value, as uq_system_option_alias_normalised
    # treats an alias.
    __table_args__ = (
        Index(
            "uq_system_option_value_normalised",
            category,
            func.lower(func.btrim(value)),
            unique=True,
        ),
    )

    scopes = relationship(
        "SystemOptionScope",
        back_populates="option",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    usages = relationship(
        "SystemOptionUsage",
        back_populates="option",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    aliases = relationship(
        "SystemOptionAlias",
        back_populates="option",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @classmethod
    def value_matches(cls, value: str):
        """The filter clause for "this row's value names `value`", compared
        as uq_system_option_value_normalised compares it."""
        return func.lower(func.btrim(cls.value)) == func.lower(func.btrim(value))


class SystemOptionScope(Base):
    """
    Which media types a vocabulary value is offered in.

    Replaces the old habit of duplicating a category per consumer - "TV Show
    Official Source" plus "Cartoon Official Source" for one vocabulary. A value
    with no scope rows is offered everywhere.
    """

    __tablename__ = "system_option_scope"
    __table_args__ = (
        UniqueConstraint("option_id", "scope", name="uq_system_option_scope"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    option_id = Column(
        UUID(as_uuid=True),
        ForeignKey("system_option.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # One of MEDIA_TYPE_KEYS (hyphenated) from app/utils/media_resolver.py.
    scope = Column(String, nullable=False)

    option = relationship("SystemOption", back_populates="scopes")


class SystemOptionUsage(Base):
    """
    Which roles a vocabulary value may be used in.

    Parallel to SystemOptionScope, which answers "in which media types". This
    answers "for what". The Platform category serves both the access rows on a
    media entry and the origin tag fields, and some values belong to only one:
    Fox and ABC are places a show first aired, never places to go and watch it.

    A value with no usage rows serves every usage.
    """

    __tablename__ = "system_option_usage"
    __table_args__ = (
        UniqueConstraint("option_id", "usage", name="uq_system_option_usage"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    option_id = Column(
        UUID(as_uuid=True),
        ForeignKey("system_option.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # One of app.utils.source_fields.OPTION_USAGES.
    usage = Column(String, nullable=False)

    option = relationship("SystemOption", back_populates="usages")


class SystemOptionAlias(Base):
    """
    What an external source calls a vocabulary value - or that it calls
    something this vocabulary deliberately does not take.

    The third sibling of SystemOptionScope ("in which media types") and
    SystemOptionUsage ("for what"): this answers "what does IGDB call it".
    Values are stored in Chinese; an external API's English is a wire format,
    resolved through here on the way in (app/services/domain/aliases.py).

    A row with an option is a MAPPED alias: the source's value resolves to
    that option. A row with NO option is a BLOCK: the value resolves to
    nothing, on purpose, and is not pending review. Either kind may be
    limited to some media types through its `types` rows; a row with none
    covers every type. A value may be blocked on one type and mapped on
    another, never both on one type (validated where aliases are written).

    Unlike scopes and usages, absence is NOT permissive. A value with no scope
    rows is offered everywhere; a source value with no alias row simply cannot
    be resolved and waits as pending on the Alias Review page.

    Values are compared ignoring case and surrounding spaces: IGDB's
    "  Action " and a stored "action" are one alias. The unique indexes and
    the lookup index are all on lower(btrim(value)), and every lookup goes
    through value_matches() so that it can use them. One mapped row per
    (option, source, value); one block per (source, value), whose types are
    its `types` rows.
    """

    __tablename__ = "system_option_alias"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # NULL is a block: the value maps to nothing for the row's types.
    option_id = Column(
        UUID(as_uuid=True),
        ForeignKey("system_option.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # One of app.utils.source_fields.ALIAS_SOURCES.
    source = Column(String, nullable=False)
    value = Column(String, nullable=False)

    option = relationship("SystemOption", back_populates="aliases")
    types = relationship(
        "SystemOptionAliasType",
        back_populates="alias",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="SystemOptionAliasType.media_type",
    )

    __table_args__ = (
        Index(
            "uq_system_option_alias_normalised",
            option_id,
            source,
            func.lower(func.btrim(value)),
            unique=True,
        ),
        # option_id NULL never collides in the index above (NULLs are
        # distinct), so the one-block-per-value rule needs its own.
        Index(
            "uq_system_option_alias_blocked",
            source,
            func.lower(func.btrim(value)),
            unique=True,
            postgresql_where=text("option_id IS NULL"),
        ),
        Index(
            "ix_system_option_alias_lookup",
            source,
            func.lower(func.btrim(value)),
        ),
    )

    @property
    def media_types(self) -> list[str]:
        """The types this row covers; empty means every type."""
        return [t.media_type for t in self.types]

    @property
    def blocked(self) -> bool:
        return self.option_id is None

    def covers(self, media_type: str) -> bool:
        """Whether this row applies to an entry of `media_type`."""
        types = self.media_types
        return not types or media_type in types

    @classmethod
    def value_matches(cls, value: str):
        """The filter clause for "this row's value names `value`"."""
        return func.lower(func.btrim(cls.value)) == func.lower(func.btrim(value))


class SystemOptionAliasType(Base):
    """
    One media type an alias row is limited to.

    Mirrors SystemOptionScope: an alias with no rows here covers every type.
    Limiting is how one source value lands in different categories on
    different types - 奇幻 in Genre Main on most types, in Genre Sub on one -
    without any per-type routing of fields: two options, two aliases, each
    limited to its types.
    """

    __tablename__ = "system_option_alias_type"
    __table_args__ = (
        UniqueConstraint(
            "alias_id", "media_type", name="uq_system_option_alias_type"
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    alias_id = Column(
        Integer,
        ForeignKey("system_option_alias.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # One of MEDIA_TYPE_KEYS (hyphenated).
    media_type = Column(String, nullable=False)

    alias = relationship("SystemOptionAlias", back_populates="types")


class SourceValue(Base):
    """
    One genre, theme, mode or platform an external source returned for one
    entry.

    Written by every fetch of a non-gated entry (record_source_values in
    app/services/domain/aliases.py), whether or not the value resolves: a
    value no alias resolves is what "pending" means, and the Alias Review
    page is a view over these rows. A later fetch bumps last_seen_at; a value
    the source stops returning is kept. Once none of a media entry's values is
    pending, Fill deletes them all (clear_settled_source_values).

    `value` is stored trimmed, as the source spelled it; the unique index
    compares it ignoring case, as the alias table does.
    """

    __tablename__ = "source_value"

    id = Column(Integer, primary_key=True, autoincrement=True)
    media_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Hyphenated, the entry's own type.
    media_type = Column(String, nullable=False)
    # One of app.utils.source_fields.ALIAS_SOURCES.
    source = Column(String, nullable=False)
    # One of app.utils.source_fields.SOURCE_VALUE_KINDS.
    kind = Column(String, nullable=False)
    value = Column(String, nullable=False)
    first_seen_at = Column(DateTime, nullable=False, default=get_taipei_now)
    last_seen_at = Column(DateTime, nullable=False, default=get_taipei_now)

    __table_args__ = (
        Index(
            "uq_source_value_normalised",
            media_id,
            source,
            kind,
            func.lower(func.btrim(value)),
            unique=True,
        ),
        Index(
            "ix_source_value_lookup",
            source,
            func.lower(func.btrim(value)),
        ),
    )

    @classmethod
    def value_matches(cls, value: str):
        """The filter clause for "this row's value names `value`"."""
        return func.lower(func.btrim(cls.value)) == func.lower(func.btrim(value))


class SystemConfigs(Base):
    """Stores persistent global application settings as key-value pairs."""

    __tablename__ = "system_configs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    config_key = Column(String, unique=True, nullable=False, index=True)
    config_value = Column(String, nullable=False)


class Seasonal(Base):
    """
    One user's view of one airing season: their rating and their four counts.

    The counters are aggregates over THAT USER's list rows (see
    app/services/domain/seasonal.py) and my_rating is their own; both were
    global before Step 3 only because the database held one person. The
    primary key is therefore the pair, and a deleted user takes their seasons
    with them.
    """

    __tablename__ = "seasonal"

    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_seasonal_user"),
        primary_key=True,
    )
    # No longer unique on its own: two users hold "WIN 2026" independently.
    seasonal = Column(String, primary_key=True, index=True)
    my_rating = Column(String, nullable=True)
    entry_planned = Column(Integer, nullable=False, default=0)
    entry_completed = Column(Integer, nullable=False, default=0)
    entry_watching = Column(Integer, nullable=False, default=0)
    entry_dropped = Column(Integer, nullable=False, default=0)


class Role(Base):
    """
    A named bundle of permissions - Tier 1 of the authorization design.

    The permissions themselves are Python constants (app/services/rbac), for
    the same reason SystemOption gives above: a permission names a column, a
    media type or a field group, so a stored name with no code behind it would
    be inert. Only the grants that bind a permission to a role are data.

    No role is root: every role, `admin` included, holds exactly its grant
    rows (permissions.locked_permissions fixes the admin's whole row).
    """

    __tablename__ = "role"

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        # Declared as well as the Python default so a raw INSERT gets an id
        # too; every installed database has had this since the migrations.
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    name = Column(String, nullable=False, unique=True, index=True)
    label = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    # The five roles are fixed (permissions.ROLE_NAMES) and read by name, so
    # none can be created, renamed or deleted through the API.
    sort_order = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    permissions = relationship(
        "RolePermission",
        back_populates="role",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class RolePermission(Base):
    """
    One permission granted to one role.

    `permission` is a plain string validated against the computed catalog on
    write, the same contract media_tag.field has against TAG_FIELD_KEYS. A
    grant naming nothing is rejected rather than silently stored.
    """

    __tablename__ = "role_permission"
    __table_args__ = (
        UniqueConstraint("role_id", "permission", name="uq_role_permission"),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    role_id = Column(
        UUID(as_uuid=True),
        ForeignKey("role.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    permission = Column(String, nullable=False)
    created_at = Column(DateTime, default=get_taipei_now)

    role = relationship("Role", back_populates="permissions")


# seed_modes.MODE_ORDER as SQL, for users' mode constraints below.
MODE_KEYS_SQL = "('safe', 'normal', 'borderline', 'unrestricted')"
MODE_ARRAY_SQL = "ARRAY['safe', 'normal', 'borderline', 'unrestricted']::varchar[]"


# An account's lifecycle. `pending` is a registration awaiting the admin's
# approval; `disabled` is an account the admin has switched off, reversibly.
# Only `active` can sign in or hold a session - resolve_viewer reads anything
# else as the guest, and login answers 403 after a correct password.
USER_STATUS_PENDING = "pending"
USER_STATUS_ACTIVE = "active"
USER_STATUS_DISABLED = "disabled"
USER_STATUSES: tuple[str, ...] = (
    USER_STATUS_PENDING,
    USER_STATUS_ACTIVE,
    USER_STATUS_DISABLED,
)


# The per-account feature switches, by name, and the `users` column holding
# each. services/rbac/features.py is what they mean; this is where they are
# stored, and the one list the Users tab parser reads.
USER_FEATURE_NAMES: tuple[str, ...] = (
    "quotes_memes",
    "favourites",
    "music_status",
    "mod_status",
)
USER_FEATURE_COLUMNS: tuple[str, ...] = tuple(
    f"feature_{name}" for name in USER_FEATURE_NAMES
)


class User(Base):
    """Administrative user accounts for access control."""

    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    username = Column(String, nullable=False, unique=True, index=True)
    hashed_password = Column(String, nullable=False)
    # `role` is not a column any more. It is mapped back on as a read-only
    # column_property over role.name at the bottom of app/models/__init__.py,
    # because auth.py returns it on login and mints it as a JWT claim.
    role_id = Column(
        UUID(as_uuid=True),
        ForeignKey("role.system_id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # Whose rows a restore or the Calculate pipeline files under. NOT a
    # permission and not on any request path - see
    # services/domain/user_list.py::installation_owner_id for what it answers
    # and what it deliberately does not. It lives here, as data, so that
    # moving the collection to another account is a row edit rather than a
    # commit, and so that the answer travels between the two machines on the
    # Sheets Users tab. `ix_one_installation_owner` is partial, so at most one
    # account holds it and any number hold false.
    is_installation_owner = Column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # USER_STATUSES above. Travels on the Sheets Users tab for active and
    # disabled, so a Pull does not re-activate an account disabled elsewhere.
    status = Column(
        String,
        nullable=False,
        default=USER_STATUS_ACTIVE,
        server_default=USER_STATUS_ACTIVE,
    )
    # The revocation counter. A login token carries it as the `sv` claim, and
    # a token whose `sv` differs resolves as the guest - so incrementing it
    # (app/services/domain/accounts.py::revoke_sessions) ends every session
    # the account holds. Never travels on Sheets: it is this machine's count.
    session_version = Column(Integer, nullable=False, default=0, server_default="0")
    # How many OPEN requests this account may hold at once; NULL is no limit.
    # Set to the role's default when the account is created or changes role
    # (services/domain/requests.py::default_request_limit), and adjustable on
    # the Users page. Never enforced for the super role, whatever is stored.
    open_request_limit = Column(Integer, nullable=True)
    # The widest access mode this account may use, and the one a login lands
    # in - both mode KEYS, ranked by seed_modes.MODE_ORDER. Keys rather than
    # access_mode ids: the order is defined on keys in code, the four keys are
    # fixed, and a key survives a Pull where a per-database uuid does not.
    # Both NULL is no mode at all: the account resolves the empty object set.
    # Written through services/rbac/modes.py::set_mode_ceiling; the three
    # constraints below are what keep a hand edit or a Pull honest.
    mode_ceiling = Column(
        String, nullable=True, default="normal", server_default="normal"
    )
    mode_default = Column(
        String, nullable=True, default="normal", server_default="normal"
    )
    # Per-account feature switches (services/rbac/features.py). Only a `user`
    # or `super` account may hold one - PATCH /api/users/{id} refuses the
    # rest with 409. Columns rather than a table so they travel on the Sheets
    # Users tab beside the mode pair and the request limit. What each one
    # gates is in features.py's docstring.
    feature_quotes_memes = Column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    feature_favourites = Column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    feature_music_status = Column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    feature_mod_status = Column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'active', 'disabled')", name="ck_users_status"
        ),
        CheckConstraint(
            "open_request_limit IS NULL OR open_request_limit >= 0",
            name="ck_users_open_request_limit_non_negative",
        ),
        # The SQL spelling of MODE_ORDER. The database cannot call mode_rank,
        # so the order is written out here; test_access_mode_models.py fails
        # if the two disagree.
        CheckConstraint(
            f"(mode_ceiling IS NULL OR mode_ceiling IN {MODE_KEYS_SQL}) AND "
            f"(mode_default IS NULL OR mode_default IN {MODE_KEYS_SQL})",
            name="ck_users_mode_keys",
        ),
        CheckConstraint(
            "(mode_ceiling IS NULL) = (mode_default IS NULL)",
            name="ck_users_mode_pair",
        ),
        CheckConstraint(
            f"array_position({MODE_ARRAY_SQL}, mode_default) <= "
            f"array_position({MODE_ARRAY_SQL}, mode_ceiling)",
            name="ck_users_mode_default_within_ceiling",
        ),
        # Usernames are unique WITHOUT regard to case, so `Kai` and `kai`
        # cannot both exist and the lowercased name login looks up is one row.
        Index("uq_users_username_lower", func.lower(username), unique=True),
        Index(
            "ix_one_installation_owner",
            # The indexed expression is a constant, not the column: this is a
            # SITE singleton rather than one-per-something, so there is no
            # column to key it on. A partial unique index over `(true)` is how
            # PostgreSQL says "at most one row in the whole table".
            text("(true)"),
            unique=True,
            postgresql_where=text("is_installation_owner"),
        ),
    )

    role_ref = relationship("Role", lazy="joined")


class DataControlLog(Base):
    """
    Audit log tracking the outcome of sync and maintenance pipelines.

    A batch run (Fill All, Replace All, Pull All) writes one row for the run
    and one row per operation it ran; each operation row names the run's row
    in `parent_id`. The log lists the runs and opens each one's operations in
    its Details popup. Deleting a run deletes its operations with it.

    `status` is Success, Partial (some entries failed, some did not; the
    failed ones are counted in `rows_failed` and named in `details_json`),
    Failed or Aborted.
    """

    __tablename__ = "data_control_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    parent_id = Column(
        Integer,
        ForeignKey("data_control_logs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    action_main = Column(String, nullable=False)
    action_specific = Column(String, nullable=False)
    type = Column(String, nullable=False)
    status = Column(String, nullable=False)
    rows_added = Column(Integer, default=0)
    rows_updated = Column(Integer, default=0)
    rows_deleted = Column(Integer, default=0)
    # Entries the operation could not process; their names ride in
    # details_json under "failed". Some failed and some did not: Partial.
    rows_failed = Column(Integer, default=0, server_default="0")
    error_message = Column(Text, nullable=True)
    details_json = Column(Text, nullable=True)
    # When the operation began; `timestamp` is when it ended and was logged.
    started_at = Column(DateTime, nullable=True)
    timestamp = Column(DateTime, default=get_taipei_now)


class DeletedRecord(Base):
    """Tombstone log capturing metadata of entries removed from the database."""

    __tablename__ = "deleted_record"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    type = Column(String, nullable=False)
    franchise_type = Column(String, nullable=True)
    franchise_cn = Column(String, nullable=True)
    series_cn = Column(String, nullable=True)
    category = Column(String, nullable=True)
    name_cn = Column(String, nullable=True)
    name_en = Column(String, nullable=True)

    timestamp = Column(DateTime, default=get_taipei_now)
