"""
The derivation parts a save, a pipeline and Calculate All share: Tag
scopes as a tag is written, Completion agreement, the Anime Movie ONA
dates, the Labels part of one type's Sync, Sync Cast's person roles, and
Calculate All keeping a failed step's changes out.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services import calculation
from app.services.domain.anime_movie import align_ona_dates
from app.services.domain.completion_agreement import agree_completion
from app.services.domain.content_labels import label_keys_for_entry
from app.services.domain.credits import replace_tags, resolve_option
from app.services.domain.person_roles import grant_credited_roles
from app.utils.credit_roles import TAG_FIELDS

# ---------------------------------------------------------------- tag scopes


def _scopes(db, option):
    return sorted(
        s for (s,) in db.query(models.SystemOptionScope.scope).filter_by(
            option_id=option.system_id
        )
    )


def test_a_scoped_tag_written_gains_the_media_entrys_type(db_session, sample_anime):
    category = TAG_FIELDS["genre_main"].category
    scoped = resolve_option(db_session, category, "Zvornik Scoped")
    unscoped = resolve_option(db_session, category, "Zvornik Unscoped")
    db_session.add(models.SystemOptionScope(option_id=scoped.system_id, scope="manga"))
    db_session.flush()

    replace_tags(
        db_session, sample_anime.system_id, "genre_main",
        ["Zvornik Scoped", "Zvornik Unscoped"],
    )

    assert _scopes(db_session, scoped) == ["anime", "manga"]
    # The mirror: an unscoped value is offered everywhere, and stays so.
    assert _scopes(db_session, unscoped) == []


# ------------------------------------------------------- completion agreement


def test_completed_below_the_total_has_its_counter_set_to_the_total(
    db_session, sample_anime, owner_user
):
    row = db_session.query(models.UserMediaList).filter_by(
        media_id=sample_anime.system_id, user_id=owner_user.id
    ).one()
    row.ep_fin, row.time_fin = 5, "10:00"
    db_session.flush()

    agree_completion(db_session, "anime", sample_anime, editors=frozenset())

    assert row.ep_fin == 12
    assert row.time_fin is None


def test_completed_commentary_is_not_raised_to_the_total(
    db_session, sample_anime, owner_user
):
    row = db_session.query(models.UserMediaList).filter_by(
        media_id=sample_anime.system_id, user_id=owner_user.id
    ).one()
    row.status, row.ep_fin = "Completed (解說)", 5
    db_session.flush()

    agree_completion(db_session, "anime", sample_anime, editors=frozenset())

    assert row.ep_fin == 5


def test_a_row_at_the_total_becomes_completed_with_no_date(
    db_session, sample_anime, owner_user
):
    row = db_session.query(models.UserMediaList).filter_by(
        media_id=sample_anime.system_id, user_id=owner_user.id
    ).one()
    row.status, row.ep_fin, row.completed_at = "Active Watching", 12, None
    db_session.flush()

    agree_completion(db_session, "anime", sample_anime, editors=frozenset())

    assert row.status == "Completed"
    assert row.completed_at is None


def test_no_known_total_skips_the_counter_parts(db_session, sample_anime, owner_user):
    sample_anime.ep_total = None
    row = db_session.query(models.UserMediaList).filter_by(
        media_id=sample_anime.system_id, user_id=owner_user.id
    ).one()
    row.status, row.ep_fin = "Active Watching", 40
    db_session.flush()

    agree_completion(db_session, "anime", sample_anime, editors=frozenset())

    assert row.status == "Active Watching"


# ------------------------------------------------------------------ ONA dates


@pytest.mark.parametrize("jp,tw,expected", [
    ("2020-01-01", None, ("2020-01-01", "2020-01-01")),
    ("2020-01-01", "2020-02-02", ("2020-02-02", "2020-02-02")),
])
def test_an_ona_has_one_release_date(jp, tw, expected):
    film = models.AnimeMovies(release_type="ONA", release_date_jp=jp, release_date_tw=tw)
    align_ona_dates(film)
    assert (film.release_date_jp, film.release_date_tw) == expected


def test_a_cinema_release_keeps_its_two_dates():
    film = models.AnimeMovies(
        release_type="Cinema", release_date_jp="2020-01-01", release_date_tw="2020-02-02"
    )
    align_ona_dates(film)
    assert (film.release_date_jp, film.release_date_tw) == ("2020-01-01", "2020-02-02")


# --------------------------------------------------------------------- labels


def test_one_types_sync_labels_its_own_type_only(db_session):
    hentai = models.Hentai(hentai_name_cn="Zvornik Unlabelled Hentai")
    h_comic = models.HComic(h_comic_name_cn="Zvornik Unlabelled H-Comic")
    db_session.add_all([hentai, h_comic])
    db_session.flush()

    calculation.run_sync_hentai(db_session)

    assert label_keys_for_entry(db_session, hentai.system_id) == ["hentai", "nsfw"]
    assert "h-comic" not in label_keys_for_entry(db_session, h_comic.system_id)


# ----------------------------------------------------------------- Sync Cast


def test_sync_cast_adds_each_credits_role_for_its_media_type(db_session, sample_anime):
    person = models.Person(system_id=uuid.uuid4(), name_en="Zvornik Director")
    db_session.add(person)
    db_session.flush()
    db_session.add(models.PersonRole(person_id=person.system_id, role="director", scope=None))
    db_session.add(models.PersonRole(person_id=person.system_id, role="writer", scope="manga"))
    db_session.add(models.MediaCredit(
        media_id=sample_anime.system_id, role="director", person_id=person.system_id,
    ))
    db_session.flush()

    assert grant_credited_roles(db_session) >= 1

    held = {
        (r.role, r.scope)
        for r in db_session.query(models.PersonRole).filter_by(person_id=person.system_id)
    }
    # The unscoped row gives way to the scoped one; the role it had stays.
    assert held == {("director", "anime"), ("writer", "manga")}


# ------------------------------------------------------- Calculate All steps


def test_a_failed_calculate_step_keeps_none_of_its_changes(db_session, monkeypatch):
    """The step's earlier writes are rolled back with it, and the steps
    before it stay."""
    marker = models.Franchise(franchise_type="Anime", franchise_name_en="Zvornik Kept")

    def first_step(db):
        db.add(marker)
        db.flush()
        return {"counts": {}}

    def half_done(db):
        db.add(models.Franchise(franchise_type="Anime", franchise_name_en="Zvornik Lost"))
        db.flush()
        raise RuntimeError("half done")

    monkeypatch.setattr(calculation, "run_read_ids_from_links", first_step)
    monkeypatch.setattr(calculation, "run_post_processing", half_done)

    with pytest.raises(RuntimeError):
        calculation.run_calculate_all(db_session)

    names = {
        n for (n,) in db_session.query(models.Franchise.franchise_name_en).filter(
            models.Franchise.franchise_name_en.like("Zvornik %")
        )
    }
    assert names == {"Zvornik Kept"}
