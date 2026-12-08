"""
Clean: what deleting one media row actually takes with it.

Lives under tests/api/ rather than tests/services/ because it needs the real
database - db_session is declared in tests/api/conftest.py, and the whole point
of these tests is what PostgreSQL's foreign keys do, not what the ORM intends.

The distinction this file exists to pin: not everything pointing at a media row
dies with it. quote.media_id is ON DELETE SET NULL, so a quote SURVIVES its
entry and goes dangling. Everything else is ON DELETE CASCADE. Reporting a
quote as "will be deleted" would be a lie to the operator in the review screen.
"""

import uuid

from app import models
from app.services.pipelines import clean


def _anime(db_session, name="Blast Radius Subject"):
    """An anime entry and its auto-created media parent."""
    entry = models.Anime(
        system_id=uuid.uuid4(),
        anime_name_en=name,
        airing_type="TV",
        airing_status="Finished Airing",
    )
    db_session.add(entry)
    db_session.flush()
    media = (
        db_session.query(models.Media)
        .filter(models.Media.system_id == entry.system_id)
        .one()
    )
    return entry, media


def test_a_bare_entry_costs_nothing(db_session):
    _entry, media = _anime(db_session)
    counts = clean.blast_radius(db_session, media)
    assert counts["deleted"] == {
        "credits": 0,
        "tags": 0,
        "sources": 0,
        "content_labels": 0,
        "notes": 0,
        "memes": 0,
        "needs_work": 0,
        "list_rows": 0,
        "relations": 0,
        "order_steps": 0,
        "plan_rows": 0,
        "game_copies": 0,
        "book_units": 0,
        "ratings": 0,
        "cast_rows": 0,
        "image_attachments": 0,
        "cover_file": 0,
    }
    assert counts["detached"] == {"quotes": 0}


def test_a_needs_work_mark_is_counted_as_deleted(db_session):
    """needs_work.media_id is ON DELETE CASCADE: the mark goes with its entry."""
    _entry, media = _anime(db_session)
    db_session.add(models.NeedsWork(system_id=uuid.uuid4(), media_id=media.system_id))
    db_session.flush()
    counts = clean.blast_radius(db_session, media)
    assert counts["deleted"]["needs_work"] == 1


def test_credits_and_list_rows_are_counted_as_deleted(db_session, owner_user):
    _entry, media = _anime(db_session)
    person = models.Person(system_id=uuid.uuid4(), name_en="Someone")
    db_session.add(person)
    db_session.flush()
    db_session.add(
        models.MediaCredit(
            system_id=uuid.uuid4(),
            media_id=media.system_id,
            person_id=person.system_id,
            role="director",
        )
    )
    db_session.add(
        models.UserMediaList(
            system_id=uuid.uuid4(),
            media_id=media.system_id,
            user_id=owner_user.id,
            status="Completed",
        )
    )
    db_session.flush()

    counts = clean.blast_radius(db_session, media)
    assert counts["deleted"]["credits"] == 1
    assert counts["deleted"]["list_rows"] == 1


def test_a_quote_is_reported_as_detached_not_deleted(db_session, owner_user):
    """quote.media_id is SET NULL, so the quote outlives the entry. Telling the
    operator it will be deleted would be false."""
    _entry, media = _anime(db_session)
    db_session.add(
        models.Quote(
            system_id=uuid.uuid4(),
            media_id=media.system_id,
            author_id=owner_user.id,
            text="A line worth keeping.",
        )
    )
    db_session.flush()

    counts = clean.blast_radius(db_session, media)
    assert counts["detached"]["quotes"] == 1
    assert "quotes" not in counts["deleted"]


def test_the_database_agrees_with_the_report(db_session, owner_user):
    """The counts are a promise about what PostgreSQL will do. Delete the row
    and check the promise was kept - the cascade takes the list row, and the
    quote survives with a null media_id."""
    _entry, media = _anime(db_session)
    db_session.add(
        models.UserMediaList(
            system_id=uuid.uuid4(),
            media_id=media.system_id,
            user_id=owner_user.id,
            status="Completed",
        )
    )
    quote_id = uuid.uuid4()
    db_session.add(
        models.Quote(
            system_id=quote_id,
            media_id=media.system_id,
            author_id=owner_user.id,
            text="Survivor.",
        )
    )
    db_session.flush()

    counts = clean.blast_radius(db_session, media)
    assert counts["deleted"]["list_rows"] == 1
    assert counts["detached"]["quotes"] == 1

    db_session.delete(media)
    db_session.flush()
    db_session.expire_all()

    assert (
        db_session.query(models.UserMediaList)
        .filter(models.UserMediaList.media_id == media.system_id)
        .count()
        == 0
    )
    surviving = db_session.query(models.Quote).filter(
        models.Quote.system_id == quote_id
    ).one()
    assert surviving.media_id is None


def test_the_detail_row_dies_with_its_media_parent(db_session):
    """Decision 4: deleting the detail row alone would leave a fresh orphan, so
    Clean deletes the media parent and relies on this cascade."""
    entry, media = _anime(db_session)
    anime_id = entry.system_id
    db_session.delete(media)
    db_session.flush()
    assert (
        db_session.query(models.Anime)
        .filter(models.Anime.system_id == anime_id)
        .first()
        is None
    )


