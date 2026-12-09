"""
Every Add and Modify save is one request and one commit (D5): a media
entry with its credits, tags, cast, 待補充 mark and content labels; a
collection, franchise or series with its rating, mark and labels; a studio,
publisher, person or character with its rating. A refusal anywhere in the
request leaves nothing saved.

A refused request leaves its flushed rows in the test's session, which in
production would close without a commit; the tests roll the session back to
see what a fresh request would.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

from app import models


def _anime_body(franchise, **extra):
    return {
        "anime_name_en": "One Request Anime",
        "franchise_id": str(franchise.system_id),
        "airing_type": "TV",
        **extra,
    }


def _labels_of(db_session, entry_id):
    return {
        key
        for (key,) in db_session.query(models.ContentLabel.key)
        .join(
            models.MediaContentLabel,
            models.MediaContentLabel.label_id == models.ContentLabel.system_id,
        )
        .filter(models.MediaContentLabel.media_id == entry_id)
    }


# --- media entries ---------------------------------------------------------


def test_an_add_saves_the_media_entry_and_everything_it_carries_at_once(
    owner_client, db_session, sample_franchise, nsfw_label
):
    r = owner_client.post("/api/anime/", json=_anime_body(
        sample_franchise,
        credits={"studio": ["Brand New Studio Zq"]},
        cast=[{
            "new_character": {"key": "k1", "name_en": "Brand New Character Zq"},
            "role": "Main",
        }],
        needs_work={"flagged": True, "note": "covers"},
        content_labels=["nsfw"],
    ))
    assert r.status_code == 201, r.text
    entry_id = uuid.UUID(r.json()["system_id"])

    db_session.expire_all()
    studio = db_session.query(models.Studio).filter_by(name_en="Brand New Studio Zq").one()
    assert db_session.query(models.MediaCredit).filter_by(
        media_id=entry_id, studio_id=studio.system_id
    ).count() == 1
    character = db_session.query(models.Character).filter_by(
        name_en="Brand New Character Zq"
    ).one()
    assert db_session.query(models.CharacterCasting).filter_by(
        entry_id=entry_id, character_id=character.system_id
    ).count() == 1
    mark = db_session.query(models.NeedsWork).filter_by(media_id=entry_id).one()
    assert mark.note == "covers"
    assert "nsfw" in _labels_of(db_session, entry_id)


def test_a_refusal_after_the_media_entry_was_written_saves_nothing(
    owner_client, db_session, sample_franchise
):
    """The credits are written after the media entry; a role anime does not
    have refuses them, and the media entry and the new studio go too."""
    r = owner_client.post("/api/anime/", json=_anime_body(
        sample_franchise,
        credits={"studio": ["Never Saved Studio Zq"], "developer": ["Nobody"]},
    ))
    assert r.status_code == 422, r.text

    db_session.rollback()
    assert db_session.query(models.Anime).filter_by(
        anime_name_en="One Request Anime"
    ).count() == 0
    assert db_session.query(models.Studio).filter_by(
        name_en="Never Saved Studio Zq"
    ).count() == 0


def test_a_cast_refusal_creates_no_character(owner_client, db_session, sample_franchise):
    """A cast row naming a character that does not exist refuses the save;
    the new character on the row before it is not created either."""
    r = owner_client.post("/api/anime/", json=_anime_body(
        sample_franchise,
        cast=[
            {"new_character": {"key": "k1", "name_en": "Orphan Character Zq"}},
            {"character_id": str(uuid.uuid4())},
        ],
    ))
    assert r.status_code == 422, r.text

    db_session.rollback()
    assert db_session.query(models.Character).filter_by(
        name_en="Orphan Character Zq"
    ).count() == 0


def test_modify_puts_every_part_in_one_request(
    owner_client, db_session, sample_anime, nsfw_label
):
    r = owner_client.put(f"/api/anime/{sample_anime.system_id}", json={
        "anime_name_en": "Renamed By Put",
        "credits": {"studio": ["Put Studio Zq"]},
        "needs_work": {"flagged": True},
        "content_labels": ["nsfw"],
    })
    assert r.status_code == 200, r.text

    db_session.expire_all()
    assert db_session.get(models.Anime, sample_anime.system_id).anime_name_en == "Renamed By Put"
    assert db_session.query(models.Studio).filter_by(name_en="Put Studio Zq").count() == 1
    assert db_session.query(models.NeedsWork).filter_by(
        media_id=sample_anime.system_id
    ).count() == 1
    assert "nsfw" in _labels_of(db_session, sample_anime.system_id)


def test_modify_can_clear_the_needs_work_mark(owner_client, db_session, sample_anime):
    db_session.add(models.NeedsWork(media_id=sample_anime.system_id))
    db_session.commit()

    r = owner_client.put(
        f"/api/anime/{sample_anime.system_id}", json={"needs_work": {"flagged": False}}
    )
    assert r.status_code == 200, r.text
    db_session.expire_all()
    assert db_session.query(models.NeedsWork).filter_by(
        media_id=sample_anime.system_id
    ).count() == 0


def test_modify_refuses_a_media_entry_left_without_a_franchise(
    owner_client, db_session, sample_anime
):
    assert sample_anime.franchise_id is not None
    r = owner_client.put(f"/api/anime/{sample_anime.system_id}", json={"franchise_id": None})
    assert r.status_code == 422
    assert r.json()["detail"] == "Franchise is required."


def test_every_type_refuses_an_add_without_a_franchise(owner_client, franchise_for):
    """Movie and TV Show included. The mirror - the same body with its
    franchise - is accepted, so the refusal is the franchise's."""
    for route, name_field, media_type in [
        ("movies", "movie_name_en", "movie"),
        ("tv-shows", "tv_name_en", "tv-show"),
        ("h-comic", "h_comic_name_en", "h-comic"),
    ]:
        body = {name_field: f"No Franchise {route}"}
        if media_type == "h-comic":
            body["region"] = "JP"
        refused = owner_client.post(f"/api/{route}/", json=body)
        assert refused.status_code == 422, (route, refused.text)
        assert refused.json()["detail"] == "Franchise is required."
        body["franchise_id"] = str(franchise_for(media_type).system_id)
        accepted = owner_client.post(f"/api/{route}/", json=body)
        assert accepted.status_code == 201, (route, accepted.text)


