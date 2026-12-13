"""
Merging two media entries of one type, or two collections, franchises or
series (app/services/domain/record_merge.py): the survivor keeps what it has,
fills its blanks from the loser, takes over the loser's rows, and the loser
is deleted and recorded in Data History.

Every refusal is paired with a merge that differs only in the one thing the
refusal is about, and succeeds - so a green refusal proves the rule refused
it, not something incidental.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

from app import models
from app.services.domain.gated_labels import ensure_label
from tests.api.conftest import role_id_for


def _add(db_session, *rows):
    for row in rows:
        db_session.add(row)
    db_session.commit()
    return rows[0] if len(rows) == 1 else rows


def _anime(db_session, franchise, **fields):
    fields.setdefault("anime_name_en", f"Anime {uuid.uuid4().hex[:6]}")
    return _add(
        db_session,
        models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=franchise.system_id,
            airing_type="TV",
            **fields,
        ),
    )


def _franchise(db_session, franchise_type="Anime", **fields):
    fields.setdefault("franchise_name_en", f"Franchise {uuid.uuid4().hex[:6]}")
    return _add(
        db_session,
        models.Franchise(system_id=uuid.uuid4(), franchise_type=franchise_type, **fields),
    )


def _series(db_session, franchise, **fields):
    fields.setdefault("series_name_en", f"Series {uuid.uuid4().hex[:6]}")
    return _add(
        db_session,
        models.Series(system_id=uuid.uuid4(), franchise_id=franchise.system_id, **fields),
    )


def _merge(client, path, keep_id, drop_id):
    return client.post(f"/api/{path}/{keep_id}/merge", json={"source_id": str(drop_id)})


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _deleted_records(db_session, kind):
    return [
        r.name_cn or r.name_en
        for r in db_session.query(models.DeletedRecord).filter_by(type=kind)
    ]


def _user(db_session, name):
    user = models.User(
        id=uuid.uuid4(),
        username=name,
        hashed_password="x",
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(user)
    db_session.flush()
    return user


# ---------------------------------------------------------------------------
# Media entries: the survivor's own columns
# ---------------------------------------------------------------------------


def test_a_media_entry_merge_fills_blanks_names_included_and_deletes_the_loser(
    owner_client, db_session, sample_franchise
):
    keep = _anime(db_session, sample_franchise, anime_name_cn="鬼滅", anime_name_en=None)
    drop = _anime(
        db_session,
        sample_franchise,
        anime_name_cn="鬼灭之刃",
        anime_name_en="Demon Slayer",
        ep_total=26,
    )
    keep_id, drop_id = keep.system_id, drop.system_id

    _ok(_merge(owner_client, "anime", keep_id, drop_id))

    db_session.expire_all()
    merged = db_session.get(models.Anime, keep_id)
    assert (merged.anime_name_cn, merged.anime_name_en, merged.ep_total) == (
        "鬼滅",
        "Demon Slayer",
        26,
    )
    assert db_session.get(models.Anime, drop_id) is None
    assert db_session.get(models.Media, drop_id) is None
    assert "鬼灭之刃" in _deleted_records(db_session, "Anime")


def test_a_media_entry_merge_allows_a_name_another_record_holds(
    owner_client, db_session, sample_franchise
):
    """No third-record clash for media entries: their names may repeat."""
    _anime(db_session, sample_franchise, anime_name_en="Repeated")
    keep = _anime(db_session, sample_franchise, anime_name_cn="甲", anime_name_en=None)
    drop = _anime(db_session, sample_franchise, anime_name_en="Repeated")

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert db_session.get(models.Anime, keep.system_id).anime_name_en == "Repeated"


def test_the_survivor_takes_the_losers_franchise_and_series_only_when_blank(
    owner_client, db_session, sample_franchise, sample_series
):
    keep = _add(db_session, models.Anime(system_id=uuid.uuid4(), anime_name_en="K"))
    drop = _anime(db_session, sample_franchise, anime_name_en="D")
    drop.series_id = sample_series.system_id
    db_session.commit()

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    merged = db_session.get(models.Anime, keep.system_id)
    assert merged.franchise_id == sample_franchise.system_id
    assert merged.series_id == sample_series.system_id


# ---------------------------------------------------------------------------
# Media entries: what moves
# ---------------------------------------------------------------------------


def test_credits_tags_sources_and_labels_move_and_a_shared_one_is_the_survivors(
    owner_client, db_session, sample_franchise, nsfw_label
):
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    shared, own = (
        models.Person(system_id=uuid.uuid4(), name_en="Shared"),
        models.Person(system_id=uuid.uuid4(), name_en="Own"),
    )
    _add(db_session, shared, own)
    option = _add(
        db_session,
        models.SystemOption(system_id=uuid.uuid4(), category="Genre", value="Zv Genre"),
    )
    _add(
        db_session,
        models.MediaCredit(
            system_id=uuid.uuid4(), media_id=keep.system_id, role="director",
            person_id=shared.system_id, remark="survivor's",
        ),
        models.MediaCredit(
            system_id=uuid.uuid4(), media_id=drop.system_id, role="director",
            person_id=shared.system_id, remark="loser's",
        ),
        models.MediaCredit(
            system_id=uuid.uuid4(), media_id=drop.system_id, role="director",
            person_id=own.system_id,
        ),
        models.MediaTag(
            system_id=uuid.uuid4(), media_id=drop.system_id, field="genre",
            option_id=option.system_id,
        ),
        models.MediaSource(
            system_id=uuid.uuid4(), media_id=drop.system_id, kind="watch",
            bucket="online", name="Zv Site",
        ),
        models.MediaContentLabel(media_id=drop.system_id, label_id=nsfw_label.system_id),
    )

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    credits = {
        (c.person_id, c.remark)
        for c in db_session.query(models.MediaCredit).filter_by(media_id=keep.system_id)
    }
    assert credits == {(shared.system_id, "survivor's"), (own.system_id, None)}
    assert db_session.query(models.MediaTag).filter_by(media_id=keep.system_id).count() == 1
    assert db_session.query(models.MediaSource).filter_by(media_id=keep.system_id).count() == 1
    assert [
        row.label_id
        for row in db_session.query(models.MediaContentLabel).filter_by(media_id=keep.system_id)
    ] == [nsfw_label.system_id]


def test_cast_rows_move_and_one_character_cast_in_both_becomes_one_row(
    owner_client, db_session, sample_franchise
):
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    both = models.Character(system_id=uuid.uuid4(), name_en="Both")
    only = models.Character(system_id=uuid.uuid4(), name_en="Only")
    seiyuu = models.Person(system_id=uuid.uuid4(), name_en="Seiyuu")
    _add(db_session, both, only, seiyuu)
    _add(
        db_session,
        models.CharacterCasting(
            system_id=uuid.uuid4(), character_id=both.system_id, media_type="anime",
            entry_id=keep.system_id,
        ),
        models.CharacterCasting(
            system_id=uuid.uuid4(), character_id=only.system_id, media_type="anime",
            entry_id=drop.system_id,
        ),
    )
    loser_row = _add(
        db_session,
        models.CharacterCasting(
            system_id=uuid.uuid4(), character_id=both.system_id, media_type="anime",
            entry_id=drop.system_id, role="Main",
        ),
    )
    _add(
        db_session,
        models.CharacterCastingVoice(
            system_id=uuid.uuid4(), casting_id=loser_row.system_id, media_type="anime",
            entry_id=drop.system_id, person_id=seiyuu.system_id,
        ),
    )

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    rows = db_session.query(models.CharacterCasting).filter_by(entry_id=keep.system_id).all()
    assert {r.character_id for r in rows} == {both.system_id, only.system_id}
    kept = next(r for r in rows if r.character_id == both.system_id)
    assert kept.role == "Main"
    assert [v.person_id for v in kept.voices] == [seiyuu.system_id]
    assert db_session.query(models.CharacterCasting).filter_by(entry_id=drop.system_id).count() == 0


def test_relations_move_and_one_onto_the_survivor_itself_is_dropped(
    owner_client, db_session, sample_franchise
):
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    third = _anime(db_session, sample_franchise)

    def relation(a, kind, b):
        return models.MediaRelation(
            system_id=uuid.uuid4(), from_type="anime", from_id=a.system_id,
            relation_type=kind, to_type="anime", to_id=b.system_id,
        )

    _add(
        db_session,
        relation(drop, "sequel", third),
        relation(keep, "sequel", drop),
        relation(keep, "remake", third),
        relation(drop, "remake", third),
    )

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    rows = {
        (r.from_id, r.relation_type, r.to_id)
        for r in db_session.query(models.MediaRelation)
    }
    assert rows == {
        (keep.system_id, "sequel", third.system_id),
        (keep.system_id, "remake", third.system_id),
    }


def test_list_rows_move_per_account_and_both_keeps_the_survivors_whole(
    owner_client, db_session, sample_franchise, owner_user
):
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    other = _user(db_session, "zv-other")
    _add(
        db_session,
        models.UserMediaList(
            system_id=uuid.uuid4(), user_id=owner_user.id, media_id=keep.system_id,
            status="Watching", ep_fin=3,
        ),
        models.UserMediaList(
            system_id=uuid.uuid4(), user_id=owner_user.id, media_id=drop.system_id,
            status="Completed", ep_fin=12, my_rating="A",
        ),
        models.UserMediaList(
            system_id=uuid.uuid4(), user_id=other.id, media_id=drop.system_id,
            status="Completed",
        ),
    )

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    rows = {
        r.user_id: r
        for r in db_session.query(models.UserMediaList).filter_by(media_id=keep.system_id)
    }
    assert (rows[owner_user.id].status, rows[owner_user.id].ep_fin, rows[owner_user.id].my_rating) == (
        "Watching",
        3,
        None,
    )
    assert rows[other.id].status == "Completed"


def test_quotes_memes_needs_work_copies_orders_plan_next_and_notes_move(
    owner_client, db_session, sample_franchise, owner_user
):
    keep = _add(
        db_session,
        models.Game(system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
                    game_name_en="Keep Game"),
    )
    drop = _add(
        db_session,
        models.Game(system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
                    game_name_en="Drop Game"),
    )
    order = _add(
        db_session,
        models.OrderList(system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
                         list_name="Zv Order"),
    )
    _add(
        db_session,
        models.Quote(system_id=uuid.uuid4(), media_id=drop.system_id, text="Zv quote",
                     author_id=owner_user.id),
        models.Meme(system_id=uuid.uuid4(), media_id=drop.system_id, text="Zv meme",
                    author_id=owner_user.id),
        models.NeedsWork(system_id=uuid.uuid4(), media_id=drop.system_id, note="fix"),
        models.GameCopy(system_id=uuid.uuid4(), game_id=drop.system_id,
                        user_id=owner_user.id, storefront="Steam"),
        models.OrderItem(system_id=uuid.uuid4(), list_id=order.system_id,
                         media_id=drop.system_id, position=1),
        models.PlanNext(system_id=uuid.uuid4(), user_id=owner_user.id, kind="next",
                        media_type="game", media_id=drop.system_id),
        models.Note(system_id=uuid.uuid4(), media_id=drop.system_id, section="remark",
                    content="Zv note", links=[], sort_index=0, author_id=owner_user.id),
    )

    _ok(_merge(owner_client, "game", keep.system_id, drop.system_id))

    db_session.expire_all()
    for model, column in (
        (models.Quote, "media_id"),
        (models.Meme, "media_id"),
        (models.NeedsWork, "media_id"),
        (models.GameCopy, "game_id"),
        (models.OrderItem, "media_id"),
        (models.PlanNext, "media_id"),
        (models.Note, "media_id"),
    ):
        assert db_session.query(model).filter(
            getattr(model, column) == keep.system_id
        ).count() == 1, model.__name__


def test_a_needs_work_mark_on_both_keeps_the_survivors(
    owner_client, db_session, sample_franchise
):
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    _add(
        db_session,
        models.NeedsWork(system_id=uuid.uuid4(), media_id=keep.system_id, note="mine"),
        models.NeedsWork(system_id=uuid.uuid4(), media_id=drop.system_id, note="theirs"),
    )

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert [n.note for n in db_session.query(models.NeedsWork)] == ["mine"]


# ---------------------------------------------------------------------------
# Media entries: refusals, each with its mirror
# ---------------------------------------------------------------------------


def test_a_media_entry_never_merges_into_itself(owner_client, db_session, sample_franchise):
    keep = _anime(db_session, sample_franchise)
    other = _anime(db_session, sample_franchise)

    assert _merge(owner_client, "anime", keep.system_id, keep.system_id).status_code == 400
    assert db_session.get(models.Anime, keep.system_id) is not None
    _ok(_merge(owner_client, "anime", keep.system_id, other.system_id))


def test_a_media_entry_of_another_type_is_refused(
    owner_client, db_session, sample_franchise, manga_entry
):
    keep = _anime(db_session, sample_franchise)
    same_type = _anime(db_session, sample_franchise)

    response = _merge(owner_client, "anime", keep.system_id, manga_entry.system_id)
    assert response.status_code == 422, response.text
    db_session.expire_all()
    assert db_session.get(models.Manga, manga_entry.system_id) is not None

    _ok(_merge(owner_client, "anime", keep.system_id, same_type.system_id))


def test_a_media_entry_the_editor_cannot_see_is_refused(
    owner_client, catalog_writer, db_session, sample_franchise, nsfw_label
):
    keep = _anime(db_session, sample_franchise)
    hidden = _anime(db_session, sample_franchise)
    shown = _anime(db_session, sample_franchise)
    _add(db_session, models.MediaContentLabel(media_id=hidden.system_id, label_id=nsfw_label.system_id))
    writer = catalog_writer()

    for keep_id, drop_id in ((keep.system_id, hidden.system_id), (hidden.system_id, keep.system_id)):
        assert _merge(writer, "anime", keep_id, drop_id).status_code == 404
    db_session.expire_all()
    assert db_session.get(models.Anime, hidden.system_id) is not None

    _ok(_merge(writer, "anime", keep.system_id, shown.system_id))


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------


def test_a_franchise_merge_moves_children_labels_relations_ratings_and_notes(
    owner_client, db_session, owner_user, sample_collection
):
    keep = _franchise(db_session, franchise_name_cn="甲", franchise_name_en=None)
    drop = _franchise(
        db_session,
        franchise_name_en="Loser",
        collection_id=sample_collection.system_id,
    )
    related = _franchise(db_session)
    series = _series(db_session, drop)
    entry = _anime(db_session, drop)
    label = ensure_label(db_session, "nsfw")
    _add(
        db_session,
        models.FranchiseContentLabel(franchise_id=drop.system_id, label_id=label.system_id),
        models.FranchiseRelation(franchise_id=drop.system_id, related_franchise_id=related.system_id),
        models.FranchiseRelation(franchise_id=related.system_id, related_franchise_id=drop.system_id),
        models.FranchiseRelation(franchise_id=drop.system_id, related_franchise_id=keep.system_id),
        models.FranchiseRelation(franchise_id=keep.system_id, related_franchise_id=drop.system_id),
        models.UserRating(system_id=uuid.uuid4(), user_id=owner_user.id,
                          franchise_id=drop.system_id, my_rating="S"),
        models.Note(system_id=uuid.uuid4(), franchise_id=drop.system_id, section="remark",
                    content="Zv note", links=[], sort_index=0, author_id=owner_user.id),
    )

    _ok(_merge(owner_client, "franchise", keep.system_id, drop.system_id))

    db_session.expire_all()
    merged = db_session.get(models.Franchise, keep.system_id)
    assert (merged.franchise_name_cn, merged.franchise_name_en) == ("甲", "Loser")
    assert merged.collection_id == sample_collection.system_id
    assert db_session.get(models.Series, series.system_id).franchise_id == keep.system_id
    assert db_session.get(models.Anime, entry.system_id).franchise_id == keep.system_id
    assert [
        r.label_id
        for r in db_session.query(models.FranchiseContentLabel).filter_by(franchise_id=keep.system_id)
    ] == [label.system_id]
    pairs = {
        (r.franchise_id, r.related_franchise_id) for r in db_session.query(models.FranchiseRelation)
    }
    assert pairs == {(keep.system_id, related.system_id), (related.system_id, keep.system_id)}
    rating = db_session.query(models.UserRating).filter_by(franchise_id=keep.system_id).one()
    assert rating.my_rating == "S"
    assert db_session.query(models.Note).filter_by(franchise_id=keep.system_id).count() == 1
    assert db_session.get(models.Franchise, drop.system_id) is None
    assert "Loser" in _deleted_records(db_session, "Franchise")


def test_a_rating_on_both_groups_keeps_the_survivors_row_whole(
    owner_client, db_session, owner_user
):
    keep = _franchise(db_session)
    drop = _franchise(db_session)
    _add(
        db_session,
        models.UserRating(system_id=uuid.uuid4(), user_id=owner_user.id,
                          franchise_id=keep.system_id, my_rating="B"),
        models.UserRating(system_id=uuid.uuid4(), user_id=owner_user.id,
                          franchise_id=drop.system_id, my_rating="S", expectation="High"),
    )

    _ok(_merge(owner_client, "franchise", keep.system_id, drop.system_id))

    db_session.expire_all()
    row = db_session.query(models.UserRating).filter_by(franchise_id=keep.system_id).one()
    assert (row.my_rating, row.expectation) == ("B", None)


def test_a_franchise_of_the_other_family_is_refused(owner_client, db_session):
    keep = _franchise(db_session, "Anime")
    restricted = _franchise(db_session, "Hentai")
    mainstream = _franchise(db_session, "Manga")
    entry = _anime(db_session, keep)

    response = _merge(owner_client, "franchise", keep.system_id, restricted.system_id)
    assert response.status_code == 422, response.text
    db_session.expire_all()
    assert db_session.get(models.Franchise, restricted.system_id) is not None
    assert db_session.get(models.Anime, entry.system_id).franchise_id == keep.system_id

    _ok(_merge(owner_client, "franchise", keep.system_id, mainstream.system_id))


def test_a_series_of_another_franchise_is_refused(owner_client, db_session):
    home = _franchise(db_session)
    away = _franchise(db_session)
    keep = _series(db_session, home)
    elsewhere = _series(db_session, away)
    sibling = _series(db_session, home)
    entry = _anime(db_session, home)
    entry.series_id = sibling.system_id
    db_session.commit()

    response = _merge(owner_client, "series", keep.system_id, elsewhere.system_id)
    assert response.status_code == 422, response.text
    db_session.expire_all()
    assert db_session.get(models.Series, elsewhere.system_id) is not None

    _ok(_merge(owner_client, "series", keep.system_id, sibling.system_id))
    db_session.expire_all()
    assert db_session.get(models.Anime, entry.system_id).series_id == keep.system_id
    assert "Series" in {r.type for r in db_session.query(models.DeletedRecord)}


def test_a_collection_merge_moves_its_franchises(owner_client, db_session):
    keep, drop = (
        _add(db_session, models.Collection(system_id=uuid.uuid4(), collection_name_en=name))
        for name in ("Keep", "Drop")
    )
    member = _franchise(db_session, collection_id=drop.system_id)

    _ok(_merge(owner_client, "collection", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert db_session.get(models.Franchise, member.system_id).collection_id == keep.system_id
    assert db_session.get(models.Collection, drop.system_id) is None


def test_a_group_never_merges_into_itself(owner_client, db_session):
    keep = _franchise(db_session)
    other = _franchise(db_session)

    assert _merge(owner_client, "franchise", keep.system_id, keep.system_id).status_code == 400
    _ok(_merge(owner_client, "franchise", keep.system_id, other.system_id))


def test_a_group_the_editor_cannot_see_is_refused(catalog_writer, db_session, nsfw_label):
    keep = _franchise(db_session)
    hidden = _franchise(db_session)
    shown = _franchise(db_session)
    _add(
        db_session,
        models.FranchiseContentLabel(franchise_id=hidden.system_id, label_id=nsfw_label.system_id),
    )
    writer = catalog_writer()

    for keep_id, drop_id in ((keep.system_id, hidden.system_id), (hidden.system_id, keep.system_id)):
        assert _merge(writer, "franchise", keep_id, drop_id).status_code == 404
    db_session.expire_all()
    assert db_session.get(models.Franchise, hidden.system_id) is not None

    _ok(_merge(writer, "franchise", keep.system_id, shown.system_id))


def test_the_losers_downloaded_cover_is_renamed_onto_a_survivor_without_one(
    owner_client, db_session, sample_franchise, tmp_path, monkeypatch
):
    from app.services.integrations import image_manager

    monkeypatch.setattr(image_manager, "COVER_DIR", str(tmp_path))
    moved = []
    monkeypatch.setattr(
        "app.services.domain.merge_fill.image_manager.move_cover_image",
        lambda old, new: moved.append((old, new)),
    )
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    drop.cover_image_file = image_manager.cover_key("anime", str(drop.system_id))
    drop.cover_image_focus = "10% 90%"
    db_session.commit()

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    new = image_manager.cover_key("anime", str(keep.system_id))
    db_session.expire_all()
    merged = db_session.get(models.Anime, keep.system_id)
    assert (merged.cover_image_file, merged.cover_image_focus) == (new, "10% 90%")
    assert moved == [(image_manager.cover_key("anime", str(drop.system_id)), new)]


def test_a_dlc_of_the_loser_names_the_survivor_and_the_survivor_never_itself(
    owner_client, db_session, sample_franchise
):
    drop = _add(db_session, models.Game(system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id, game_name_en="Base"))
    keep = _add(
        db_session,
        models.Game(system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
                    game_name_en="Base Again", base_game_id=drop.system_id),
    )
    dlc = _add(
        db_session,
        models.Game(system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
                    game_name_en="DLC", base_game_id=drop.system_id),
    )

    _ok(_merge(owner_client, "game", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert db_session.get(models.Game, keep.system_id).base_game_id is None
    assert db_session.get(models.Game, dlc.system_id).base_game_id == keep.system_id


# ---------------------------------------------------------------------------
# Franchise types combine
# ---------------------------------------------------------------------------


def test_a_franchise_merge_combines_both_type_lists_survivors_first(owner_client, db_session):
    keep = _franchise(db_session, "Anime, Manga")
    drop = _franchise(db_session, "Book, Anime")

    _ok(_merge(owner_client, "franchise", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert db_session.get(models.Franchise, keep.system_id).franchise_type == "Anime, Manga, Book"


def test_a_franchise_merge_with_the_same_types_leaves_the_list_as_it_was(owner_client, db_session):
    keep = _franchise(db_session, "Anime, Manga")
    drop = _franchise(db_session, "Manga, Anime")

    _ok(_merge(owner_client, "franchise", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert db_session.get(models.Franchise, keep.system_id).franchise_type == "Anime, Manga"


def test_a_franchise_whose_combined_types_are_not_all_franchise_types_is_refused(
    owner_client, db_session
):
    keep = _franchise(db_session, "Anime")
    bad = _franchise(db_session, "Anime, Novella")
    good = _franchise(db_session, "Anime, Movie")

    assert _merge(owner_client, "franchise", keep.system_id, bad.system_id).status_code == 422
    db_session.expire_all()
    assert db_session.get(models.Franchise, keep.system_id).franchise_type == "Anime"

    _ok(_merge(owner_client, "franchise", keep.system_id, good.system_id))


# ---------------------------------------------------------------------------
# The loser's images are released, kept while used
# ---------------------------------------------------------------------------


def _recorded_deletes(monkeypatch):
    from app.services.integrations import image_library, image_manager

    calls = []
    monkeypatch.setattr(
        image_manager, "delete_cover_image",
        lambda owner_type, stem: calls.append(f"{owner_type}/{stem}.jpg"),
    )
    monkeypatch.setattr(image_library, "delete_file", lambda key, thumb: calls.append(key))
    monkeypatch.setattr(image_manager, "move_cover_image", lambda old, new: None)
    return calls


def test_the_losers_cover_file_is_kept_while_another_record_uses_it(
    owner_client, db_session, sample_franchise, monkeypatch
):
    deleted = _recorded_deletes(monkeypatch)
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    key = f"anime/{drop.system_id}.jpg"
    keep.cover_image_file = "library/mine.jpg"
    drop.cover_image_file = key
    borrower = _anime(db_session, sample_franchise)
    borrower.cover_image_file = key
    db_session.commit()

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    assert key not in deleted
    db_session.expire_all()
    assert db_session.get(models.Anime, keep.system_id).cover_image_file == "library/mine.jpg"


def test_the_losers_cover_file_goes_when_nothing_else_uses_it(
    owner_client, db_session, sample_franchise, monkeypatch
):
    deleted = _recorded_deletes(monkeypatch)
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    key = f"anime/{drop.system_id}.jpg"
    keep.cover_image_file = "library/mine.jpg"
    drop.cover_image_file = key
    db_session.commit()

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    assert key in deleted


def test_a_cover_the_survivor_takes_is_renamed_not_deleted(
    owner_client, db_session, sample_franchise, monkeypatch
):
    deleted = _recorded_deletes(monkeypatch)
    keep = _anime(db_session, sample_franchise)
    drop = _anime(db_session, sample_franchise)
    key = f"anime/{drop.system_id}.jpg"
    drop.cover_image_file = key
    db_session.commit()

    _ok(_merge(owner_client, "anime", keep.system_id, drop.system_id))

    assert key not in deleted
    db_session.expire_all()
    assert db_session.get(models.Anime, keep.system_id).cover_image_file == f"anime/{keep.system_id}.jpg"


# ---------------------------------------------------------------------------
# Series names stay unique within a franchise
# ---------------------------------------------------------------------------


def test_a_franchise_merge_whose_series_share_a_name_is_refused_with_each_pair(
    owner_client, db_session
):
    keep = _franchise(db_session)
    drop = _franchise(db_session)
    _series(db_session, keep, series_name_en="Arc One")
    _series(db_session, keep, series_name_en="Arc Two", series_name_alt="Second, Two")
    moving = _series(db_session, drop, series_name_en="arc one")
    _series(db_session, drop, series_name_cn="二", series_name_alt="TWO")

    response = _merge(owner_client, "franchise", keep.system_id, drop.system_id)

    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "Series 'arc one' (loser) and 'Arc One' (survivor) share a name" in detail
    assert "Series '二' (loser) and 'Arc Two' (survivor) share a name" in detail
    db_session.expire_all()
    assert db_session.get(models.Franchise, drop.system_id) is not None
    assert db_session.get(models.Series, moving.system_id).franchise_id == drop.system_id


def test_a_franchise_merge_whose_series_names_differ_moves_them(owner_client, db_session):
    keep = _franchise(db_session)
    drop = _franchise(db_session)
    _series(db_session, keep, series_name_en="Arc One")
    moving = _series(db_session, drop, series_name_en="Arc Three")

    _ok(_merge(owner_client, "franchise", keep.system_id, drop.system_id))

    db_session.expire_all()
    assert db_session.get(models.Series, moving.system_id).franchise_id == keep.system_id


def test_a_series_merge_does_not_fill_a_name_another_series_of_the_franchise_holds(
    owner_client, db_session
):
    home = _franchise(db_session)
    _series(db_session, home, series_name_en="Taken")
    keep = _series(db_session, home, series_name_cn="甲", series_name_en=None)
    drop = _series(
        db_session, home, series_name_en="taken", series_name_jp="Free", series_name_alt="Taken, Spare"
    )

    _ok(_merge(owner_client, "series", keep.system_id, drop.system_id))

    db_session.expire_all()
    merged = db_session.get(models.Series, keep.system_id)
    assert merged.series_name_en is None
    assert merged.series_name_jp == "Free"
    assert merged.series_name_alt == "Spare"


def _choice_graph(db_session, game, user, title):
    """A group, two items (one in the group) and a mark - the whole graph."""
    group = _add(
        db_session,
        models.GameChoiceGroup(system_id=uuid.uuid4(), game_id=game.system_id,
                               name=f"{title} side quest"),
    )
    a = models.GameChoiceNode(system_id=uuid.uuid4(), game_id=game.system_id,
                              type="block", kind="start", title=f"{title} A")
    b = models.GameChoiceNode(system_id=uuid.uuid4(), game_id=game.system_id,
                              type="choice", title=f"{title} B")
    c = models.GameChoiceNode(system_id=uuid.uuid4(), game_id=game.system_id,
                              group_id=group.system_id, type="block", kind="part",
                              title=f"{title} C")
    _add(db_session, a, b, c)
    _add(
        db_session,
        models.GameChoiceEdge(system_id=uuid.uuid4(), game_id=game.system_id,
                              from_node_id=a.system_id, to_node_id=b.system_id),
        models.GameChoiceMark(system_id=uuid.uuid4(), game_id=game.system_id,
                              user_id=user.id, node_id=b.system_id, done=True),
    )
    return group


_CHOICE_MODELS = (
    models.GameChoiceGroup,
    models.GameChoiceNode,
    models.GameChoiceEdge,
    models.GameChoiceMark,
)


def _game(db_session, franchise, name):
    return _add(
        db_session,
        models.Game(system_id=uuid.uuid4(), franchise_id=franchise.system_id,
                    game_name_en=name),
    )


def test_the_losers_choice_graph_with_its_groups_moves_to_a_survivor_without_one(
    owner_client, db_session, sample_franchise, owner_user
):
    keep = _game(db_session, sample_franchise, "Keep Choice Game")
    drop = _game(db_session, sample_franchise, "Drop Choice Game")
    group = _choice_graph(db_session, drop, owner_user, "Drop")

    _ok(_merge(owner_client, "game", keep.system_id, drop.system_id))

    db_session.expire_all()
    counts = {
        m.__name__: db_session.query(m).filter_by(game_id=keep.system_id).count()
        for m in _CHOICE_MODELS
    }
    assert counts == {
        "GameChoiceGroup": 1, "GameChoiceNode": 3, "GameChoiceEdge": 1, "GameChoiceMark": 1,
    }
    in_group = db_session.query(models.GameChoiceNode).filter_by(group_id=group.system_id).one()
    assert in_group.game_id == keep.system_id


def test_a_survivor_with_its_own_choice_graph_keeps_it_and_the_losers_goes(
    owner_client, db_session, sample_franchise, owner_user
):
    keep = _game(db_session, sample_franchise, "Keep Own Graph Game")
    drop = _game(db_session, sample_franchise, "Drop Own Graph Game")
    _choice_graph(db_session, keep, owner_user, "Keep")
    _choice_graph(db_session, drop, owner_user, "Drop")

    _ok(_merge(owner_client, "game", keep.system_id, drop.system_id))

    db_session.expire_all()
    titles = sorted(
        n.title for n in db_session.query(models.GameChoiceNode).filter_by(game_id=keep.system_id)
    )
    assert titles == ["Keep A", "Keep B", "Keep C"]
    groups = db_session.query(models.GameChoiceGroup).filter_by(game_id=keep.system_id).all()
    assert [g.name for g in groups] == ["Keep side quest"]
    for m in _CHOICE_MODELS:
        assert db_session.query(m).filter_by(game_id=drop.system_id).count() == 0
