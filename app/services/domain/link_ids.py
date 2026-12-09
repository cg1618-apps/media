"""
Ids read from links: each record's external ids, from the links it holds.

A link that reads overwrites its id; a link that does not read (empty, or a
page URL with no id in it) keeps the id the record holds. Run by every save
of every media type, person, studio, publisher and character, by Fill (every
media or entity entry, before the queue is built), Replace and Autofill
before the fetch, and by Calculate All as its first step.

| Type | Ids |
| --- | --- |
| Anime, Anime Movie, Manga, H-Comic | MAL |
| Movie, TV Show, Cartoon | IMDb |
| Book | MAL, Open Library |
| Comic | Comic Vine |
| Game, H-Game | IGDB, Steam appid |
| Hentai | MAL, AniDB |
| Studio | MAL, IGDB |
| Publisher | IGDB |
| Character | MAL |
| Person | MAL, IMDb |
"""

from typing import Callable

from sqlalchemy.orm import Session

from app import models
from app.services.domain.derivation import (
    apply_extract_book_ids,
    apply_extract_comicvine_id,
    apply_extract_game_ids,
    apply_extract_hentai_ids,
    apply_extract_igdb_id_company,
    apply_extract_imdb_id,
    apply_extract_mal_id_anime,
    apply_extract_mal_id_character,
    apply_extract_mal_id_manga_book,
    apply_extract_person_ids,
    apply_extract_studio_ids,
)
from app.utils.media_resolver import MEDIA_TABLES

# Each media type's reader, by its hyphenated key.
MEDIA_ID_READERS: dict[str, Callable] = {
    "anime": apply_extract_mal_id_anime,
    "anime-movie": apply_extract_mal_id_anime,
    "movie": apply_extract_imdb_id,
    "tv-show": apply_extract_imdb_id,
    "cartoon": apply_extract_imdb_id,
    "manga": apply_extract_mal_id_manga_book,
    "book": apply_extract_book_ids,
    "comic": apply_extract_comicvine_id,
    "game": apply_extract_game_ids,
    "h-comic": apply_extract_mal_id_manga_book,
    "hentai": apply_extract_hentai_ids,
    "h-game": apply_extract_game_ids,
}

# The four entity tables and theirs, by name.
ENTITY_ID_READERS: dict[str, tuple[type, Callable]] = {
    "person": (models.Person, apply_extract_person_ids),
    "studio": (models.Studio, apply_extract_studio_ids),
    "publisher": (models.Publisher, apply_extract_igdb_id_company),
    "character": (models.Character, apply_extract_mal_id_character),
}


def read_ids_from_links(media_type: str, entry) -> None:
    """One media entry's ids, from its links. Writes nothing else."""
    MEDIA_ID_READERS[media_type](entry)


def read_all_ids_from_links(db: Session) -> dict[str, int]:
    """
    Calculate All's step 1: every media entry, person, studio, publisher and
    character. Returns how many records of each kind were read. Flushes,
    never commits.
    """
    counts: dict[str, int] = {}
    for media_type, ref in MEDIA_TABLES.items():
        reader = MEDIA_ID_READERS[media_type]
        entries = db.query(ref.model).all()
        for entry in entries:
            reader(entry)
        counts[media_type] = len(entries)
    for name, (model, reader) in ENTITY_ID_READERS.items():
        rows = db.query(model).all()
        for row in rows:
            reader(row)
        counts[name] = len(rows)
    db.flush()
    return counts