def test_modify_runs_the_name_and_count_checks(owner_client, sample_anime):
    nameless = owner_client.put(f"/api/anime/{sample_anime.system_id}", json={
        "anime_name_en": None, "anime_name_cn": None, "anime_name_roman": None,
        "anime_name_jp": None, "anime_name_alt": None,
    })
    assert nameless.status_code == 422

    over = owner_client.put(
        f"/api/anime/{sample_anime.system_id}", json={"ep_total": 12, "ep_fin": 13}
    )
    assert over.status_code == 422


# --- collection, franchise, series -----------------------------------------


def test_a_collection_add_saves_its_rating_mark_and_labels_at_once(
    owner_client, db_session, nsfw_label
):
    r = owner_client.post("/api/collection/", json={
        "collection_name_en": "One Request Collection",
        "rating": {"my_rating": "A", "expectation": "High"},
        "needs_work": {"flagged": True},
        "content_labels": ["nsfw"],
    })
    assert r.status_code in (200, 201), r.text
    collection_id = uuid.UUID(r.json()["system_id"])

    db_session.expire_all()
    rating = db_session.query(models.UserRating).filter_by(collection_id=collection_id).one()
    assert (rating.my_rating, rating.expectation) == ("A", "High")
    assert db_session.query(models.NeedsWork).filter_by(collection_id=collection_id).count() == 1
    assert db_session.query(models.CollectionContentLabel).filter_by(
        collection_id=collection_id
    ).count() >= 1


def test_a_group_refusal_saves_nothing(owner_client, db_session):
    """An unknown expectation is refused by the request body itself."""
    r = owner_client.post("/api/franchise/", json={
        "franchise_name_en": "Never Saved Franchise Zq",
        "rating": {"expectation": "Sky High"},
    })
    assert r.status_code == 422
    db_session.rollback()
    assert db_session.query(models.Franchise).filter_by(
        franchise_name_en="Never Saved Franchise Zq"
    ).count() == 0


def test_a_nameless_franchise_add_is_a_plain_422(owner_client):
    r = owner_client.post("/api/franchise/", json={"franchise_type": "Anime"})
    assert r.status_code == 422
    assert "Database" not in r.json()["detail"]


