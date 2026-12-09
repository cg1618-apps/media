"""
API integration tests for /api/search — the cross-type search endpoint.

Covers the behaviour the frontend used to implement by downloading every table
and filtering in JS: punctuation-insensitive matching, scope narrowing,
franchise expansion, and seasonal search.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from tests.api.conftest import nsfw_label  # noqa: F401


@pytest.fixture
def punctuated_anime(db_session, sample_franchise):
    """An entry whose title only matches once punctuation is normalised away."""
    a = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Re:Zero - Starting Life",
        airing_type="TV",
    )
    db_session.add(a)
    db_session.flush()
    return a


@pytest.fixture
def sample_seasonal(db_session, owner_user):
    # A seasonal row belongs to a user from Step 3 on: this one is the admin's.
    s = models.Seasonal(user_id=owner_user.id, seasonal="WIN 2026")
    db_session.add(s)
    db_session.flush()
    return s


def ids(payload, bucket):
    return [row["system_id"] for row in payload["results"][bucket]]


class TestQueryHandling:
    def test_returns_all_buckets(self, guest_reader, sample_anime):
        payload = guest_reader.get("/api/search/?q=Test").json()
        for key in (
            "collection", "franchise", "series", "anime", "anime-movie",
            "movie", "tv-show", "cartoon", "manga", "book", "comic", "seasonal",
            "person", "studio",
        ):
            assert key in payload["results"]

    def test_blank_query_returns_empty_buckets(self, guest_reader, sample_anime):
        payload = guest_reader.get("/api/search/?q=  ").json()
        assert all(rows == [] for rows in payload["results"].values())

    def test_no_match_returns_empty(self, guest_reader, sample_anime):
        payload = guest_reader.get("/api/search/?q=ZZZNoMatch").json()
        assert ids(payload, "anime") == []

    def test_matches_are_case_insensitive(self, guest_reader, sample_anime):
        payload = guest_reader.get("/api/search/?q=test+anime").json()
        assert str(sample_anime.system_id) in ids(payload, "anime")

    def test_percent_is_not_a_wildcard(self, guest_reader, sample_anime):
        """A literal % must not match everything."""
        payload = guest_reader.get("/api/search/?q=%25%25%25").json()
        assert ids(payload, "anime") == []


class TestNormalisation:
    def test_spaces_match_across_punctuation(self, guest_reader, punctuated_anime):
        """'re zero' finds 'Re:Zero' — the cleanString rule, now in SQL."""
        payload = guest_reader.get("/api/search/?q=re+zero").json()
        assert str(punctuated_anime.system_id) in ids(payload, "anime")

    def test_punctuation_in_query_is_ignored(self, guest_reader, punctuated_anime):
        payload = guest_reader.get("/api/search/?q=re%3Azero").json()
        assert str(punctuated_anime.system_id) in ids(payload, "anime")

    def test_matches_across_a_hyphen(self, guest_reader, punctuated_anime):
        payload = guest_reader.get("/api/search/?q=zerostarting").json()
        assert str(punctuated_anime.system_id) in ids(payload, "anime")


class TestScope:
    def test_scope_narrows_to_one_type(self, guest_reader, sample_anime, sample_franchise):
        payload = guest_reader.get("/api/search/?q=Test&scope=franchise").json()
        assert str(sample_franchise.system_id) in ids(payload, "franchise")
        assert ids(payload, "anime") == []

    def test_scope_all_searches_every_type(self, guest_reader, sample_anime, sample_franchise):
        payload = guest_reader.get("/api/search/?q=Test&scope=all").json()
        assert str(sample_anime.system_id) in ids(payload, "anime")
        assert str(sample_franchise.system_id) in ids(payload, "franchise")

    def test_unknown_scope_is_rejected(self, guest_reader):
        assert guest_reader.get("/api/search/?q=Test&scope=nonsense").status_code == 422


class TestFranchiseExpansion:
    def test_franchise_match_pulls_in_its_anime(self, db_session, guest_reader, sample_franchise):
        """An anime whose own name does not match still surfaces via its franchise."""
        a = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            anime_name_en="Totally Unrelated Title",
            airing_type="TV",
        )
        db_session.add(a)
        db_session.flush()
        payload = guest_reader.get("/api/search/?q=Test+Franchise&scope=all").json()
        assert str(a.system_id) in ids(payload, "anime")

    def test_no_expansion_when_scope_is_anime(self, db_session, guest_reader, sample_franchise):
        a = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            anime_name_en="Totally Unrelated Title",
            airing_type="TV",
        )
        db_session.add(a)
        db_session.flush()
        payload = guest_reader.get("/api/search/?q=Test+Franchise&scope=anime").json()
        assert str(a.system_id) not in ids(payload, "anime")

    def test_the_response_carries_no_related_franchises(
        self, guest_reader, sample_anime, sample_franchise
    ):
        """The anime results' franchises fed the search page's filter pills,
        which are gone. Load-bearing: the matched anime HAS a franchise, so
        the key's absence is not an anime with nothing to relate to."""
        payload = guest_reader.get("/api/search/?q=Test+Anime&scope=all").json()
        assert str(sample_anime.system_id) in ids(payload, "anime")
        assert sample_anime.franchise_id == sample_franchise.system_id
        assert "related_franchises" not in payload