def test_cast_rows_and_image_attachments_are_counted_as_deleted(db_session):
    """Both name their media entry by (type, id), not media_id, so the
    generic count cannot see them."""
    entry, media = _anime(db_session)
    character = models.Character(system_id=uuid.uuid4(), name_en="Counted")
    image = models.Image(storage_key="library/counted.jpg", checksum=uuid.uuid4().hex)
    db_session.add_all([character, image])
    db_session.flush()
    db_session.add_all(
        [
            models.CharacterCasting(
                character_id=character.system_id,
                media_type="anime",
                entry_id=entry.system_id,
            ),
            models.ImageAttachment(
                image_id=image.system_id, owner_type="anime", owner_id=entry.system_id
            ),
        ]
    )
    db_session.flush()

    counts = clean.blast_radius(db_session, media)

    assert counts["deleted"]["cast_rows"] == 1
    assert counts["deleted"]["image_attachments"] == 1


def test_relations_from_either_side_are_counted(db_session):
    """media_relation cascades from both ends, so both directions count."""
    _entry, media = _anime(db_session)
    _other, other = _anime(db_session, "Other End")
    _third, third = _anime(db_session, "Third End")
    db_session.add_all(
        [
            models.MediaRelation(
                from_type="anime", from_id=media.system_id,
                relation_type="sequel", to_type="anime", to_id=other.system_id,
            ),
            models.MediaRelation(
                from_type="anime", from_id=third.system_id,
                relation_type="sequel", to_type="anime", to_id=media.system_id,
            ),
        ]
    )
    db_session.flush()

    assert clean.blast_radius(db_session, media)["deleted"]["relations"] == 2
    # The mirror: a relation that names neither end is not this entry's.
    assert clean.blast_radius(db_session, other)["deleted"]["relations"] == 1


def test_order_steps_and_plan_rows_are_counted(db_session, owner_user, sample_franchise):
    _entry, media = _anime(db_session)
    order = models.OrderList(
        system_id=uuid.uuid4(), list_name="Watch Order", franchise_id=sample_franchise.system_id
    )
    db_session.add(order)
    db_session.flush()
    db_session.add_all(
        [
            models.OrderItem(system_id=uuid.uuid4(), list_id=order.system_id, media_id=media.system_id),
            models.OrderItem(system_id=uuid.uuid4(), list_id=order.system_id, media_id=media.system_id),
            models.PlanNext(
                system_id=uuid.uuid4(), user_id=owner_user.id, kind="next",
                media_type="anime", media_id=media.system_id,
            ),
        ]
    )
    db_session.flush()

    deleted = clean.blast_radius(db_session, media)["deleted"]
    assert deleted["order_steps"] == 2
    assert deleted["plan_rows"] == 1


def test_game_copies_are_counted(db_session, owner_user):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Copied Game")
    db_session.add(game)
    db_session.flush()
    db_session.add(models.GameCopy(game_id=game.system_id, user_id=owner_user.id))
    db_session.flush()
    media = db_session.get(models.Media, game.system_id)

    assert clean.blast_radius(db_session, media)["deleted"]["game_copies"] == 1


def test_book_units_and_their_ratings_are_counted(db_session, owner_user):
    book = models.Book(system_id=uuid.uuid4(), book_name_en="Rated Book")
    db_session.add(book)
    db_session.flush()
    units = [
        models.BookUnit(system_id=uuid.uuid4(), book_id=book.system_id, unit_kind="volume", position=float(i))
        for i in (1, 2)
    ]
    db_session.add_all(units)
    db_session.flush()
    db_session.add(
        models.UserBookUnitRating(user_id=owner_user.id, unit_id=units[0].system_id, my_rating="A")
    )
    db_session.flush()
    media = db_session.get(models.Media, book.system_id)

    deleted = clean.blast_radius(db_session, media)["deleted"]
    assert deleted["book_units"] == 2
    assert deleted["ratings"] == 1


def test_a_cover_file_nothing_else_uses_is_counted(db_session, cover_on_disk):
    """The file is on disk and only this media entry names it: deleting the
    media entry deletes it, so it counts."""
    _entry, media = _anime(db_session)
    cover_on_disk("anime", media.system_id)
    media.cover_image_file = f"anime/{media.system_id}.jpg"
    db_session.flush()

    assert clean.blast_radius(db_session, media)["deleted"]["cover_file"] == 1
    # A preview, not a delete: the row and the file's other users are intact.
    assert db_session.get(models.Media, media.system_id).cover_image_file is not None


def test_a_cover_file_another_record_uses_is_not_counted(db_session, cover_on_disk):
    """The same file on disk, but a second media entry names it too: it is
    kept, so the preview must not promise its deletion."""
    _entry, media = _anime(db_session)
    _borrower_entry, borrower = _anime(db_session, "Borrower")
    cover_on_disk("anime", media.system_id)
    key = f"anime/{media.system_id}.jpg"
    media.cover_image_file = key
    borrower.cover_image_file = key
    db_session.flush()

    assert clean.blast_radius(db_session, media)["deleted"]["cover_file"] == 0


def test_a_cover_file_not_on_disk_is_not_counted(db_session, cover_on_disk):
    """Named, unused elsewhere, but absent from this machine: nothing to delete."""
    _entry, media = _anime(db_session)
    # The fixture is requested only to point the cover root at tmp_path.
    media.cover_image_file = f"anime/{media.system_id}.jpg"
    db_session.flush()

    assert clean.blast_radius(db_session, media)["deleted"]["cover_file"] == 0
