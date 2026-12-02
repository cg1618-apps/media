"""
Read-only link fields carried on every media entry response.

Twenty-six comma-joined string columns (anime.studio, comic.era, ...) were
migrated into media_credit / media_tag and dropped. The public pages still
render an entry from ONE list or detail response, so the payload keeps
carrying those keys - now derived at read time by
`app.services.domain.credits.attach_link_fields` instead of stored.

Deliberately mixed into the *Response schemas only, never into the Create /
Update bases: naming one of these on a write must still be rejected, because
the only writer is PUT /api/credits/{media_type}/{entry_id}.

The attribute names are the LEGACY column names, not the credit-role keys
(anime's composer credit is served as `music`, comic's comic_era tag as
`era`). `credit_roles.sheet_column_for` owns that mapping and is the single
source of it; tests/unit/test_link_fields_schema.py asserts these classes stay
in step with it, so a new role or field cannot be added on one side only.

Two keys are NOT legacy columns and carry ids instead of a joined string:
`studio_refs` and `credit_refs`. They repeat credits the legacy strings
already name, shaped so a page can link to the entity - those strings have no
ids and are the Sheets contract, so neither replaces the other.
"""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.rbac import ContentLabelRef
from app.schemas.sources import SourceRef


class AttachedFields(BaseModel):
    """
    What every media entry response carries that is read off another table
    rather than off the entry's own row, and is not a credit or a tag.

    `sources` is set by services.domain.sources.attach_sources and
    `content_labels` by services.domain.content_labels.attach_content_labels.
    Both default to empty, so a path that forgets the attachment serves an
    entry with nothing on it rather than 500ing - which for content labels is
    the right direction: the labels are a DISPLAY of what already restricted
    this entry, and the restricting itself is done in SQL by
    services.rbac.enforcement, not by this field.
    """

    sources: list[SourceRef] = []
    content_labels: list[ContentLabelRef] = []


class StudioRef(BaseModel):
    """A studio a page can link to. The `studio` string beside it has no ids."""

    system_id: UUID
    public_id: int
    display_name: str


class PublisherRef(BaseModel):
    """
    A publisher a page can link to.

    Shaped like StudioRef plus PersonRef's `label`: one publisher role reads
    台灣代理商 on an anime and 發行商 on a game, so the page can render the
    heading without knowing the vocabulary. credit_label() in
    app/utils/credit_roles.py owns that mapping. StudioRef needs no label:
    a studio is a studio on both types that credit one.
    """

    system_id: UUID
    public_id: int
    display_name: str
    label: str


class GameRef(BaseModel):
    """
    A game a page can link to - today only a DLC's base game.

    Same shape as the credit refs, for the same reason: the SPA builds every
    detail link from a public_id and a name, and a bare foreign key gives it
    neither. The page used to read a `base_game_name` nothing ever sent.
    """

    system_id: UUID
    public_id: int
    display_name: str

    model_config = ConfigDict(from_attributes=True)


class PersonRef(BaseModel):
    """
    One credited person a page can link to.

    `label` is what the credit is called ON THIS MEDIA TYPE - the same person
    role reads as 原作 on a manga, Author on a book and Writer on a comic - so
    a page can render the heading without knowing the vocabulary.
    credit_label() in app/utils/credit_roles.py owns that mapping.
    """

    system_id: UUID
    public_id: int
    display_name: str
    label: str


class AnimeLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    studio: Optional[str] = None
    studio_refs: list[StudioRef] = []
    director: Optional[str] = None
    producer: Optional[str] = None
    music: Optional[str] = None
    # The publisher credit, carried under the header it has always used: the
    # value moved from media_tag to media_credit, `distributor_tw` did not
    # move at all. sheet_column_for("anime", "publisher") owns that mapping.
    distributor_tw: Optional[str] = None
    publisher_refs: list[PublisherRef] = []
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None
    exclusive_source: Optional[str] = None


class AnimeMovieLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    studio: Optional[str] = None
    studio_refs: list[StudioRef] = []
    director: Optional[str] = None
    # Anime Movie is the one type whose distributor column is genuinely new -
    # it never carried publisher_tw - but it takes anime's header, because the
    # two tabs describe the same fact and read the same way.
    distributor_tw: Optional[str] = None
    publisher_refs: list[PublisherRef] = []
    exclusive_source: Optional[str] = None
    # Genre Main, Genre Sub and Label. The six mainstream classes below carry
    # them too; game carries label only and the gated types none. No legacy
    # column held them on these types, so each is served under its own key
    # (sheet_column_for's fallback).
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class MovieLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    director: Optional[str] = None
    # Movie never had a legacy source_official column; the tag field is
    # offered on movies, so the key is its own name.
    original_source: Optional[str] = None
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class TvShowLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    # Legacy sheet column stays "source_official" - sheet_column_for maps the
    # renamed field key back to it.
    source_official: Optional[str] = None
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class CartoonLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    source_official: Optional[str] = None
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class MangaLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    author_plot: Optional[str] = None
    author_draw: Optional[str] = None
    # The publisher credit under the header manga has always used - see
    # AnimeLinkFields.
    publisher_tw: Optional[str] = None
    publisher_refs: list[PublisherRef] = []
    serialization_platform: Optional[str] = None
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class BookLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    author: Optional[str] = None
    illustrator: Optional[str] = None
    # The publisher credit under the header book has always used - see
    # AnimeLinkFields.
    publisher_tw: Optional[str] = None
    publisher_refs: list[PublisherRef] = []
    serialization_platform: Optional[str] = None
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class ComicLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    writer: Optional[str] = None
    artist: Optional[str] = None
    # Comic's publisher header is unchanged by the migration: the retired
    # comic_publisher tag already wrote under "publisher", and so does the
    # credit that replaced it. Its unused publisher_tw column is gone.
    publisher: Optional[str] = None
    publisher_refs: list[PublisherRef] = []
    imprint: Optional[str] = None
    continuity: Optional[str] = None
    era: Optional[str] = None
    events: Optional[str] = None
    genre_main: Optional[str] = None
    genre_sub: Optional[str] = None
    label: Optional[str] = None


class GameLinkFields(AttachedFields):
    credit_refs: dict[str, list[PersonRef]] = {}
    studio_refs: list[StudioRef] = []
    publisher_refs: list[PublisherRef] = []
    studio: Optional[str] = None
    publisher: Optional[str] = None
    director: Optional[str] = None
    composer: Optional[str] = None
    game_genre: Optional[str] = None
    game_theme: Optional[str] = None
    game_mode: Optional[str] = None
    combat_mode: Optional[str] = None
    game_platform: Optional[str] = None
    exclusive_platform: Optional[str] = None
    label: Optional[str] = None


class HComicLinkFields(AttachedFields):
    # No legacy sheet column for any of these: the type is new, so every
    # header is its own key (credit_roles.sheet_column_for's fallback).
    credit_refs: dict[str, list[PersonRef]] = {}
    illustrator: Optional[str] = None
    author: Optional[str] = None
    club: Optional[str] = None
    original_source: Optional[str] = None
    h_genre_plot: Optional[str] = None
    h_genre_appearance: Optional[str] = None
    h_genre_relation: Optional[str] = None


class HentaiLinkFields(AttachedFields):
    # No legacy sheet column for any of these: the type is new, so every
    # header is its own key (credit_roles.sheet_column_for's fallback).
    # Studio and director are anime's roles, author is h-comic's (so the
    # writer of the h-comic a hentai adapts is one person across both); the
    # three genres are h-comic's vocabularies, shared.
    credit_refs: dict[str, list[PersonRef]] = {}
    studio: Optional[str] = None
    studio_refs: list[StudioRef] = []
    director: Optional[str] = None
    author: Optional[str] = None
    h_genre_plot: Optional[str] = None
    h_genre_appearance: Optional[str] = None
    h_genre_relation: Optional[str] = None


class HGameLinkFields(AttachedFields):
    # No legacy sheet column for any of these: the type is new, so every
    # header is its own key (credit_roles.sheet_column_for's fallback). Pull
    # also reads an older sheet's game_genre and game_theme into the genre
    # and theme (credit_roles.OLDER_SHEET_HEADERS).
    credit_refs: dict[str, list[PersonRef]] = {}
    studio_refs: list[StudioRef] = []
    studio: Optional[str] = None
    h_game_genre: Optional[str] = None
    h_game_theme: Optional[str] = None
    h_genre_plot: Optional[str] = None
    h_genre_appearance: Optional[str] = None
    h_genre_relation: Optional[str] = None


# media_type key (hyphenated) -> mixin, for the drift test.
LINK_FIELD_MIXINS: dict[str, type[BaseModel]] = {
    "anime": AnimeLinkFields,
    "anime-movie": AnimeMovieLinkFields,
    "movie": MovieLinkFields,
    "tv-show": TvShowLinkFields,
    "cartoon": CartoonLinkFields,
    "manga": MangaLinkFields,
    "book": BookLinkFields,
    "comic": ComicLinkFields,
    "game": GameLinkFields,
    "h-comic": HComicLinkFields,
    "hentai": HentaiLinkFields,
    "h-game": HGameLinkFields,
}