class TestSeasonal:
    def test_seasonal_is_searchable(self, owner_client, sample_seasonal):
        payload = owner_client.get("/api/search/?q=WIN+2026").json()
        assert [s["seasonal"] for s in payload["results"]["seasonal"]] == ["WIN 2026"]

    def test_seasonal_normalises_like_the_rest(self, owner_client, sample_seasonal):
        payload = owner_client.get("/api/search/?q=win2026").json()
        assert [s["seasonal"] for s in payload["results"]["seasonal"]] == ["WIN 2026"]

    def test_the_bucket_is_empty_for_another_searcher(
        self, guest_reader, sample_seasonal
    ):
        # A season's counters and rating belong to one account, so a searcher
        # who is not that account finds none of them.
        payload = guest_reader.get("/api/search/?q=WIN+2026").json()
        assert payload["results"]["seasonal"] == []


class TestLimits:
    def test_limit_caps_each_bucket(self, db_session, guest_reader, sample_franchise):
        for i in range(5):
            db_session.add(
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en=f"Limited Anime {i}",
                    airing_type="TV",
                )
            )
        db_session.flush()
        payload = guest_reader.get("/api/search/?q=Limited+Anime&scope=anime&limit=2").json()
        assert len(ids(payload, "anime")) == 2


class TestStaff:
    """People, studios and publishers are searchable."""

    @pytest.fixture
    def studio(self, db_session):
        s = models.Studio(system_id=uuid.uuid4(), name_en="Studio Ghibli")
        db_session.add(s)
        db_session.flush()
        return s

    @pytest.fixture
    def jp_person(self, db_session):
        """Named only in Japanese — found by that column or not at all."""
        p = models.Person(system_id=uuid.uuid4(), name_jp="宮崎駿")
        db_session.add(p)
        db_session.flush()
        return p

    def test_person_is_searchable(self, guest_reader, person):
        payload = guest_reader.get("/api/search/?q=Test+Person").json()
        assert str(person.system_id) in ids(payload, "person")

    def test_studio_is_searchable(self, guest_reader, studio):
        payload = guest_reader.get("/api/search/?q=ghibli").json()
        assert str(studio.system_id) in ids(payload, "studio")

    def test_any_name_column_matches(self, guest_reader, jp_person):
        payload = guest_reader.get("/api/search/?q=%E5%AE%AE%E5%B4%8E").json()
        assert str(jp_person.system_id) in ids(payload, "person")

    def test_scope_narrows_to_person(self, guest_reader, person, sample_anime):
        payload = guest_reader.get("/api/search/?q=Test&scope=person").json()
        assert str(person.system_id) in ids(payload, "person")
        assert ids(payload, "anime") == []

    def test_rows_carry_display_name_and_roles(self, db_session, guest_reader, person):
        db_session.add(
            models.PersonRole(person_id=person.system_id, role="director", scope="anime")
        )
        db_session.flush()
        row = next(
            r
            for r in guest_reader.get("/api/search/?q=Test+Person").json()["results"]["person"]
            if r["system_id"] == str(person.system_id)
        )
        assert row["display_name"] == "Test Person"
        assert row["roles"] == [{"role": "director", "scope": "anime"}]

    def test_credit_count_is_attached(self, db_session, guest_reader, studio, sample_anime):
        db_session.add(
            models.MediaCredit(
                system_id=uuid.uuid4(),
                media_id=sample_anime.system_id,
                role="studio",
                studio_id=studio.system_id,
            )
        )
        db_session.flush()
        row = next(
            r
            for r in guest_reader.get("/api/search/?q=ghibli").json()["results"]["studio"]
            if r["system_id"] == str(studio.system_id)
        )
        assert row["credit_count"] == 1



