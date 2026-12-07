"""
API integration tests for /api/order endpoints.

Orders are named, ordered, cross-media-type viewing guides owned by a
Franchise or a Collection.
Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_anime_movie(db_session, sample_franchise, list_row):
    m = models.AnimeMovies(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_movie_name_en="Test Anime Movie",
    )
    db_session.add(m)
    db_session.flush()
    list_row(m, status="Completed")
    return m


@pytest.fixture
def sample_list(db_session, sample_franchise):
    lst = models.OrderList(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        list_name="Chronological",
        list_type="Chronological",
        is_default=True,
    )
    db_session.add(lst)
    db_session.flush()
    return lst


@pytest.fixture
def sample_items(db_session, sample_list, sample_anime, sample_anime_movie):
    """A three-step split run: anime ep 1-10 -> movie -> anime ep 11-12."""
    items = [
        models.OrderItem(
            system_id=uuid.uuid4(),
            list_id=sample_list.system_id,
            position=1.0,
            media_type="anime",
            entry_id=sample_anime.system_id,
            ep_start=1,
            ep_end=10,
        ),
        models.OrderItem(
            system_id=uuid.uuid4(),
            list_id=sample_list.system_id,
            position=2.0,
            media_type="anime-movie",
            entry_id=sample_anime_movie.system_id,
            importance="Optional",
            note="Optional side story",
        ),
        models.OrderItem(
            system_id=uuid.uuid4(),
            list_id=sample_list.system_id,
            position=3.0,
            media_type="anime",
            entry_id=sample_anime.system_id,
            ep_start=11,
            ep_end=12,
        ),
    ]
    db_session.add_all(items)
    db_session.flush()
    return items


@pytest.fixture
def orderable_franchise(db_session, sample_franchise, sample_anime):
    """
    sample_franchise plus a second entry. A release order is refused below two
    entries, so every test that creates one needs this rather than a lone anime.
    """
    db_session.add(
        models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            anime_name_en="Second Entry",
            airing_type="TV",
            release_date_jp="2005",
        )
    )
    db_session.flush()
    return sample_franchise


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------


class TestGetOrderLists:
    def test_returns_200_and_list(self, client, sample_list):
        response = client.get("/api/order/lists")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_created_list_appears(self, client, sample_list):
        ids = [row["system_id"] for row in client.get("/api/order/lists").json()]
        assert str(sample_list.system_id) in ids

    def test_franchise_filter_matches(self, client, sample_list, sample_franchise):
        response = client.get(
            f"/api/order/lists?franchise_id={sample_franchise.system_id}"
        )
        assert len(response.json()) == 1

    def test_franchise_filter_excludes_other_owners(self, client, sample_list):
        response = client.get(f"/api/order/lists?franchise_id={uuid.uuid4()}")
        assert response.json() == []

    def test_item_count_is_reported(self, client, sample_list, sample_items):
        response = client.get("/api/order/lists")
        row = next(
            r for r in response.json() if r["system_id"] == str(sample_list.system_id)
        )
        assert row["item_count"] == 3


class TestGetOrderDetail:
    def test_nonexistent_id_returns_404(self, client):
        assert client.get(f"/api/order/lists/{uuid.uuid4()}").status_code == 404

    def test_items_come_back_in_position_order(self, client, sample_list, sample_items):
        data = client.get(f"/api/order/lists/{sample_list.system_id}").json()
        assert [i["position"] for i in data["items"]] == [1.0, 2.0, 3.0]

    def test_items_are_resolved_to_display_data(
        self, owner_client, sample_list, sample_items, sample_anime
    ):
        # owner_client: `status` comes off the caller's own list row, and a
        # logged-out visitor has no list to read it from.
        data = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()
        first = data["items"][0]
        assert first["missing"] is False
        assert first["display_name"] == "Test Anime"
        assert first["status"] == "Completed"
        assert first["total_episodes"] == 12

    def test_same_entry_can_appear_twice_with_different_ranges(
        self, client, sample_list, sample_items, sample_anime
    ):
        """The split-run case: A ep 1-10 -> B -> A ep 11-12."""
        items = client.get(f"/api/order/lists/{sample_list.system_id}").json()[
            "items"
        ]
        anime_steps = [i for i in items if i["entry_id"] == str(sample_anime.system_id)]
        assert len(anime_steps) == 2
        assert (anime_steps[0]["ep_start"], anime_steps[0]["ep_end"]) == (1, 10)
        assert (anime_steps[1]["ep_start"], anime_steps[1]["ep_end"]) == (11, 12)

    def test_ep_special_is_resolved_onto_the_step(
        self, client, db_session, sample_franchise, sample_list, list_row
    ):
        """ep_special "0" is a real episode number, not an absent value."""
        anime = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            anime_name_en="Episode Zero",
            airing_type="Special",
            ep_special="0",
        )
        db_session.add(anime)
        db_session.flush()
        list_row(anime, status="Completed")
        db_session.add(
            models.OrderItem(
                system_id=uuid.uuid4(),
                list_id=sample_list.system_id,
                position=1.0,
                media_type="anime",
                entry_id=anime.system_id,
            )
        )
        db_session.flush()

        items = client.get(f"/api/order/lists/{sample_list.system_id}").json()[
            "items"
        ]
        assert items[0]["ep_special"] == "0"

    def test_importance_and_note_survive(self, client, sample_list, sample_items):
        items = client.get(f"/api/order/lists/{sample_list.system_id}").json()[
            "items"
        ]
        assert items[1]["importance"] == "Optional"
        assert items[1]["note"] == "Optional side story"
        # An unmarked step reads back as Normal, not as null.
        assert items[0]["importance"] == "Normal"

    def test_an_entryless_step_is_flagged_not_dropped(
        self, client, db_session, sample_list
    ):
        """
        A step can no longer point at an entry that does not exist - media_id
        is a real FK - but it can still point at nothing at all, which is what
        the m0c5worder migration left pre-existing orphans as. Such a step is
        still rendered, flagged, rather than silently dropped from the list.
        """
        db_session.add(
            models.OrderItem(
                system_id=uuid.uuid4(),
                list_id=sample_list.system_id,
                position=1.0,
                entry_id=None,
            )
        )
        db_session.flush()

        items = client.get(f"/api/order/lists/{sample_list.system_id}").json()[
            "items"
        ]
        assert len(items) == 1
        assert items[0]["missing"] is True
        assert items[0]["display_name"] is None

    def test_deleting_the_entry_takes_its_step_with_it(
        self, client, db_session, sample_list
    ):
        """
        media_id CASCADEs, unlike quote's SET NULL: a step is almost pure
        pointer - ep_start, ep_end and position only mean something relative to
        an entry - so an entry-less step would be a blank row in a curated list.
        """
        from sqlalchemy import text

        anime = models.Anime(anime_name_cn="會被刪除的")
        db_session.add(anime)
        db_session.flush()
        sid = anime.system_id
        db_session.add(
            models.OrderItem(
                system_id=uuid.uuid4(),
                list_id=sample_list.system_id,
                position=1.0,
                entry_id=sid,
            )
        )
        db_session.commit()

        db_session.execute(text("DELETE FROM anime WHERE system_id = :s"), {"s": sid})
        db_session.commit()

        items = client.get(f"/api/order/lists/{sample_list.system_id}").json()[
            "items"
        ]
        assert items == []


class TestMediaScope:
    """
    media_types says whether an order is single-type or cross-type. Derived
    from the items, never stored, so it cannot fall out of step with them.
    """

    def test_empty_order_has_no_types(self, client, sample_list):
        rows = client.get("/api/order/lists").json()
        assert rows[0]["media_types"] == []

    def test_single_type_order(self, client, db_session, sample_list, sample_anime):
        db_session.add_all(
            [
                models.OrderItem(
                    system_id=uuid.uuid4(),
                    list_id=sample_list.system_id,
                    position=float(i),
                    media_type="anime",
                    entry_id=sample_anime.system_id,
                )
                for i in (1, 2)
            ]
        )
        db_session.flush()

        rows = client.get("/api/order/lists").json()
        assert rows[0]["media_types"] == ["anime"]
        assert rows[0]["item_count"] == 2

    def test_cross_type_order(self, client, sample_list, sample_items):
        """sample_items mixes anime and anime-movie."""
        rows = client.get("/api/order/lists").json()
        assert rows[0]["media_types"] == ["anime", "anime-movie"]

    def test_order_is_canonical_not_insertion_order(
        self, client, db_session, sample_list, sample_anime, sample_anime_movie
    ):
        """The movie is added first, but anime still leads the list."""
        db_session.add_all(
            [
                models.OrderItem(
                    system_id=uuid.uuid4(),
                    list_id=sample_list.system_id,
                    position=1.0,
                    media_type="anime-movie",
                    entry_id=sample_anime_movie.system_id,
                ),
                models.OrderItem(
                    system_id=uuid.uuid4(),
                    list_id=sample_list.system_id,
                    position=2.0,
                    media_type="anime",
                    entry_id=sample_anime.system_id,
                ),
            ]
        )
        db_session.flush()

        rows = client.get("/api/order/lists").json()
        assert rows[0]["media_types"] == ["anime", "anime-movie"]

    def test_detail_endpoint_agrees_with_the_listing(
        self, client, sample_list, sample_items
    ):
        listed = client.get("/api/order/lists").json()[0]
        detail = client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()
        assert detail["media_types"] == listed["media_types"]
        assert detail["item_count"] == listed["item_count"]

    def test_removing_the_last_item_of_a_type_narrows_the_scope(
        self, owner_client, sample_list, sample_items
    ):
        movie_step = next(i for i in sample_items if i.media_type == "anime-movie")
        owner_client.delete(f"/api/order/items/{movie_step.system_id}")

        rows = owner_client.get("/api/order/lists").json()
        assert rows[0]["media_types"] == ["anime"]


class TestReleaseOrder:
    """
    A generated release order stores the list row but not its steps: they are
    computed from release dates on every read, so entries added later appear on
    their own and nothing may be written against them.
    """

    def _create(self, owner_client, franchise):
        return owner_client.post(
            f"/api/order/lists/release?franchise_id={franchise.system_id}"
        ).json()

    def test_created_list_is_marked_generated(self, owner_client, orderable_franchise):
        data = self._create(owner_client, orderable_franchise)
        assert data["auto_source"] == "release"
        assert data["list_type"] == "Release"

    def test_creation_is_idempotent(self, owner_client, orderable_franchise):
        first = self._create(owner_client, orderable_franchise)
        second = self._create(owner_client, orderable_franchise)
        assert first["system_id"] == second["system_id"]

    def test_guest_cannot_create(self, client, sample_franchise):
        response = client.post(
            f"/api/order/lists/release?franchise_id={sample_franchise.system_id}"
        )
        assert response.status_code == 401

    def test_steps_are_generated_without_stored_items(
        self, owner_client, db_session, orderable_franchise
    ):
        created = self._create(owner_client, orderable_franchise)
        detail = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()

        assert detail["item_count"] >= 1
        assert any(i["display_name"] == "Test Anime" for i in detail["items"])
        # Nothing was written to the item table.
        assert (
            db_session.query(models.OrderItem)
            .filter(models.OrderItem.list_id == created["system_id"])
            .count()
            == 0
        )

    def test_a_later_entry_appears_on_its_own(
        self, owner_client, db_session, orderable_franchise
    ):
        created = self._create(owner_client, orderable_franchise)
        before = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()["item_count"]

        db_session.add(
            models.Anime(
                system_id=uuid.uuid4(),
                franchise_id=orderable_franchise.system_id,
                anime_name_en="Added Later",
                airing_type="TV",
                release_date_jp="2030",
            )
        )
        db_session.flush()

        after = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()
        assert after["item_count"] == before + 1
        assert any(i["display_name"] == "Added Later" for i in after["items"])

    def test_steps_are_ordered_by_release_date(
        self, owner_client, db_session, sample_franchise
    ):
        for name, date in [
            ("Third", "2020-03"),
            ("First", "2001-01"),
            ("Second", "2020-01"),
        ]:
            db_session.add(
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en=name,
                    airing_type="TV",
                    release_date_jp=date,
                )
            )
        db_session.flush()

        created = self._create(owner_client, sample_franchise)
        items = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()["items"]
        assert [i["display_name"] for i in items] == ["First", "Second", "Third"]

    def test_undated_entries_sink_to_the_bottom(
        self, owner_client, db_session, sample_franchise
    ):
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en="No date",
                    airing_type="TV",
                ),
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en="Dated",
                    airing_type="TV",
                    release_date_jp="1999",
                ),
            ]
        )
        db_session.flush()

        created = self._create(owner_client, sample_franchise)
        names = [
            i["display_name"]
            for i in owner_client.get(
                f"/api/order/lists/{created['system_id']}"
            ).json()["items"]
        ]
        assert names.index("Dated") < names.index("No date")

    def test_listing_reports_the_generated_step_count(
        self, owner_client, client, orderable_franchise
    ):
        """
        Regression: the listing counted stored items, so a generated list showed
        "0 steps" in the selector while its steps rendered fine below.
        """
        created = self._create(owner_client, orderable_franchise)
        detail = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()

        listed = next(
            r
            for r in client.get("/api/order/lists").json()
            if r["system_id"] == created["system_id"]
        )
        assert listed["item_count"] == detail["item_count"]
        assert listed["item_count"] > 0
        assert listed["media_types"] == detail["media_types"]

    def test_create_response_already_reports_the_count(
        self, owner_client, orderable_franchise
    ):
        created = self._create(owner_client, orderable_franchise)
        assert created["item_count"] > 0
        assert created["media_types"] == ["anime"]

    def test_positions_are_renumbered_from_one(
        self, owner_client, orderable_franchise
    ):
        created = self._create(owner_client, orderable_franchise)
        items = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()["items"]
        assert [i["position"] for i in items] == [
            float(n) for n in range(1, len(items) + 1)
        ]


class TestGeneratedListIsReadOnly:
    """Steps are generated, so every item write must be refused."""

    @pytest.fixture
    def release_list(self, owner_client, orderable_franchise):
        return owner_client.post(
            f"/api/order/lists/release?franchise_id={orderable_franchise.system_id}"
        ).json()

    def test_cannot_add_a_step(self, owner_client, release_list, sample_anime):
        response = owner_client.post(
            f"/api/order/lists/{release_list['system_id']}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        assert response.status_code == 400

    def test_cannot_reorder(self, owner_client, release_list):
        response = owner_client.put(
            f"/api/order/lists/{release_list['system_id']}/reorder",
            json={"item_ids": []},
        )
        assert response.status_code == 400

    def test_note_and_flags_remain_editable(self, owner_client, release_list):
        """These are what the admin actually edits; only steps are off limits."""
        response = owner_client.patch(
            f"/api/order/lists/{release_list['system_id']}",
            json={"remark": "the canonical order", "is_most_recommended": True},
        )
        assert response.status_code == 200
        assert response.json()["remark"] == "the canonical order"
        assert response.json()["is_most_recommended"] is True

    def test_can_be_deleted(self, owner_client, release_list):
        response = owner_client.delete(
            f"/api/order/lists/{release_list['system_id']}"
        )
        assert response.status_code == 200


class TestAutoFilter:
    """Generated lists must not bury hand-built ones in cross-owner views."""

    @pytest.fixture
    def both(self, owner_client, orderable_franchise, sample_list):
        owner_client.post(
            f"/api/order/lists/release?franchise_id={orderable_franchise.system_id}"
        )
        return True

    def test_default_returns_both(self, client, both):
        assert len(client.get("/api/order/lists").json()) == 2

    def test_exclude_hides_generated(self, client, both):
        rows = client.get("/api/order/lists?auto=exclude").json()
        assert [r["auto_source"] for r in rows] == [None]

    def test_only_shows_generated(self, client, both):
        rows = client.get("/api/order/lists?auto=only").json()
        assert [r["auto_source"] for r in rows] == ["release"]


class TestSingleWorkFranchisesGetNoOrder:
    """
    A franchise holding one work - a single movie, TV series or book - has
    nothing to order, so it is refused rather than given an order of one step.
    """

    def test_single_entry_franchise_is_refused(
        self, owner_client, sample_franchise, sample_anime
    ):
        response = owner_client.post(
            f"/api/order/lists/release?franchise_id={sample_franchise.system_id}"
        )
        assert response.status_code == 400
        assert "at least" in response.json()["detail"]

    def test_empty_franchise_is_refused(self, owner_client, db_session):
        bare = models.Franchise(
            system_id=uuid.uuid4(),
            franchise_type="Movie",
            franchise_name_en="Standalone Movie",
        )
        db_session.add(bare)
        db_session.flush()

        response = owner_client.post(
            f"/api/order/lists/release?franchise_id={bare.system_id}"
        )
        assert response.status_code == 400

    def test_two_entries_are_enough(self, owner_client, orderable_franchise):
        response = owner_client.post(
            f"/api/order/lists/release?franchise_id={orderable_franchise.system_id}"
        )
        assert response.status_code in (200, 201)

    def test_backfill_skips_them_and_reports_it(
        self, owner_client, sample_franchise, sample_anime
    ):
        data = owner_client.post("/api/order/lists/release/backfill").json()
        assert data["skipped_too_small"] >= 1

    def test_backfill_creates_for_big_enough_owners(
        self, owner_client, client, orderable_franchise
    ):
        owner_client.post("/api/order/lists/release/backfill")
        rows = client.get("/api/order/lists?auto=only").json()
        assert any(
            r["franchise_id"] == str(orderable_franchise.system_id) for r in rows
        )

    def test_backfill_is_repeatable(self, owner_client, orderable_franchise):
        first = owner_client.post("/api/order/lists/release/backfill").json()
        second = owner_client.post("/api/order/lists/release/backfill").json()
        assert first["created"] >= 1
        assert second["created"] == 0


class TestPerTypeBuiltIn:
    """
    Release Order (<type>) sits alongside Release Order, one per media type,
    on an owner holding media entries of 2+ media types.
    """

    @pytest.fixture
    def mixed_franchise(self, db_session, sample_franchise, sample_anime):
        """Two anime and a manga, so the two kinds differ in size."""
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en="Second Anime",
                    airing_type="TV",
                    release_date_jp="2005",
                ),
                models.Manga(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    manga_name_en="A Manga",
                    release_date="2003",
                ),
            ]
        )
        db_session.flush()
        return sample_franchise

    def test_both_kinds_can_coexist(self, owner_client, mixed_franchise):
        cross = owner_client.post(
            f"/api/order/lists/release?franchise_id={mixed_franchise.system_id}"
        ).json()
        anime = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={mixed_franchise.system_id}&media_type=anime"
        ).json()

        assert cross["system_id"] != anime["system_id"]
        assert cross["auto_source"] == "release"
        assert anime["auto_source"] == "release-anime"

    def test_anime_only_excludes_other_types(self, owner_client, mixed_franchise):
        created = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={mixed_franchise.system_id}&media_type=anime"
        ).json()
        detail = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()

        assert detail["media_types"] == ["anime"]
        assert {i["media_type"] for i in detail["items"]} == {"anime"}

    def test_cross_type_keeps_everything(self, owner_client, mixed_franchise):
        created = owner_client.post(
            f"/api/order/lists/release?franchise_id={mixed_franchise.system_id}"
        ).json()
        detail = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()
        assert set(detail["media_types"]) == {"anime", "manga"}

    def test_listing_counts_each_kind_separately(
        self, owner_client, client, mixed_franchise
    ):
        owner_client.post(
            f"/api/order/lists/release?franchise_id={mixed_franchise.system_id}"
        )
        owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={mixed_franchise.system_id}&media_type=anime"
        )
        rows = client.get("/api/order/lists?auto=only").json()
        by_source = {r["auto_source"]: r for r in rows}
        assert by_source["release"]["item_count"] == 3
        assert by_source["release-anime"]["item_count"] == 2

    def test_named_after_its_type(self, owner_client, mixed_franchise):
        created = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={mixed_franchise.system_id}&media_type=anime"
        ).json()
        assert created["list_name"] == "Release Order (Anime)"

    def test_every_media_type_has_its_kind(
        self, owner_client, db_session, mixed_franchise
    ):
        """A TV Show order on a franchise holding two TV shows beside anime."""
        db_session.add_all(
            [
                models.TVShows(
                    system_id=uuid.uuid4(),
                    franchise_id=mixed_franchise.system_id,
                    tv_name_en=f"Show {n}",
                )
                for n in (1, 2)
            ]
        )
        db_session.flush()
        response = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={mixed_franchise.system_id}&media_type=tv-show"
        )
        assert response.status_code == 200, response.text
        created = response.json()
        assert created["auto_source"] == "release-tv-show"
        assert created["list_name"] == "Release Order (TV Show)"
        assert created["media_types"] == ["tv-show"]
        assert created["item_count"] == 2

    def test_single_type_owner_is_refused(self, owner_client, orderable_franchise):
        """Two anime and nothing else: Release Order already says it all."""
        response = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={orderable_franchise.system_id}&media_type=anime"
        )
        assert response.status_code == 400
        assert "2 media types" in response.json()["detail"]
        # The mirror: the same owner still gets Release Order.
        assert (
            owner_client.post(
                f"/api/order/lists/release?franchise_id={orderable_franchise.system_id}"
            ).status_code
            == 200
        )

    def test_unknown_media_type_is_refused(self, owner_client, mixed_franchise):
        response = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={mixed_franchise.system_id}&media_type=podcast"
        )
        assert response.status_code == 400

    def test_a_collection_gets_release_order_only(
        self, owner_client, sample_collection
    ):
        response = owner_client.post(
            "/api/order/lists/release"
            f"?collection_id={sample_collection.system_id}&media_type=anime"
        )
        assert response.status_code == 400
        assert "Release Order only" in response.json()["detail"]

    def test_anime_only_refused_without_enough_anime(
        self, owner_client, db_session, sample_franchise, sample_anime
    ):
        """One anime plus two manga is enough cross-type, not anime-only."""
        db_session.add_all(
            [
                models.Manga(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    manga_name_en=f"Manga {n}",
                )
                for n in (1, 2)
            ]
        )
        db_session.flush()

        assert (
            owner_client.post(
                f"/api/order/lists/release?franchise_id={sample_franchise.system_id}"
            ).status_code
            in (200, 201)
        )
        assert (
            owner_client.post(
                "/api/order/lists/release"
                f"?franchise_id={sample_franchise.system_id}&media_type=anime"
            ).status_code
            == 400
        )


class TestSeriesOwnedBuiltIn:
    """Series are the middle tier and get built-in orders of their own."""

    @pytest.fixture
    def stocked_series(self, db_session, sample_franchise, sample_series):
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    series_id=sample_series.system_id,
                    anime_name_en=f"Series Anime {n}",
                    airing_type="TV",
                    release_date_jp=year,
                )
                for n, year in ((1, "2010"), (2, "2012"))
            ]
        )
        db_session.flush()
        return sample_series

    def test_series_can_own_an_order(self, owner_client, stocked_series):
        created = owner_client.post(
            f"/api/order/lists/release?series_id={stocked_series.system_id}"
        ).json()
        assert created["series_id"] == str(stocked_series.system_id)
        assert created["franchise_id"] is None
        assert created["collection_id"] is None

    def test_steps_are_scoped_to_the_series(
        self, owner_client, db_session, sample_franchise, stocked_series
    ):
        """An entry in the same franchise but no series must not appear."""
        db_session.add(
            models.Anime(
                system_id=uuid.uuid4(),
                franchise_id=sample_franchise.system_id,
                anime_name_en="Outside The Series",
                airing_type="TV",
                release_date_jp="2011",
            )
        )
        db_session.flush()

        created = owner_client.post(
            f"/api/order/lists/release?series_id={stocked_series.system_id}"
        ).json()
        detail = owner_client.get(
            f"/api/order/lists/{created['system_id']}"
        ).json()

        names = [i["display_name"] for i in detail["items"]]
        assert "Outside The Series" not in names
        assert len(names) == 2

    def test_listing_filters_by_series(self, owner_client, client, stocked_series):
        owner_client.post(
            f"/api/order/lists/release?series_id={stocked_series.system_id}"
        )
        rows = client.get(
            f"/api/order/lists?series_id={stocked_series.system_id}"
        ).json()
        assert len(rows) == 1

    def test_two_owners_still_rejected(
        self, owner_client, sample_franchise, stocked_series
    ):
        response = owner_client.post(
            "/api/order/lists/release"
            f"?franchise_id={sample_franchise.system_id}"
            f"&series_id={stocked_series.system_id}"
        )
        assert response.status_code == 400

    def test_series_per_type_variant(
        self, owner_client, db_session, sample_franchise, stocked_series
    ):
        db_session.add(
            models.Manga(
                system_id=uuid.uuid4(),
                franchise_id=sample_franchise.system_id,
                series_id=stocked_series.system_id,
                manga_name_en="Series Manga",
            )
        )
        db_session.flush()
        created = owner_client.post(
            "/api/order/lists/release"
            f"?series_id={stocked_series.system_id}&media_type=anime"
        ).json()
        assert created["auto_source"] == "release-anime"
        assert created["item_count"] == 2

    def test_single_type_series_gets_no_per_type_order(
        self, owner_client, stocked_series
    ):
        response = owner_client.post(
            "/api/order/lists/release"
            f"?series_id={stocked_series.system_id}&media_type=anime"
        )
        assert response.status_code == 400


class TestCollectionOptOut:
    """A collection can opt its members out of built-in orders entirely."""

    @pytest.fixture
    def opted_out(self, db_session, sample_collection, sample_collected_franchise):
        sample_collection.no_built_in_orders = True
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_collected_franchise.system_id,
                    anime_name_en=f"Disney-ish {n}",
                    airing_type="TV",
                    release_date_jp="200%d" % n,
                )
                for n in (1, 2)
            ]
        )
        db_session.flush()
        return sample_collected_franchise

    def test_member_franchise_is_refused(self, owner_client, opted_out):
        response = owner_client.post(
            f"/api/order/lists/release?franchise_id={opted_out.system_id}"
        )
        assert response.status_code == 400
        assert "opts out" in response.json()["detail"]

    def test_backfill_skips_and_reports_them(self, owner_client, opted_out):
        data = owner_client.post("/api/order/lists/release/backfill").json()
        assert data["skipped_opted_out"] >= 1

    def test_backfill_creates_nothing_for_that_franchise(
        self, owner_client, client, opted_out
    ):
        owner_client.post("/api/order/lists/release/backfill")
        rows = client.get("/api/order/lists?auto=only").json()
        assert all(r["franchise_id"] != str(opted_out.system_id) for r in rows)

    @pytest.fixture
    def opted_out_series(self, db_session, opted_out):
        series = models.Series(
            system_id=uuid.uuid4(),
            franchise_id=opted_out.system_id,
            series_name_en="Opted-out Series",
        )
        db_session.add(series)
        db_session.flush()
        for entry in db_session.query(models.Anime).filter(
            models.Anime.franchise_id == opted_out.system_id
        ):
            entry.series_id = series.system_id
        db_session.flush()
        return series

    def test_series_under_it_is_refused(self, owner_client, opted_out_series):
        response = owner_client.post(
            f"/api/order/lists/release?series_id={opted_out_series.system_id}"
        )
        assert response.status_code == 400
        assert "opts out" in response.json()["detail"]

    def test_the_collection_itself_is_refused(
        self, owner_client, sample_collection, opted_out
    ):
        response = owner_client.post(
            f"/api/order/lists/release?collection_id={sample_collection.system_id}"
        )
        assert response.status_code == 400
        assert "opts out" in response.json()["detail"]

    def test_backfill_skips_the_series(self, owner_client, client, opted_out_series):
        data = owner_client.post("/api/order/lists/release/backfill").json()
        # The collection, its franchise and the series.
        assert data["skipped_opted_out"] == 3
        rows = client.get("/api/order/lists?auto=only").json()
        assert all(r["series_id"] != str(opted_out_series.system_id) for r in rows)

    def test_backfill_removes_built_ins_already_there(
        self, owner_client, db_session, sample_collection, opted_out, opted_out_series
    ):
        """Built-ins made before the opt-out go: on the series, the franchise
        and the collection. A hand-built order on the series stays."""
        stale = [
            models.OrderList(
                system_id=uuid.uuid4(),
                list_name="Release Order",
                list_type="Release",
                auto_source="release",
                **owner,
            )
            for owner in (
                {"series_id": opted_out_series.system_id},
                {"franchise_id": opted_out.system_id},
                {"collection_id": sample_collection.system_id},
            )
        ]
        hand_built = models.OrderList(
            system_id=uuid.uuid4(),
            series_id=opted_out_series.system_id,
            list_name="Mine",
            list_type="Custom",
        )
        db_session.add_all(stale + [hand_built])
        db_session.flush()

        stale_ids = [row.system_id for row in stale]
        hand_built_id = hand_built.system_id

        data = owner_client.post("/api/order/lists/release/backfill").json()

        assert data["removed"] == 3
        db_session.expire_all()
        assert all(db_session.get(models.OrderList, i) is None for i in stale_ids)
        assert db_session.get(models.OrderList, hand_built_id) is not None

    def test_a_normal_collection_still_gets_one(
        self, owner_client, client, db_session, sample_collection,
        sample_collected_franchise,
    ):
        sample_collection.no_built_in_orders = False
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_collected_franchise.system_id,
                    anime_name_en=f"Fine {n}",
                    airing_type="TV",
                )
                for n in (1, 2)
            ]
        )
        db_session.flush()

        owner_client.post("/api/order/lists/release/backfill")
        rows = client.get("/api/order/lists?auto=only").json()
        assert any(r["collection_id"] == str(sample_collection.system_id) for r in rows)


class TestBackfillPerType:
    """
    Backfill gives each franchise and series a per-type order for every media
    type it holds 2+ media entries of, once it holds 2+ media types, and
    removes the per-type orders an owner no longer qualifies for.
    """

    @pytest.fixture
    def mixed(self, db_session, sample_franchise):
        """Two anime, two manga and one book: anime and manga qualify."""
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en=f"Anime {n}",
                    airing_type="TV",
                )
                for n in (1, 2)
            ]
            + [
                models.Manga(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    manga_name_en=f"Manga {n}",
                )
                for n in (1, 2)
            ]
            + [
                models.Book(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    book_name_en="Lone Book",
                )
            ]
        )
        db_session.flush()
        return sample_franchise

    def _sources(self, client, franchise):
        return sorted(
            r["auto_source"]
            for r in client.get(
                f"/api/order/lists?franchise_id={franchise.system_id}"
            ).json()
        )

    def test_creates_one_per_qualifying_type(self, owner_client, mixed):
        owner_client.post("/api/order/lists/release/backfill")
        assert self._sources(owner_client, mixed) == [
            "release",
            "release-anime",
            "release-manga",
        ]

    def test_single_type_owner_gets_release_order_only(
        self, owner_client, orderable_franchise
    ):
        owner_client.post("/api/order/lists/release/backfill")
        assert self._sources(owner_client, orderable_franchise) == ["release"]

    def test_removes_a_per_type_order_on_a_single_type_owner(
        self, owner_client, db_session, owner_user, orderable_franchise
    ):
        """
        An existing Release Order (Anime) on an anime-only franchise goes,
        and the follow on it goes with it. The Release Order beside it, also
        followed by nobody, stays - the mirror that says the removal is about
        the kind and not every built-in.
        """
        stale = models.OrderList(
            system_id=uuid.uuid4(),
            franchise_id=orderable_franchise.system_id,
            list_name="Release Order (Anime)",
            list_type="Release",
            auto_source="release-anime",
            is_default=True,
        )
        db_session.add(stale)
        db_session.flush()
        follow = models.OrderFollow(
            system_id=uuid.uuid4(),
            user_id=owner_user.id,
            list_id=stale.system_id,
            franchise_id=orderable_franchise.system_id,
        )
        db_session.add(follow)
        db_session.flush()

        stale_id, follow_id = stale.system_id, follow.system_id

        data = owner_client.post("/api/order/lists/release/backfill").json()

        assert data["removed"] == 1
        assert self._sources(owner_client, orderable_franchise) == ["release"]
        db_session.expire_all()
        assert db_session.get(models.OrderList, stale_id) is None
        assert db_session.get(models.OrderFollow, follow_id) is None

    def test_removes_a_per_type_order_on_a_collection(
        self, owner_client, db_session, sample_collection
    ):
        stale = models.OrderList(
            system_id=uuid.uuid4(),
            collection_id=sample_collection.system_id,
            list_name="Release Order (Anime)",
            list_type="Release",
            auto_source="release-anime",
        )
        db_session.add(stale)
        db_session.flush()
        data = owner_client.post("/api/order/lists/release/backfill").json()
        assert data["removed"] == 1

    def test_keeps_hand_built_orders(
        self, owner_client, db_session, sample_list, orderable_franchise
    ):
        owner_client.post("/api/order/lists/release/backfill")
        db_session.expire_all()
        assert db_session.get(models.OrderList, sample_list.system_id) is not None

    def test_rerun_creates_and_removes_nothing(self, owner_client, mixed):
        owner_client.post("/api/order/lists/release/backfill")
        second = owner_client.post("/api/order/lists/release/backfill").json()
        assert (second["created"], second["removed"]) == (0, 0)


class TestPerTypeOrderOfAHiddenType:
    """
    A per-type order is hidden as its media type is. Hentai is gated: a
    logged-out visitor's mode lacks its label, the owner's carries it.
    """

    @pytest.fixture
    def hentai_order(self, db_session, sample_franchise, sample_anime):
        db_session.add_all(
            [
                models.Anime(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    anime_name_en="Second Anime",
                    airing_type="TV",
                )
            ]
            + [
                models.Hentai(
                    system_id=uuid.uuid4(),
                    franchise_id=sample_franchise.system_id,
                    hentai_name_en=f"Hentai {n}",
                )
                for n in (1, 2)
            ]
        )
        db_session.flush()
        lists = {}
        for source, name in (
            ("release-hentai", "Release Order (Hentai)"),
            ("release-anime", "Release Order (Anime)"),
        ):
            row = models.OrderList(
                system_id=uuid.uuid4(),
                franchise_id=sample_franchise.system_id,
                list_name=name,
                list_type="Release",
                auto_source=source,
            )
            db_session.add(row)
            lists[source] = row
        db_session.flush()
        return lists

    def test_left_out_of_the_listing(self, client, owner_client, hentai_order):
        guest = {r["auto_source"] for r in client.get("/api/order/lists").json()}
        owner = {
            r["auto_source"] for r in owner_client.get("/api/order/lists").json()
        }
        assert "release-hentai" in owner
        assert "release-hentai" not in guest
        # The mirror: the guest still sees the anime one on the same owner.
        assert "release-anime" in guest

    def test_detail_answers_as_missing(self, client, owner_client, hentai_order):
        url = f"/api/order/lists/{hentai_order['release-hentai'].system_id}"
        assert owner_client.get(url).status_code == 200
        assert client.get(url).status_code == 404


class TestStepRangesAreChecked:
    """
    A range is numbered within its media entry (1..its own total): it may not
    end before it starts nor pass the known total, and a whole-only type
    takes none. sample_anime has 12 episodes.
    """

    def _add(self, owner_client, sample_list, media_type, entry_id, **rng):
        return owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": media_type, "entry_id": str(entry_id), **rng},
        )

    def test_end_before_start_is_refused(self, owner_client, sample_list, sample_anime):
        response = self._add(
            owner_client, sample_list, "anime", sample_anime.system_id,
            ep_start=5, ep_end=3,
        )
        assert response.status_code == 422
        assert response.json()["detail"] == "A step's range cannot end before it starts."

    def test_end_past_the_total_is_refused(self, owner_client, sample_list, sample_anime):
        response = self._add(
            owner_client, sample_list, "anime", sample_anime.system_id,
            ep_start=1, ep_end=13,
        )
        assert response.status_code == 422
        assert response.json()["detail"] == (
            "A step's range cannot go past the media entry's last episode (12)."
        )

    def test_start_past_the_total_is_refused(self, owner_client, sample_list, sample_anime):
        response = self._add(
            owner_client, sample_list, "anime", sample_anime.system_id, ep_start=13
        )
        assert response.status_code == 422

    def test_a_range_within_the_total_is_kept(self, owner_client, sample_list, sample_anime):
        response = self._add(
            owner_client, sample_list, "anime", sample_anime.system_id,
            ep_start=1, ep_end=12,
        )
        assert response.status_code == 200, response.text

    def test_unknown_total_sets_no_limit(
        self, owner_client, db_session, sample_list, sample_anime
    ):
        sample_anime.ep_total = None
        db_session.flush()
        response = self._add(
            owner_client, sample_list, "anime", sample_anime.system_id,
            ep_start=1, ep_end=500,
        )
        assert response.status_code == 200, response.text

    def test_a_comic_counts_issues(
        self, owner_client, db_session, sample_list, sample_franchise
    ):
        comic = models.Comic(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            comic_name_en="Run",
            issue_total=6,
        )
        db_session.add(comic)
        db_session.flush()
        refused = self._add(
            owner_client, sample_list, "comic", comic.system_id, ep_start=1, ep_end=7
        )
        assert refused.status_code == 422
        assert "last issue (6)" in refused.json()["detail"]
        assert (
            self._add(
                owner_client, sample_list, "comic", comic.system_id,
                ep_start=1, ep_end=6,
            ).status_code
            == 200
        )

    @pytest.mark.parametrize("ranged", [{"ep_start": 1}, {"ep_end": 2}])
    def test_a_whole_only_type_takes_no_range(
        self, owner_client, db_session, sample_list, sample_franchise, ranged
    ):
        manga = models.Manga(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            manga_name_en="Whole",
        )
        db_session.add(manga)
        db_session.flush()
        refused = self._add(owner_client, sample_list, "manga", manga.system_id, **ranged)
        assert refused.status_code == 422
        assert "takes no range" in refused.json()["detail"]
        # The mirror: the same step without a range is added.
        assert (
            self._add(owner_client, sample_list, "manga", manga.system_id).status_code
            == 200
        )

    def test_put_checks_the_merged_step(self, owner_client, sample_items):
        """Step 1 is anime 1-10: a new start of 11 ends before it starts."""
        response = owner_client.put(
            f"/api/order/items/{sample_items[0].system_id}", json={"ep_start": 11}
        )
        assert response.status_code == 422

    def test_patch_checks_the_merged_step(self, owner_client, sample_items):
        refused = owner_client.patch(
            f"/api/order/items/{sample_items[0].system_id}", json={"ep_end": 13}
        )
        assert refused.status_code == 422
        kept = owner_client.patch(
            f"/api/order/items/{sample_items[0].system_id}", json={"ep_end": 12}
        )
        assert kept.status_code == 200

    def test_patch_refuses_a_range_on_a_whole_only_step(self, owner_client, sample_items):
        """Step 2 is an anime movie."""
        response = owner_client.patch(
            f"/api/order/items/{sample_items[1].system_id}", json={"ep_start": 1}
        )
        assert response.status_code == 422

    def test_a_stored_range_the_save_leaves_alone_passes(
        self, owner_client, db_session, sample_items
    ):
        """A range stored before the check (a Pull restored it) does not
        block a note edit."""
        step = sample_items[0]
        step.ep_end = 99
        db_session.flush()
        response = owner_client.patch(
            f"/api/order/items/{step.system_id}", json={"note": "kept"}
        )
        assert response.status_code == 200, response.text


class TestCandidates:
    def test_franchise_candidates_span_media_types(
        self, client, sample_franchise, sample_anime, sample_anime_movie
    ):
        data = client.get(
            f"/api/order/candidates?franchise_id={sample_franchise.system_id}"
        ).json()
        by_type = {c["media_type"] for c in data}
        assert {"anime", "anime-movie"} <= by_type
        assert any(c["display_name"] == "Test Anime" for c in data)

    def test_collection_candidates_come_from_member_franchises(
        self, client, db_session, sample_collection, sample_collected_franchise,
        list_row,
    ):
        collected = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_collected_franchise.system_id,
            anime_name_en="Collected Anime",
            airing_type="TV",
        )
        db_session.add(collected)
        db_session.flush()
        list_row(collected, status="Completed")

        data = client.get(
            f"/api/order/candidates?collection_id={sample_collection.system_id}"
        ).json()
        assert [c["display_name"] for c in data] == ["Collected Anime"]

    def test_candidate_carries_the_fields_a_row_needs(
        self, owner_client, sample_franchise, sample_anime
    ):
        """
        The editor appends a picked candidate straight into its local list, so
        the payload must match the resolver's shape - a missing field would
        render the new row blank until a reload.
        """
        data = owner_client.get(
            f"/api/order/candidates?franchise_id={sample_franchise.system_id}"
        ).json()
        anime = next(c for c in data if c["media_type"] == "anime")
        assert anime["display_name"] == "Test Anime"
        assert anime["status"] == "Completed"
        assert anime["total_episodes"] == 12
        assert anime["franchise_id"] == str(sample_franchise.system_id)

    def test_candidate_carries_ep_special(
        self, client, db_session, sample_franchise, list_row
    ):
        special_entry = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            anime_name_en="Special Episode",
            airing_type="Special",
            ep_special="17.5A",
        )
        db_session.add(special_entry)
        db_session.flush()
        list_row(special_entry, status="Completed")

        data = client.get(
            f"/api/order/candidates?franchise_id={sample_franchise.system_id}"
        ).json()
        special = next(c for c in data if c["display_name"] == "Special Episode")
        # Text: a lettered special comes through as written.
        assert special["ep_special"] == "17.5A"

    def test_candidates_exclude_other_franchises(
        self, client, sample_anime, sample_franchise
    ):
        data = client.get(
            f"/api/order/candidates?franchise_id={uuid.uuid4()}"
        ).json()
        assert data == []

    def test_series_candidates_are_that_series_alone(
        self, client, db_session, sample_series, sample_anime
    ):
        # Both anime share the franchise; only one joins the series, so a
        # series scope that widened to its franchise would return both.
        outside = models.Anime(
            system_id=uuid.uuid4(),
            franchise_id=sample_series.franchise_id,
            anime_name_en="Outside The Series",
            airing_type="TV",
        )
        db_session.add(outside)
        sample_anime.series_id = sample_series.system_id
        db_session.flush()

        data = client.get(
            "/api/order/candidates", params={"series_id": str(sample_series.system_id)}
        ).json()
        ids = {c["entry_id"] for c in data}
        assert str(sample_anime.system_id) in ids
        assert str(outside.system_id) not in ids

    def test_no_owner_is_rejected(self, client):
        assert client.get("/api/order/candidates").status_code == 400

    def test_a_series_with_another_owner_is_rejected(
        self, client, sample_franchise, sample_series
    ):
        response = client.get(
            "/api/order/candidates",
            params={
                "franchise_id": str(sample_franchise.system_id),
                "series_id": str(sample_series.system_id),
            },
        )
        assert response.status_code == 400

    def test_two_owners_are_rejected(
        self, client, sample_franchise, sample_collection
    ):
        response = client.get(
            "/api/order/candidates"
            f"?franchise_id={sample_franchise.system_id}"
            f"&collection_id={sample_collection.system_id}"
        )
        assert response.status_code == 400


# ---------------------------------------------------------------------------
# List writes
# ---------------------------------------------------------------------------


class TestCreateOrderList:
    def test_admin_can_create(self, owner_client, sample_franchise):
        response = owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "Release Order",
            },
        )
        assert response.status_code in (200, 201)
        assert response.json()["list_name"] == "Release Order"

    def test_guest_cannot_create(self, client, sample_franchise):
        response = client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "Nope",
            },
        )
        assert response.status_code == 401

    def test_collection_owned_list_is_allowed(self, owner_client, sample_collection):
        response = owner_client.post(
            "/api/order/lists",
            json={
                "collection_id": str(sample_collection.system_id),
                "list_name": "Full Chronology",
            },
        )
        assert response.status_code in (200, 201)

    def test_no_owner_is_rejected(self, owner_client):
        response = owner_client.post(
            "/api/order/lists", json={"list_name": "Ownerless"}
        )
        assert response.status_code == 400

    def test_two_owners_is_rejected(
        self, owner_client, sample_franchise, sample_collection
    ):
        response = owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "collection_id": str(sample_collection.system_id),
                "list_name": "Both",
            },
        )
        assert response.status_code == 400

    def test_type_chosen_at_creation_is_kept(self, owner_client, sample_franchise):
        """The create form now picks the type up front, not only the editor."""
        data = owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "By release",
                "list_type": "Release",
            },
        ).json()
        assert data["list_type"] == "Release"

    def test_type_defaults_to_custom(self, owner_client, sample_franchise):
        data = owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "No type given",
            },
        ).json()
        assert data["list_type"] == "Custom"

    def test_create_persists_every_field(self, owner_client, sample_franchise):
        payload = {
            "franchise_id": str(sample_franchise.system_id),
            "list_name": "Everything",
            "list_type": "Recommended",
            "is_default": True,
            "sort_index": 2.5,
            "remark": "start here",
        }
        data = owner_client.post("/api/order/lists", json=payload).json()
        for key, expected in payload.items():
            assert data[key] == expected

    def test_new_default_clears_the_previous_default(
        self, owner_client, client, sample_list, sample_franchise
    ):
        """Only one list per owner may be the default."""
        owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "New Default",
                "is_default": True,
            },
        )
        rows = client.get(
            f"/api/order/lists?franchise_id={sample_franchise.system_id}"
        ).json()
        assert [r["is_default"] for r in rows].count(True) == 1


class TestMostRecommended:
    """
    Independent of is_default: several orders can be recommended, and this
    marks the single one to follow.
    """

    def _make(self, owner_client, franchise, name, **flags):
        return owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(franchise.system_id),
                "list_name": name,
                **flags,
            },
        ).json()

    def test_flag_persists(self, owner_client, sample_franchise):
        data = self._make(
            owner_client, sample_franchise, "Chrono", is_most_recommended=True
        )
        assert data["is_most_recommended"] is True

    def test_defaults_to_false(self, owner_client, sample_franchise):
        data = self._make(owner_client, sample_franchise, "Plain")
        assert data["is_most_recommended"] is False

    def test_only_one_per_owner(self, owner_client, client, sample_franchise):
        self._make(owner_client, sample_franchise, "First", is_most_recommended=True)
        self._make(owner_client, sample_franchise, "Second", is_most_recommended=True)

        rows = client.get(
            f"/api/order/lists?franchise_id={sample_franchise.system_id}"
        ).json()
        winners = [r for r in rows if r["is_most_recommended"]]
        assert len(winners) == 1
        assert winners[0]["list_name"] == "Second"

    def test_another_owner_keeps_its_own(
        self, owner_client, client, sample_franchise, sample_collection
    ):
        """The rule is per owner, not global."""
        self._make(owner_client, sample_franchise, "Franchise one", is_most_recommended=True)
        owner_client.post(
            "/api/order/lists",
            json={
                "collection_id": str(sample_collection.system_id),
                "list_name": "Collection one",
                "is_most_recommended": True,
            },
        )
        rows = client.get("/api/order/lists").json()
        assert len([r for r in rows if r["is_most_recommended"]]) == 2

    def test_independent_of_is_default(
        self, owner_client, client, sample_franchise
    ):
        """Release opens first while Chronological is the endorsed one."""
        self._make(owner_client, sample_franchise, "Release", is_default=True)
        self._make(
            owner_client, sample_franchise, "Chronological", is_most_recommended=True
        )

        rows = client.get(
            f"/api/order/lists?franchise_id={sample_franchise.system_id}"
        ).json()
        by_name = {r["list_name"]: r for r in rows}
        assert by_name["Release"]["is_default"] is True
        assert by_name["Release"]["is_most_recommended"] is False
        assert by_name["Chronological"]["is_most_recommended"] is True
        assert by_name["Chronological"]["is_default"] is False

    def test_most_recommended_sorts_ahead_of_default(
        self, owner_client, client, sample_franchise
    ):
        self._make(owner_client, sample_franchise, "Release", is_default=True)
        self._make(
            owner_client, sample_franchise, "Chronological", is_most_recommended=True
        )

        rows = client.get(
            f"/api/order/lists?franchise_id={sample_franchise.system_id}"
        ).json()
        assert rows[0]["list_name"] == "Chronological"

    def test_patch_can_move_the_flag(
        self, owner_client, client, sample_franchise
    ):
        first = self._make(
            owner_client, sample_franchise, "First", is_most_recommended=True
        )
        second = self._make(owner_client, sample_franchise, "Second")

        owner_client.patch(
            f"/api/order/lists/{second['system_id']}",
            json={"is_most_recommended": True},
        )

        rows = client.get(
            f"/api/order/lists?franchise_id={sample_franchise.system_id}"
        ).json()
        by_id = {r["system_id"]: r for r in rows}
        assert by_id[second["system_id"]]["is_most_recommended"] is True
        assert by_id[first["system_id"]]["is_most_recommended"] is False


class TestSingleWinnerFlagsStayWithinTheOwner:
    """
    Setting Default or Most recommended clears it on the same owner's other
    orders only. A series order is the case that reaches furthest: every
    other owner - another series, the franchise above it - keeps its flag.
    """

    @pytest.fixture
    def second_series(self, db_session, sample_franchise):
        s = models.Series(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            series_name_en="Second Series",
        )
        db_session.add(s)
        db_session.flush()
        return s

    @staticmethod
    def _flagged(db_session, flag, **owner):
        order = models.OrderList(
            system_id=uuid.uuid4(), list_name="Flagged", **owner, **{flag: True}
        )
        db_session.add(order)
        db_session.flush()
        return order

    @pytest.mark.parametrize("flag", ["is_default", "is_most_recommended"])
    def test_a_series_order_clears_only_its_own_series(
        self,
        flag,
        db_session,
        owner_client,
        sample_franchise,
        sample_collection,
        sample_series,
        second_series,
    ):
        own = self._flagged(db_session, flag, series_id=sample_series.system_id)
        other_series = self._flagged(
            db_session, flag, series_id=second_series.system_id
        )
        franchise = self._flagged(
            db_session, flag, franchise_id=sample_franchise.system_id
        )
        collection = self._flagged(
            db_session, flag, collection_id=sample_collection.system_id
        )

        response = owner_client.post(
            "/api/order/lists",
            json={
                "series_id": str(sample_series.system_id),
                "list_name": "New winner",
                flag: True,
            },
        )
        assert response.status_code in (200, 201), response.text

        for order in (own, other_series, franchise, collection):
            db_session.refresh(order)
        assert getattr(own, flag) is False
        assert getattr(other_series, flag) is True
        assert getattr(franchise, flag) is True
        assert getattr(collection, flag) is True

    @pytest.mark.parametrize("flag", ["is_default", "is_most_recommended"])
    def test_a_franchise_order_leaves_its_series_alone(
        self, flag, db_session, owner_client, sample_franchise, sample_series
    ):
        own = self._flagged(db_session, flag, franchise_id=sample_franchise.system_id)
        series = self._flagged(db_session, flag, series_id=sample_series.system_id)

        response = owner_client.post(
            "/api/order/lists",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "New winner",
                flag: True,
            },
        )
        assert response.status_code in (200, 201), response.text

        db_session.refresh(own)
        db_session.refresh(series)
        assert getattr(own, flag) is False
        assert getattr(series, flag) is True


class TestUpdateOrderList:
    def test_admin_can_patch(self, owner_client, sample_list):
        response = owner_client.patch(
            f"/api/order/lists/{sample_list.system_id}",
            json={"remark": "watch the movie last"},
        )
        assert response.status_code == 200
        assert response.json()["remark"] == "watch the movie last"

    def test_guest_cannot_patch(self, client, sample_list):
        response = client.patch(
            f"/api/order/lists/{sample_list.system_id}", json={"remark": "no"}
        )
        assert response.status_code == 401

    def test_put_updates_name(self, owner_client, sample_list, sample_franchise):
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}",
            json={
                "franchise_id": str(sample_franchise.system_id),
                "list_name": "Renamed",
            },
        )
        assert response.json()["list_name"] == "Renamed"

    def test_nonexistent_returns_404(self, owner_client):
        response = owner_client.patch(
            f"/api/order/lists/{uuid.uuid4()}", json={"remark": "x"}
        )
        assert response.status_code == 404


class TestDeleteOrderList:
    def test_admin_can_delete(self, owner_client, sample_list):
        response = owner_client.delete(
            f"/api/order/lists/{sample_list.system_id}"
        )
        assert response.status_code == 200

    def test_guest_cannot_delete(self, client, sample_list):
        assert (
            client.delete(f"/api/order/lists/{sample_list.system_id}").status_code
            == 401
        )

    def test_delete_cascades_to_items(
        self, owner_client, db_session, sample_list, sample_items
    ):
        owner_client.delete(f"/api/order/lists/{sample_list.system_id}")
        remaining = (
            db_session.query(models.OrderItem)
            .filter(models.OrderItem.list_id == sample_list.system_id)
            .count()
        )
        assert remaining == 0

    def test_delete_leaves_the_media_entry_alone(
        self, owner_client, db_session, sample_list, sample_items, sample_anime
    ):
        owner_client.delete(f"/api/order/lists/{sample_list.system_id}")
        assert (
            db_session.query(models.Anime)
            .filter(models.Anime.system_id == sample_anime.system_id)
            .first()
            is not None
        )


# ---------------------------------------------------------------------------
# Item writes
# ---------------------------------------------------------------------------


class TestCreateOrderItem:
    def test_admin_can_add_item(self, owner_client, sample_list, sample_anime):
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        assert response.status_code in (200, 201)
        assert response.json()["media_type"] == "anime"

    def test_guest_cannot_add_item(self, client, sample_list, sample_anime):
        response = client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        assert response.status_code == 401

    def test_item_appends_past_the_highest_position(
        self, owner_client, sample_list, sample_items, sample_anime
    ):
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        assert response.json()["position"] == 4.0

    def test_explicit_position_slots_between_items(
        self, owner_client, sample_list, sample_items, sample_anime
    ):
        """Float positions let an item be inserted without renumbering."""
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={
                "media_type": "anime",
                "entry_id": str(sample_anime.system_id),
                "position": 1.5,
            },
        )
        assert response.json()["position"] == 1.5

    def test_unknown_media_type_is_rejected(
        self, owner_client, sample_list, sample_anime
    ):
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": "podcast", "entry_id": str(sample_anime.system_id)},
        )
        assert response.status_code == 400

    def test_nonexistent_entry_is_rejected(self, owner_client, sample_list):
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": "anime", "entry_id": str(uuid.uuid4())},
        )
        assert response.status_code == 400

    def test_unknown_list_returns_404(self, owner_client, sample_anime):
        response = owner_client.post(
            f"/api/order/lists/{uuid.uuid4()}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        assert response.status_code == 404


class TestUpdateOrderItem:
    def test_patch_updates_episode_range(self, owner_client, sample_items):
        item = sample_items[0]
        response = owner_client.patch(
            f"/api/order/items/{item.system_id}",
            json={"ep_start": 1, "ep_end": 8},
        )
        assert response.status_code == 200
        assert (response.json()["ep_start"], response.json()["ep_end"]) == (1, 8)

    def test_patch_sets_importance(self, owner_client, sample_items):
        response = owner_client.patch(
            f"/api/order/items/{sample_items[0].system_id}",
            json={"importance": "Essential"},
        )
        assert response.json()["importance"] == "Essential"

    def test_patch_accepts_every_rung(self, owner_client, sample_items):
        """Every value the editor offers must survive a round trip."""
        for rung in ("Essential", "Recommended", "Normal", "Optional"):
            response = owner_client.patch(
                f"/api/order/items/{sample_items[0].system_id}",
                json={"importance": rung},
            )
            assert response.status_code == 200
            assert response.json()["importance"] == rung

    def test_patch_rejects_unknown_importance(self, owner_client, sample_items):
        """The API refuses junk where the Sheets parser would coerce it: a
        422 naming the field, the value and the list."""
        response = owner_client.patch(
            f"/api/order/items/{sample_items[0].system_id}",
            json={"importance": "Critical"},
        )
        assert response.status_code == 422
        assert response.json()["detail"] == (
            "Importance 'Critical' is not on its list (Essential, Recommended, Normal, Optional)."
        )

    def test_patch_keeps_a_stored_importance_it_does_not_change(
        self, owner_client, db_session, sample_items
    ):
        """An off-list importance already stored (a Pull restored it) does
        not block a save that leaves it as it is; changing it to another
        off-list value is still refused."""
        step = sample_items[0]
        step.importance = "Critical"
        db_session.flush()
        kept = owner_client.patch(
            f"/api/order/items/{step.system_id}",
            json={"importance": "Critical", "note": "kept"},
        )
        assert kept.status_code == 200, kept.text
        assert kept.json()["importance"] == "Critical"
        refused = owner_client.patch(
            f"/api/order/items/{step.system_id}", json={"importance": "Vital"}
        )
        assert refused.status_code == 422

    def test_guest_cannot_patch(self, client, sample_items):
        response = client.patch(
            f"/api/order/items/{sample_items[0].system_id}",
            json={"note": "no"},
        )
        assert response.status_code == 401

    def test_nonexistent_item_returns_404(self, owner_client):
        response = owner_client.patch(
            f"/api/order/items/{uuid.uuid4()}", json={"note": "x"}
        )
        assert response.status_code == 404


class TestDeleteOrderItem:
    def test_admin_can_delete_item(self, owner_client, sample_list, sample_items):
        owner_client.delete(f"/api/order/items/{sample_items[1].system_id}")
        data = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()
        assert len(data["items"]) == 2

    def test_guest_cannot_delete_item(self, client, sample_items):
        response = client.delete(
            f"/api/order/items/{sample_items[0].system_id}"
        )
        assert response.status_code == 401


class TestReorder:
    def test_renumbers_positions_to_1_to_n(
        self, owner_client, sample_list, sample_items
    ):
        reversed_ids = [str(i.system_id) for i in reversed(sample_items)]
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": reversed_ids},
        )
        assert response.status_code == 200
        items = response.json()["items"]
        assert [i["position"] for i in items] == [1.0, 2.0, 3.0]
        assert [i["system_id"] for i in items] == reversed_ids

    def test_partial_payload_is_rejected(
        self, owner_client, sample_list, sample_items
    ):
        """A partial payload would silently leave stale positions behind."""
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": [str(sample_items[0].system_id)]},
        )
        assert response.status_code == 400

    def test_duplicate_ids_are_rejected(self, owner_client, sample_list, sample_items):
        dupe = str(sample_items[0].system_id)
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": [dupe, dupe, str(sample_items[1].system_id)]},
        )
        assert response.status_code == 400

    def test_foreign_item_is_rejected(self, owner_client, sample_list, sample_items):
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": [str(uuid.uuid4()) for _ in sample_items]},
        )
        assert response.status_code == 400

    def test_guest_cannot_reorder(self, client, sample_list, sample_items):
        response = client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": [str(i.system_id) for i in sample_items]},
        )
        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Parts
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_parts(db_session, sample_list):
    """Two parts on the sample list, neither yet holding a step."""
    parts = [
        models.OrderSection(
            system_id=uuid.uuid4(),
            list_id=sample_list.system_id,
            position=10.0,
            section_name="Part 1",
        ),
        models.OrderSection(
            system_id=uuid.uuid4(),
            list_id=sample_list.system_id,
            position=11.0,
            section_name="Part 2",
        ),
    ]
    db_session.add_all(parts)
    db_session.flush()
    return parts


def _file(owner_client, list_id, pairs):
    """Commits an order and its part assignments in one reorder call."""
    return owner_client.put(
        f"/api/order/lists/{list_id}/reorder",
        json={
            "item_ids": [str(item_id) for item_id, _ in pairs],
            "section_ids": [
                str(section_id) if section_id else None for _, section_id in pairs
            ],
        },
    )


class TestReorderFilesSteps:
    def test_order_and_part_are_committed_together(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one = sample_parts[0].system_id
        response = _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, one),
                (sample_items[2].system_id, None),
            ],
        )
        assert response.status_code == 200
        items = response.json()["items"]
        assert [i["section_id"] for i in items] == [str(one), str(one), None]
        assert [i["position"] for i in items] == [1.0, 2.0, 3.0]

    def test_omitting_section_ids_leaves_every_step_filed_where_it_was(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one = sample_parts[0].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [(item.system_id, one) for item in sample_items],
        )
        # A pure reorder: same ids, no section_ids key at all.
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": [str(i.system_id) for i in reversed(sample_items)]},
        )
        assert response.status_code == 200
        assert all(i["section_id"] == str(one) for i in response.json()["items"])

    def test_a_step_is_unfiled_by_naming_no_part(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one = sample_parts[0].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [(item.system_id, one) for item in sample_items],
        )
        response = _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, one),
                (sample_items[2].system_id, None),
            ],
        )
        assert response.json()["items"][2]["section_id"] is None

    def test_a_mismatched_section_ids_length_is_rejected(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={
                "item_ids": [str(i.system_id) for i in sample_items],
                "section_ids": [str(sample_parts[0].system_id)],
            },
        )
        assert response.status_code == 400

    def test_another_lists_part_is_rejected(
        self, owner_client, db_session, sample_list, sample_items, sample_franchise
    ):
        other_list = models.OrderList(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            list_name="Other",
        )
        db_session.add(other_list)
        db_session.flush()
        foreign = models.OrderSection(
            system_id=uuid.uuid4(),
            list_id=other_list.system_id,
            position=1.0,
            section_name="Not mine",
        )
        db_session.add(foreign)
        db_session.flush()

        response = _file(
            owner_client,
            sample_list.system_id,
            [(item.system_id, foreign.system_id) for item in sample_items],
        )
        assert response.status_code == 400


def _reorder_with_parts(owner_client, list_id, item_ids, section_positions):
    """One reorder that also places every part - what moving a part commits."""
    return owner_client.put(
        f"/api/order/lists/{list_id}/reorder",
        json={
            "item_ids": [str(i) for i in item_ids],
            "section_positions": [
                {"section_id": str(section_id), "position": position}
                for section_id, position in section_positions
            ],
        },
    )


def _section_positions(owner_client, list_id):
    sections = owner_client.get(f"/api/order/lists/{list_id}").json()[
        "sections"
    ]
    return {s["system_id"]: s["position"] for s in sections}


def test_parts_have_no_reorder_route_of_their_own(
    owner_client, sample_list, sample_parts
):
    # Parts are placed by `section_positions` on the step reorder. A 1..N
    # renumbering of part ids cannot express an empty part sitting between
    # two steps, so the route that did that is gone rather than kept as a
    # second, wrong way to move a part.
    response = owner_client.put(
        f"/api/order/lists/{sample_list.system_id}/sections/reorder",
        json={"section_ids": [str(p.system_id) for p in reversed(sample_parts)]},
    )
    assert response.status_code in (404, 405)


class TestReorderPlacesParts:
    """
    `section_positions` moves the parts in the same commit as the steps.

    `sample_parts` is load-bearing in every refusal below: with no parts on the
    list, "every part exactly once" is satisfied by an empty payload and there
    is nothing for the validation to refuse.
    """

    def test_parts_and_steps_move_in_one_request(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        reversed_ids = [i.system_id for i in reversed(sample_items)]
        response = _reorder_with_parts(
            owner_client,
            sample_list.system_id,
            reversed_ids,
            [(two, 0.5), (one, 3.5)],
        )
        assert response.status_code == 200
        body = response.json()
        assert [i["system_id"] for i in body["items"]] == [str(i) for i in reversed_ids]
        assert [s["system_id"] for s in body["sections"]] == [str(two), str(one)]
        assert [s["position"] for s in body["sections"]] == [0.5, 3.5]

    def test_omitting_section_positions_leaves_every_part_where_it_was(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={"item_ids": [str(i.system_id) for i in reversed(sample_items)]},
        )
        assert response.status_code == 200
        assert _section_positions(owner_client, sample_list.system_id) == {
            str(sample_parts[0].system_id): 10.0,
            str(sample_parts[1].system_id): 11.0,
        }

    def test_a_duplicate_part_is_rejected(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        """Names every part, so only the duplicate check can refuse it."""
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        response = _reorder_with_parts(
            owner_client,
            sample_list.system_id,
            [i.system_id for i in sample_items],
            [(one, 0.5), (two, 1.5), (one, 2.5)],
        )
        assert response.status_code == 400
        assert _section_positions(owner_client, sample_list.system_id) == {
            str(one): 10.0,
            str(two): 11.0,
        }

    def test_a_missing_part_is_rejected(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        response = _reorder_with_parts(
            owner_client,
            sample_list.system_id,
            [i.system_id for i in sample_items],
            [(sample_parts[0].system_id, 0.5)],
        )
        assert response.status_code == 400

    def test_an_empty_list_of_parts_is_rejected_when_the_list_has_parts(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        response = _reorder_with_parts(
            owner_client,
            sample_list.system_id,
            [i.system_id for i in sample_items],
            [],
        )
        assert response.status_code == 400

    def test_another_lists_part_is_rejected(
        self, owner_client, db_session, sample_list, sample_items, sample_parts,
        sample_franchise,
    ):
        other_list = models.OrderList(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            list_name="Other",
        )
        db_session.add(other_list)
        db_session.flush()
        foreign = models.OrderSection(
            system_id=uuid.uuid4(),
            list_id=other_list.system_id,
            position=1.0,
            section_name="Not mine",
        )
        db_session.add(foreign)
        db_session.flush()

        response = _reorder_with_parts(
            owner_client,
            sample_list.system_id,
            [i.system_id for i in sample_items],
            [
                (sample_parts[0].system_id, 0.5),
                (sample_parts[1].system_id, 1.5),
                (foreign.system_id, 2.5),
            ],
        )
        assert response.status_code == 400
        assert foreign.position == 1.0

    def test_a_rejected_step_order_leaves_the_parts_untouched(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        """The parts are valid; the steps split a part. Neither is written."""
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        response = owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={
                "item_ids": [str(i.system_id) for i in sample_items],
                "section_ids": [str(one), None, str(one)],
                "section_positions": [
                    {"section_id": str(two), "position": 0.5},
                    {"section_id": str(one), "position": 1.0},
                ],
            },
        )
        assert response.status_code == 400
        assert _section_positions(owner_client, sample_list.system_id) == {
            str(one): 10.0,
            str(two): 11.0,
        }


class TestPartsStayContiguous:
    def test_an_unfiled_step_between_two_parts_is_allowed(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        """The position the tier was rewritten to express."""
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        response = _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, None),
                (sample_items[2].system_id, two),
            ],
        )
        assert response.status_code == 200

    def test_a_part_split_by_an_unfiled_step_is_rejected(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one = sample_parts[0].system_id
        response = _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, None),
                (sample_items[2].system_id, one),
            ],
        )
        assert response.status_code == 400

    def test_a_part_split_by_another_part_is_rejected(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        response = _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, two),
                (sample_items[2].system_id, one),
            ],
        )
        assert response.status_code == 400

    def test_a_rejected_split_leaves_the_stored_order_untouched(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        one = sample_parts[0].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, one),
                (sample_items[2].system_id, None),
            ],
        )
        owner_client.put(
            f"/api/order/lists/{sample_list.system_id}/reorder",
            json={
                "item_ids": [
                    str(sample_items[2].system_id),
                    str(sample_items[1].system_id),
                    str(sample_items[0].system_id),
                ],
                "section_ids": [str(one), None, str(one)],
            },
        )
        after = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert [i["system_id"] for i in after] == [
            str(sample_items[0].system_id),
            str(sample_items[1].system_id),
            str(sample_items[2].system_id),
        ]
        assert [i["section_id"] for i in after] == [str(one), str(one), None]


class TestPartsDoNotSortTheGuide:
    def test_reading_order_is_position_alone(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        """
        The retired rule read every unfiled step ahead of every part, so this
        order was unreachable. Now the unfiled step reads second, where its
        position puts it.
        """
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, None),
                (sample_items[2].system_id, two),
            ],
        )
        items = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert [i["section_id"] for i in items] == [str(one), None, str(two)]

    def test_a_part_reads_where_its_steps_read_not_where_its_position_says(
        self, owner_client, sample_list, sample_items, sample_parts
    ):
        # Part 2 carries the later section position, but its step reads first.
        one, two = sample_parts[0].system_id, sample_parts[1].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, two),
                (sample_items[1].system_id, one),
                (sample_items[2].system_id, one),
            ],
        )
        items = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert [i["section_id"] for i in items] == [str(two), str(one), str(one)]


class TestAddingAStepToAPart:
    def test_a_step_added_to_a_part_lands_at_the_end_of_that_part(
        self, owner_client, sample_list, sample_items, sample_parts, sample_anime
    ):
        """
        Appending to the end of the *list* would split every part the new step
        now sits behind, so it appends to the end of its own part instead.
        """
        one = sample_parts[0].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, one),
                (sample_items[2].system_id, None),
            ],
        )
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={
                "media_type": "anime",
                "entry_id": str(sample_anime.system_id),
                "section_id": str(one),
            },
        )
        assert response.status_code == 200

        items = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert [i["section_id"] for i in items] == [str(one), str(one), str(one), None]

    def test_an_unfiled_step_still_appends_to_the_end_of_the_list(
        self, owner_client, sample_list, sample_items, sample_parts, sample_anime
    ):
        one = sample_parts[0].system_id
        _file(
            owner_client,
            sample_list.system_id,
            [
                (sample_items[0].system_id, one),
                (sample_items[1].system_id, one),
                (sample_items[2].system_id, None),
            ],
        )
        owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        items = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert [i["section_id"] for i in items] == [str(one), str(one), None, None]

    def test_the_first_step_of_an_empty_part_appends_to_the_list(
        self, owner_client, sample_list, sample_items, sample_parts, sample_anime
    ):
        two = sample_parts[1].system_id
        owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/items",
            json={
                "media_type": "anime",
                "entry_id": str(sample_anime.system_id),
                "section_id": str(two),
            },
        )
        items = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert [i["section_id"] for i in items] == [None, None, None, str(two)]


# ---------------------------------------------------------------------------
# Duplicate
# ---------------------------------------------------------------------------


class TestDuplicateOrderList:
    """A copy the admin can edit without disturbing the original."""

    @pytest.fixture
    def copy_of_sample(self, owner_client, sample_list, sample_items):
        response = owner_client.post(
            f"/api/order/lists/{sample_list.system_id}/duplicate"
        )
        assert response.status_code == 200
        return response.json()

    def test_copy_is_a_new_list(self, copy_of_sample, sample_list):
        assert copy_of_sample["system_id"] != str(sample_list.system_id)

    def test_copy_is_named_after_the_source(self, copy_of_sample):
        assert copy_of_sample["list_name"] == "Chronological (Copy)"

    def test_copy_keeps_the_owner(self, copy_of_sample, sample_franchise):
        assert copy_of_sample["franchise_id"] == str(sample_franchise.system_id)

    def test_copy_keeps_type_and_sort_index(self, copy_of_sample, sample_list):
        assert copy_of_sample["list_type"] == sample_list.list_type
        assert copy_of_sample["sort_index"] == sample_list.sort_index

    def test_winner_flags_are_cleared(self, copy_of_sample, sample_list):
        """sample_list is the default; the copy must not steal that slot."""
        assert sample_list.is_default is True
        assert copy_of_sample["is_default"] is False
        assert copy_of_sample["is_most_recommended"] is False

    def test_every_step_is_copied(self, owner_client, copy_of_sample, sample_items):
        steps = owner_client.get(
            f"/api/order/lists/{copy_of_sample['system_id']}"
        ).json()["items"]
        assert len(steps) == len(sample_items)

    def test_step_fields_survive_the_copy(self, owner_client, copy_of_sample):
        steps = owner_client.get(
            f"/api/order/lists/{copy_of_sample['system_id']}"
        ).json()["items"]
        assert [(s["ep_start"], s["ep_end"]) for s in steps] == [
            (1, 10),
            (None, None),
            (11, 12),
        ]
        assert steps[1]["importance"] == "Optional"
        assert steps[1]["note"] == "Optional side story"
        assert [s["position"] for s in steps] == [1.0, 2.0, 3.0]

    def test_copied_steps_are_new_rows(
        self, owner_client, copy_of_sample, sample_items
    ):
        """Sharing item rows would make an edit to the copy hit the original."""
        steps = owner_client.get(
            f"/api/order/lists/{copy_of_sample['system_id']}"
        ).json()["items"]
        original_ids = {str(i.system_id) for i in sample_items}
        assert original_ids.isdisjoint({s["system_id"] for s in steps})

    def test_source_keeps_its_own_steps(self, owner_client, copy_of_sample, sample_list):
        steps = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert len(steps) == 3

    def test_editing_the_copy_leaves_the_source_alone(
        self, owner_client, copy_of_sample, sample_list
    ):
        steps = owner_client.get(
            f"/api/order/lists/{copy_of_sample['system_id']}"
        ).json()["items"]
        owner_client.patch(
            f"/api/order/items/{steps[0]['system_id']}", json={"ep_end": 4}
        )
        source = owner_client.get(
            f"/api/order/lists/{sample_list.system_id}"
        ).json()["items"]
        assert source[0]["ep_end"] == 10

    def test_item_count_is_reported(self, copy_of_sample, sample_items):
        assert copy_of_sample["item_count"] == len(sample_items)

    def test_nonexistent_id_returns_404(self, owner_client):
        response = owner_client.post(
            f"/api/order/lists/{uuid.uuid4()}/duplicate"
        )
        assert response.status_code == 404

    def test_guest_cannot_duplicate(self, client, sample_list):
        response = client.post(
            f"/api/order/lists/{sample_list.system_id}/duplicate"
        )
        assert response.status_code == 401


class TestDuplicateGeneratedList:
    """
    Duplicating a built-in is how it becomes editable: the generated steps are
    written out as real rows and auto_source is dropped.
    """

    @pytest.fixture
    def release_list(self, owner_client, orderable_franchise):
        return owner_client.post(
            f"/api/order/lists/release?franchise_id={orderable_franchise.system_id}"
        ).json()

    @pytest.fixture
    def copy_of_release(self, owner_client, release_list):
        response = owner_client.post(
            f"/api/order/lists/{release_list['system_id']}/duplicate"
        )
        assert response.status_code == 200
        return response.json()

    def test_copy_is_not_generated(self, copy_of_release):
        assert copy_of_release["auto_source"] is None

    def test_generated_steps_become_real_rows(
        self, owner_client, release_list, copy_of_release
    ):
        generated = owner_client.get(
            f"/api/order/lists/{release_list['system_id']}"
        ).json()["items"]
        copied = owner_client.get(
            f"/api/order/lists/{copy_of_release['system_id']}"
        ).json()["items"]
        assert len(generated) > 0
        assert [s["entry_id"] for s in copied] == [s["entry_id"] for s in generated]
        assert [s["media_type"] for s in copied] == [
            s["media_type"] for s in generated
        ]

    def test_copy_accepts_a_new_step(
        self, owner_client, copy_of_release, sample_anime
    ):
        """The whole point: the source refuses this, the copy must not."""
        response = owner_client.post(
            f"/api/order/lists/{copy_of_release['system_id']}/items",
            json={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
        )
        assert response.status_code == 200

    def test_source_stays_generated(self, owner_client, release_list, copy_of_release):
        row = owner_client.get(
            f"/api/order/lists/{release_list['system_id']}"
        ).json()
        assert row["auto_source"] == "release"