def test_a_series_save_stamps_its_last_modified_time(
    owner_client, db_session, sample_series
):
    db_session.query(models.Series).filter_by(system_id=sample_series.system_id).update(
        {"updated_at": None}
    )
    db_session.commit()

    r = owner_client.put(
        f"/api/series/{sample_series.system_id}", json={"series_name_en": "Stamped"}
    )
    assert r.status_code == 200, r.text
    db_session.expire_all()
    assert db_session.get(models.Series, sample_series.system_id).updated_at is not None


def test_the_group_duplicate_warning_finds_a_shared_name(
    owner_client, sample_franchise, sample_collection, sample_series
):
    for route, column, held, own_id in [
        ("franchise", "franchise_name_en", "test  FRANCHISE", sample_franchise.system_id),
        ("collection", "collection_name_cn", "測試合集", sample_collection.system_id),
        ("series", "series_name_en", "Test Series", sample_series.system_id),
    ]:
        found = owner_client.post(
            f"/api/{route}/name-matches", json={"names": {column: held}}
        )
        assert found.status_code == 200, found.text
        assert [m["system_id"] for m in found.json()] == [str(own_id)]
        # Modify leaves the group being edited out.
        excluded = owner_client.post(
            f"/api/{route}/name-matches",
            json={"names": {column: held}, "exclude_id": str(own_id)},
        )
        assert excluded.json() == []


# --- studio, publisher, person, character ----------------------------------


def test_a_studio_add_naming_a_known_studio_is_refused(owner_client, db_session):
    known = models.Studio(name_en="Known Studio Zq")
    db_session.add(known)
    db_session.commit()

    r = owner_client.post("/api/studio/", json={"name_en": "known  studio zq"})
    assert r.status_code == 422
    assert f"(#{known.public_id})" in r.json()["detail"]

    matches = owner_client.post(
        "/api/studio/name-matches", json={"names": {"name_en": "KNOWN STUDIO ZQ"}}
    ).json()
    assert [m["system_id"] for m in matches] == [str(known.system_id)]

    fresh = owner_client.post("/api/studio/", json={"name_en": "Unknown Studio Zq"})
    assert fresh.status_code == 200, fresh.text


def test_a_person_add_naming_a_known_person_is_refused(owner_client, db_session):
    db_session.add(models.Person(name_jp="Known Person Zq"))
    db_session.commit()
    r = owner_client.post("/api/person/", json={"name_en": "Known Person Zq"})
    assert r.status_code == 422
    assert db_session.query(models.Person).count() == 1


def test_a_credit_typed_into_a_media_entry_still_finds_the_known_studio(
    owner_client, db_session, sample_anime
):
    known = models.Studio(name_en="Credited Studio Zq")
    db_session.add(known)
    db_session.commit()
    r = owner_client.put(f"/api/anime/{sample_anime.system_id}", json={
        "credits": {"studio": ["credited studio zq"]},
    })
    assert r.status_code == 200, r.text
    assert db_session.query(models.Studio).filter_by(name_en="Credited Studio Zq").count() == 1


def test_a_studio_add_saves_its_rating_at_once(owner_client, db_session):
    r = owner_client.post("/api/studio/", json={
        "name_en": "Rated Studio Zq", "rating": {"my_rating": "B"},
    })
    assert r.status_code == 200, r.text
    studio_id = uuid.UUID(r.json()["system_id"])
    db_session.expire_all()
    assert db_session.query(models.UserRating).filter_by(
        studio_id=studio_id
    ).one().my_rating == "B"


def test_an_entity_refuses_an_expectation(owner_client, db_session):
    r = owner_client.post("/api/publisher/", json={
        "name_en": "Expectant Publisher Zq", "rating": {"expectation": "High"},
    })
    assert r.status_code == 422
    db_session.rollback()
    assert db_session.query(models.Publisher).filter_by(
        name_en="Expectant Publisher Zq"
    ).count() == 0


def test_a_tag_value_held_for_other_types_is_widened_to_this_one(
    owner_client, db_session, sample_anime
):
    """A value the vocabulary holds for manga only is not a second option:
    the anime's save offers it on anime too. The mirror - an unscoped value -
    stays unscoped, since a scope would narrow it."""
    scoped = models.SystemOption(category="Genre Sub", value="Widened Zq")
    scoped.scopes = [models.SystemOptionScope(scope="manga")]
    everywhere = models.SystemOption(category="Genre Sub", value="Everywhere Zq")
    db_session.add_all([scoped, everywhere])
    db_session.commit()

    r = owner_client.put(f"/api/anime/{sample_anime.system_id}", json={
        "tags": {"genre_sub": ["widened zq", "Everywhere Zq"]},
    })
    assert r.status_code == 200, r.text

    db_session.expire_all()
    assert db_session.query(models.SystemOption).filter_by(category="Genre Sub").filter(
        models.SystemOption.value.ilike("widened zq")
    ).count() == 1
    assert {"manga", "anime"} <= {s.scope for s in db_session.get(
        models.SystemOption, scoped.system_id
    ).scopes}
    assert db_session.get(models.SystemOption, everywhere.system_id).scopes == []