class TestCharacters:
    """
    Characters are searched only when the caller opts in with
    `characters=true` - the search page does, the nav dropdown does not.

    The refusal test needs `nsfw_label` on the entry the character is cast
    on: the safe mode's hidden label set is EMPTY in a fresh database, so
    without it the character would be "hidden" by nothing and the test would
    pass vacuously. The admin mirror proves the gate did the refusing.
    """

    @pytest.fixture
    def labelled_anime(self, db_session, sample_franchise, nsfw_label):
        entry = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            anime_name_en="Zvornik Search Hidden Anime",
            airing_type="TV",
        )
        db_session.add(entry)
        db_session.flush()
        db_session.add(
            models.MediaContentLabel(
                system_id=uuid.uuid4(),
                media_id=entry.system_id,
                label_id=nsfw_label.system_id,
            )
        )
        db_session.flush()
        return entry

    def test_absent_by_default(self, guest_reader, character):
        """The default response - the nav dropdown's - has no character key."""
        assert "character" not in guest_reader.get("/api/search/?q=Ichika").json()["results"]

    def test_character_is_not_a_scope(self, guest_reader, character):
        assert guest_reader.get("/api/search/?q=Ichika&scope=character").status_code == 422

    def test_present_when_opted_in(self, guest_reader, character):
        payload = guest_reader.get("/api/search/?q=Ichika&characters=true").json()
        assert ids(payload, "character") == [str(character.system_id)]

    def test_any_name_column_matches_normalised(self, guest_reader, db_session):
        c = models.Character(system_id=uuid.uuid4(), name_jp="Ri:Zero Chan")
        db_session.add(c)
        db_session.flush()
        payload = guest_reader.get("/api/search/?q=rizero&characters=true").json()
        assert ids(payload, "character") == [str(c.system_id)]

    def test_exact_match_first(self, guest_reader, db_session):
        longer = models.Character(system_id=uuid.uuid4(), name_en="Aaa Yuki Zz")
        exact = models.Character(system_id=uuid.uuid4(), name_en="Yuki")
        db_session.add_all([longer, exact])
        db_session.flush()
        payload = guest_reader.get("/api/search/?q=yuki&characters=true").json()
        assert ids(payload, "character")[0] == str(exact.system_id)

    def test_rows_carry_what_the_card_needs(
        self, guest_reader, db_session, character, sample_anime
    ):
        db_session.add(
            models.CharacterCasting(
                character_id=character.system_id,
                media_type="anime",
                entry_id=sample_anime.system_id,
            )
        )
        db_session.flush()
        row = guest_reader.get("/api/search/?q=Ichika&characters=true").json()["results"][
            "character"
        ][0]
        assert row["display_name"] == "Ichika"
        assert row["casting_count"] == 1
        assert row["public_id"] == character.public_id
        assert "display_photo_file" in row

    def test_limit_caps_the_bucket(self, guest_reader, db_session):
        db_session.add_all(
            [models.Character(system_id=uuid.uuid4(), name_en=f"Limitchar {i}") for i in range(3)]
        )
        db_session.flush()
        payload = guest_reader.get("/api/search/?q=limitchar&characters=true&limit=2").json()
        assert len(payload["results"]["character"]) == 2

    def test_a_scoped_search_leaves_the_bucket_empty(self, guest_reader, character):
        payload = guest_reader.get("/api/search/?q=Ichika&scope=person&characters=true").json()
        assert payload["results"]["character"] == []

    def test_a_character_cast_only_on_hidden_entries_is_excluded(
        self, guest_reader, owner_client, db_session, labelled_anime, character
    ):
        db_session.add(
            models.CharacterCasting(
                character_id=character.system_id,
                media_type="anime",
                entry_id=labelled_anime.system_id,
            )
        )
        db_session.flush()
        url = "/api/search/?q=Ichika&characters=true"
        assert str(character.system_id) not in ids(guest_reader.get(url).json(), "character")
        # The mirror: the unrestricted admin sees the same character.
        assert str(character.system_id) in ids(owner_client.get(url).json(), "character")


class TestGameAndPublisherBuckets:
    """
    Every SearchableType must have a SearchBuckets field.

    A type the service searches but the response model does not declare is
    dropped silently on the way out, and the frontend indexes buckets by type
    with no translation table - so the missing key reads as `undefined` and
    crashes the results page on `.length`. That is exactly how `game` and
    `publisher` shipped broken.
    """

    def test_every_searchable_type_has_a_bucket(self):
        from app.routers.search import SearchBuckets
        from app.services.domain.search import SEARCHABLE_BY_KEY

        declared = {
            f.alias or name
            for name, f in SearchBuckets.model_fields.items()
        }
        missing = set(SEARCHABLE_BY_KEY) - declared
        assert not missing, f"searchable but undeclared: {sorted(missing)}"

    def test_games_are_searchable(self, guest_reader, db_session, sample_franchise):
        game = models.Game(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            game_name_en="Elden Ring",
            game_name_cn="艾爾登法環",
        )
        db_session.add(game)
        db_session.flush()

        body = guest_reader.get("/api/search/?q=elden").json()
        assert [g["system_id"] for g in body["results"]["game"]] == [str(game.system_id)]

    def test_game_scope_narrows_to_games(self, guest_reader, db_session, sample_franchise, sample_anime):
        db_session.add(
            models.Game(
                system_id=uuid.uuid4(),
                franchise_id=sample_franchise.system_id,
                game_name_en="Test Entry",
            )
        )
        db_session.flush()
        body = guest_reader.get("/api/search/?q=test&scope=game").json()
        assert body["results"]["game"]
        assert body["results"]["anime"] == []

    def test_publishers_are_searchable(self, guest_reader, db_session):
        pub = models.Publisher(system_id=uuid.uuid4(), name_en="Bandai Namco")
        db_session.add(pub)
        db_session.flush()

        body = guest_reader.get("/api/search/?q=bandai").json()
        assert [p["system_id"] for p in body["results"]["publisher"]] == [str(pub.system_id)]


class TestPersonalFields:
    """A search card is the same card a library shows, so it needs the same
    per-viewer fields: the status and progress live on user_media_list and
    have to be attached, or every result reads as an untouched entry."""

    @pytest.fixture
    def tracked_anime(self, owner_client, franchise_for):
        created = owner_client.post(
            "/api/anime/",
            json={
                "anime_name_en": "Tracked Sentinel",
                "airing_type": "TV",
                "franchise_id": str(franchise_for("anime").system_id),
            },
        ).json()
        response = owner_client.patch(
            f"/api/anime/{created['system_id']}",
            json={"watching_status": "Active Watching", "ep_fin": 3},
        )
        assert response.status_code == 200, response.text
        return created["system_id"]

    def _row(self, client, system_id):
        payload = client.get("/api/search/?q=Tracked+Sentinel").json()
        return next(r for r in payload["results"]["anime"] if r["system_id"] == system_id)

    def test_search_carries_the_viewers_status_and_progress(self, owner_client, tracked_anime):
        row = self._row(owner_client, tracked_anime)
        assert row["watching_status"] == "Active Watching"
        assert row["ep_fin"] == 3

    def test_search_row_matches_the_list_row(self, owner_client, tracked_anime):
        listed = next(
            r for r in owner_client.get("/api/anime/").json() if r["system_id"] == tracked_anime
        )
        searched = self._row(owner_client, tracked_anime)
        for field in ("watching_status", "ep_fin", "my_rating", "sources"):
            assert searched.get(field) == listed.get(field), field

    def test_a_stranger_sees_no_status(self, owner_client, guest_reader, tracked_anime):
        # The mirror case, on the same row that carries a status for its
        # owner: another account's search must not be shown it. That account
        # has no list row, so it reads the type's default, not the owner's.
        row = self._row(guest_reader, tracked_anime)
        assert row["watching_status"] != "Active Watching"
        assert row["ep_fin"] != 3