def test_a_patch_that_clears_the_franchise_is_refused(owner_client, franchise_for, db_session):
    """The tracker's PATCH may not leave a media entry without a franchise;
    the mirror PATCH that does not name it is accepted."""
    created = owner_client.post(
        "/api/anime/",
        json={"anime_name_en": "Patch Me", "franchise_id": str(franchise_for("anime").system_id)},
    )
    assert created.status_code == 201, created.text
    entry_id = created.json()["system_id"]

    refused = owner_client.patch(f"/api/anime/{entry_id}", json={"franchise_id": None})
    assert refused.status_code == 422
    assert refused.json()["detail"] == "Franchise is required."

    kept = owner_client.patch(f"/api/anime/{entry_id}", json={"anime_name_cn": "補"})
    assert kept.status_code == 200, kept.text
    assert kept.json()["franchise_id"] is not None


# --- The Related box is saved by the record's Save (P1, D5) ---------------


def _relations_of(db_session, model, owner_column, owner_id):
    db_session.expire_all()
    return db_session.query(model).filter(getattr(model, owner_column) == owner_id).all()


def test_a_franchise_put_writes_its_related_list(owner_client, db_session, franchise_for):
    from app import models

    one = franchise_for("anime")
    other = franchise_for("manga")
    r = owner_client.put(
        f"/api/franchise/{one.system_id}",
        json={
            "franchise_name_en": one.franchise_name_en,
            "related": [{"id": str(other.system_id), "remark": "spin-off"}],
        },
    )
    assert r.status_code == 200, r.text
    rows = _relations_of(db_session, models.FranchiseRelation, "franchise_id", one.system_id)
    assert [(row.related_franchise_id, row.remark) for row in rows] == [
        (other.system_id, "spin-off")
    ]
    # The other side's row comes with it.
    assert _relations_of(db_session, models.FranchiseRelation, "franchise_id", other.system_id)


def test_a_refused_franchise_put_writes_no_relation(owner_client, db_session, franchise_for):
    from app import models

    one = franchise_for("anime")
    other = franchise_for("manga")
    r = owner_client.put(
        f"/api/franchise/{one.system_id}",
        json={
            "franchise_name_en": None,
            "franchise_name_cn": None,
            "franchise_name_roman": None,
            "franchise_name_jp": None,
            "franchise_name_alt": None,
            "related": [{"id": str(other.system_id)}],
        },
    )
    assert r.status_code == 422
    db_session.rollback()
    assert _relations_of(db_session, models.FranchiseRelation, "franchise_id", one.system_id) == []


def test_a_studio_put_writes_its_related_companies(owner_client, db_session):
    from app import models

    studio = owner_client.post("/api/studio/", json={"name_en": "Rel Studio"}).json()
    publisher = owner_client.post("/api/publisher/", json={"name_en": "Rel Pub"}).json()
    r = owner_client.put(
        f"/api/studio/{studio['system_id']}",
        json={
            "name_en": "Rel Studio",
            "related": [{"kind": "publisher", "id": publisher["system_id"]}],
        },
    )
    assert r.status_code == 200, r.text
    db_session.expire_all()
    assert db_session.query(models.CompanyRelation).count() == 2


def test_a_relation_to_an_unknown_record_refuses_the_whole_save(owner_client, db_session):
    from uuid import uuid4

    studio = owner_client.post("/api/studio/", json={"name_en": "Kept Name"}).json()
    r = owner_client.put(
        f"/api/studio/{studio['system_id']}",
        json={"name_en": "Changed Name", "related": [{"kind": "studio", "id": str(uuid4())}]},
    )
    assert r.status_code == 422
    db_session.rollback()
    assert owner_client.get(f"/api/studio/{studio['system_id']}").json()["name_en"] == "Kept Name"
