"""
API integration tests for /api/media-relation.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models


@pytest.fixture
def second_anime(db_session, sample_franchise):
    a = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Second Season",
    )
    db_session.add(a)
    db_session.flush()
    return a


@pytest.fixture
def sample_manga_entry(db_session, sample_franchise):
    m = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        manga_name_en="Source Manga",
    )
    db_session.add(m)
    db_session.flush()
    return m


# ---------------------------------------------------------------------------
# Kinds
# ---------------------------------------------------------------------------


def test_kinds_lists_the_fifteen_user_facing_choices(client):
    res = client.get("/api/media-relation/kinds")
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 15
    keys = {k["key"] for k in body}
    assert "prequel" in keys
    prequel = next(k for k in body if k["key"] == "prequel")
    assert prequel["label"] == "Prequel"
    assert prequel["stored_as"] == "sequel"
    sequel = next(k for k in body if k["key"] == "sequel")
    assert sequel["inverse_label"] == "Prequel"
    assert sequel["family"] == "timeline"
    corresponding = next(k for k in body if k["key"] == "corresponding")
    assert corresponding["inverse_label"] == "Corresponding"
    assert corresponding["family"] == "equivalence"
    dlc = next(k for k in body if k["key"] == "dlc")
    assert dlc["label"] == "DLC"
    assert dlc["inverse_label"] == "Base Game"
    assert dlc["family"] == "branch"
    assert dlc["symmetric"] is False
    related = next(k for k in body if k["key"] == "related")
    assert related["inverse_label"] == "Related"
    assert related["family"] == "branch"
    assert related["symmetric"] is True


# ---------------------------------------------------------------------------
# Create + normalization
# ---------------------------------------------------------------------------


def test_creating_a_prequel_stores_a_swapped_sequel_row(
    owner_client, db_session, sample_anime, second_anime
):
    res = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(second_anime.system_id),
            "kind": "prequel",
            "to_type": "anime",
            "to_id": str(sample_anime.system_id),
        },
    )
    assert res.status_code == 201, res.text

    row = db_session.query(models.MediaRelation).one()
    assert row.relation_type == "sequel"
    # The endpoints swapped: sample_anime is the sequel of second_anime.
    assert row.from_id == sample_anime.system_id
    assert row.to_id == second_anime.system_id


def test_creating_a_cross_media_type_adaptation(
    owner_client, sample_anime, sample_manga_entry
):
    res = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(sample_anime.system_id),
            "kind": "adaptation",
            "to_type": "manga",
            "to_id": str(sample_manga_entry.system_id),
            "remark": "anime adapts vols 1-7",
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["relation_type"] == "adaptation"


def test_the_same_alternative_entered_from_either_side_is_one_row(
    owner_client, db_session, sample_anime, second_anime
):
    first = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "alternative",
            "to_type": "anime", "to_id": str(second_anime.system_id),
        },
    )
    assert first.status_code == 201

    second = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "alternative",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    )
    assert second.status_code == 409
    assert "already" in second.json()["detail"].lower()
    assert db_session.query(models.MediaRelation).count() == 1


def test_the_same_corresponding_entered_from_either_side_is_one_row(
    owner_client, db_session, sample_anime, second_anime
):
    # Corresponding is symmetric for the same reason Alternative is, so it has
    # to collapse the same way: three Fate/stay night routes are three rows,
    # and entering one of them from the other end must not make it a fourth.
    first = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "corresponding",
            "to_type": "anime", "to_id": str(second_anime.system_id),
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["relation_type"] == "corresponding"

    second = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "corresponding",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    )
    assert second.status_code == 409
    assert "already" in second.json()["detail"].lower()
    assert db_session.query(models.MediaRelation).count() == 1


def test_the_same_related_entered_from_either_side_is_one_row(
    owner_client, db_session, sample_anime, second_anime
):
    # Related is symmetric, so it collapses the way Alternative does: the loose
    # link entered from the other end is the same fact, not a second row.
    first = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "related",
            "to_type": "anime", "to_id": str(second_anime.system_id),
        },
    )
    assert first.status_code == 201, first.text
    assert first.json()["relation_type"] == "related"

    second = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "related",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    )
    assert second.status_code == 409
    assert "already" in second.json()["detail"].lower()
    assert db_session.query(models.MediaRelation).count() == 1


def test_a_related_chain_does_not_expand_on_the_entry_page(
    owner_client, client, db_session, sample_franchise, sample_anime, second_anime
):
    # Related claims no sameness, so unlike Corresponding a chain of them
    # implies nothing: the entry page shows the stored neighbour only.
    third = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Third Work",
    )
    db_session.add(third)
    db_session.flush()

    for left, right in ((sample_anime, second_anime), (second_anime, third)):
        res = owner_client.post(
            "/api/media-relation/",
            json={
                "from_type": "anime", "from_id": str(left.system_id),
                "kind": "related",
                "to_type": "anime", "to_id": str(right.system_id),
            },
        )
        assert res.status_code == 201, res.text

    entry = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
    )
    assert entry.status_code == 200
    rows = entry.json()
    assert [r["other"]["entry_id"] for r in rows] == [str(second_anime.system_id)]
    assert rows[0]["label"] == "Related"


@pytest.fixture
def two_games(db_session, sample_franchise):
    made = []
    for name in ("Base Game", "Expansion"):
        g = models.Game(
            system_id=uuid.uuid4(),
            franchise_id=sample_franchise.system_id,
            game_name_en=name,
        )
        db_session.add(g)
        made.append(g)
    db_session.flush()
    return made


def _post(client, left_type, left, kind, right_type, right):
    return client.post(
        "/api/media-relation/",
        json={
            "from_type": left_type, "from_id": str(left.system_id),
            "kind": kind,
            "to_type": right_type, "to_id": str(right.system_id),
        },
    )


def test_a_dlc_reads_as_base_game_from_the_other_side(
    owner_client, client, two_games
):
    # Directional: the row stores the DLC as `from`, and the base game's page
    # reads the same row back through the inverse label.
    base_game, expansion = two_games
    res = _post(owner_client, "game", expansion, "dlc", "game", base_game)
    assert res.status_code == 201, res.text
    assert res.json()["relation_type"] == "dlc"

    base = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "game", "entry_id": str(base_game.system_id)},
    ).json()
    dlc = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "game", "entry_id": str(expansion.system_id)},
    ).json()
    assert [r["label"] for r in base] == ["DLC"]
    assert [r["label"] for r in dlc] == ["Base Game"]


def test_a_dlc_may_join_a_game_and_an_h_game(
    owner_client, db_session, sample_franchise, two_games
):
    h_game = models.HGame(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        h_game_name_en="Adult Expansion",
    )
    db_session.add(h_game)
    db_session.flush()
    res = _post(owner_client, "h-game", h_game, "dlc", "game", two_games[0])
    assert res.status_code == 201, res.text


def test_a_dlc_with_a_media_entry_that_is_not_a_game_is_refused(
    owner_client, db_session, sample_anime, two_games
):
    # Either end: the anime as the DLC, and as the base game.
    for left_type, left, right_type, right in (
        ("anime", sample_anime, "game", two_games[0]),
        ("game", two_games[0], "anime", sample_anime),
    ):
        res = _post(owner_client, left_type, left, "dlc", right_type, right)
        assert res.status_code == 422, res.text
        assert "game" in res.json()["detail"].lower()
    assert db_session.query(models.MediaRelation).count() == 0
    # The mirror: the same pair takes any other kind.
    res = _post(owner_client, "anime", sample_anime, "adaptation", "game", two_games[0])
    assert res.status_code == 201, res.text


def test_patching_a_relation_into_a_dlc_off_games_is_refused(
    owner_client, db_session, sample_anime, second_anime, two_games
):
    created = _post(
        owner_client, "anime", second_anime, "sequel", "anime", sample_anime
    ).json()
    res = owner_client.patch(
        f"/api/media-relation/{created['system_id']}", json={"kind": "dlc"}
    )
    assert res.status_code == 422
    db_session.expire_all()
    assert db_session.query(models.MediaRelation).one().relation_type == "sequel"

    # The mirror: between two games the same edit is taken.
    games = _post(owner_client, "game", two_games[1], "related", "game", two_games[0]).json()
    res = owner_client.patch(
        f"/api/media-relation/{games['system_id']}", json={"kind": "dlc"}
    )
    assert res.status_code == 200, res.text


@pytest.mark.parametrize("reverse", [False, True])
def test_a_second_relation_on_a_related_pair_is_refused(
    owner_client, db_session, sample_anime, second_anime, reverse
):
    # One relation per pair, whatever the kinds and whichever way round.
    first = _post(owner_client, "anime", sample_anime, "alternative", "anime", second_anime)
    assert first.status_code == 201, first.text

    left, right = (second_anime, sample_anime) if reverse else (sample_anime, second_anime)
    res = _post(owner_client, "anime", left, "sequel", "anime", right)
    assert res.status_code == 409
    assert "already related (Alternative)" in res.json()["detail"]
    assert db_session.query(models.MediaRelation).count() == 1


def test_a_pair_only_a_chain_implies_takes_a_relation(
    owner_client, db_session, sample_franchise, sample_anime, second_anime
):
    # A-alt-B and B-alt-C imply A-alt-C, but no row joins A and C, so the
    # pair is free. The mirror, A-B, is refused.
    third = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Third Work",
    )
    db_session.add(third)
    db_session.flush()
    for left, right in ((sample_anime, second_anime), (second_anime, third)):
        assert _post(owner_client, "anime", left, "alternative", "anime", right).status_code == 201

    assert _post(owner_client, "anime", third, "sequel", "anime", sample_anime).status_code == 201
    assert _post(owner_client, "anime", second_anime, "sequel", "anime", sample_anime).status_code == 409


def test_a_pair_stored_twice_stays_editable(
    owner_client, db_session, sample_anime, second_anime
):
    # Rows stored before the rule, or restored by a Pull: both are kept, and
    # either can still be re-kinded, swapped or remarked.
    rows = []
    for kind in ("alternative", "corresponding"):
        row = models.MediaRelation(
            system_id=uuid.uuid4(),
            from_type="anime", from_id=sample_anime.system_id,
            relation_type=kind,
            to_type="anime", to_id=second_anime.system_id,
        )
        db_session.add(row)
        rows.append(row)
    db_session.flush()

    res = owner_client.patch(
        f"/api/media-relation/{rows[1].system_id}", json={"kind": "sequel"}
    )
    assert res.status_code == 200, res.text
    res = owner_client.patch(
        f"/api/media-relation/{rows[1].system_id}", json={"remark": "kept"}
    )
    assert res.status_code == 200, res.text
    db_session.expire_all()
    assert db_session.query(models.MediaRelation).count() == 2


def test_self_relation_is_refused(owner_client, sample_anime):
    res = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "alternative",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    )
    assert res.status_code == 409
    assert "itself" in res.json()["detail"].lower()


def test_an_unknown_kind_is_refused(owner_client, sample_anime, second_anime):
    res = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "nemesis",
            "to_type": "anime", "to_id": str(second_anime.system_id),
        },
    )
    assert res.status_code == 400
    assert "nemesis" in res.json()["detail"]


def test_an_unknown_media_type_is_refused(owner_client, sample_anime):
    res = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "sequel",
            "to_type": "podcast", "to_id": str(uuid.uuid4()),
        },
    )
    assert res.status_code == 400


def test_a_nonexistent_entry_is_refused(owner_client, sample_anime):
    res = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(uuid.uuid4()),
        },
    )
    assert res.status_code == 400


def test_creating_requires_admin(client, sample_anime, second_anime):
    res = client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(second_anime.system_id),
        },
    )
    assert res.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------


def test_for_entry_returns_both_directions_with_correct_labels(
    owner_client, client, sample_anime, second_anime
):
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    )

    forward = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "anime", "entry_id": str(second_anime.system_id)},
    ).json()
    # second_anime is the sequel, so the far entry (sample_anime) is its Prequel.
    assert forward[0]["label"] == "Prequel"

    reverse = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
    ).json()
    assert reverse[0]["label"] == "Sequel"
    assert reverse[0]["other"]["display_name"] == second_anime.display_name


def test_for_entry_is_public(client, sample_anime):
    res = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
    )
    assert res.status_code == 200
    assert res.json() == []


def test_scope_listing_returns_relations_within_a_franchise(
    owner_client, client, sample_franchise, sample_anime, second_anime
):
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    )
    res = client.get(
        "/api/media-relation/",
        params={"franchise_id": str(sample_franchise.system_id)},
    )
    assert res.status_code == 200
    assert len(res.json()) == 1


def test_scope_listing_can_be_a_series(
    owner_client, client, db_session, sample_series, sample_anime, second_anime,
    sample_manga_entry,
):
    # sample_anime joins the series; the other two stay franchise-only. The
    # relation between those two touches no series entry, so a series listing
    # that widened to the franchise would return it as well.
    sample_anime.series_id = sample_series.system_id
    db_session.flush()
    for from_type, from_entry, to_type, to_entry in (
        ("anime", second_anime, "anime", sample_anime),
        ("manga", sample_manga_entry, "anime", second_anime),
    ):
        created = owner_client.post(
            "/api/media-relation/",
            json={
                "from_type": from_type, "from_id": str(from_entry.system_id),
                "kind": "sequel",
                "to_type": to_type, "to_id": str(to_entry.system_id),
            },
        )
        assert created.status_code in (200, 201), created.text

    res = client.get(
        "/api/media-relation/",
        params={"series_id": str(sample_series.system_id)},
    )
    assert res.status_code == 200
    rows = res.json()
    assert len(rows) == 1
    assert str(sample_anime.system_id) in {rows[0]["from_id"], rows[0]["to_id"]}


def test_scope_listing_requires_exactly_one_scope(client):
    assert client.get("/api/media-relation/").status_code == 400
    assert (
        client.get(
            "/api/media-relation/",
            params={"franchise_id": str(uuid.uuid4()), "series_id": str(uuid.uuid4())},
        ).status_code
        == 400
    )


# ---------------------------------------------------------------------------
# Update + delete
# ---------------------------------------------------------------------------


def test_patching_the_kind_renormalizes(
    owner_client, db_session, sample_anime, second_anime
):
    created = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    ).json()

    res = owner_client.patch(
        f"/api/media-relation/{created['system_id']}",
        json={"kind": "prequel"},
    )
    assert res.status_code == 200

    db_session.expire_all()
    row = db_session.query(models.MediaRelation).one()
    # Still a sequel row, but now pointing the other way.
    assert row.relation_type == "sequel"
    assert row.from_id == sample_anime.system_id
    assert row.to_id == second_anime.system_id


def test_patching_only_the_remark_leaves_direction_alone(
    owner_client, db_session, sample_anime, second_anime
):
    created = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    ).json()

    res = owner_client.patch(
        f"/api/media-relation/{created['system_id']}",
        json={"remark": "picks up right after"},
    )
    assert res.status_code == 200
    assert res.json()["remark"] == "picks up right after"

    db_session.expire_all()
    row = db_session.query(models.MediaRelation).one()
    assert row.from_id == second_anime.system_id


def test_swapping_flips_the_stored_endpoints(
    owner_client, db_session, sample_anime, sample_manga_entry
):
    # Adaptation has no inverse input kind, so a swap is the only way to say
    # the derivation runs the other way.
    created = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "adaptation",
            "to_type": "manga", "to_id": str(sample_manga_entry.system_id),
        },
    ).json()

    res = owner_client.patch(
        f"/api/media-relation/{created['system_id']}",
        json={"swap": True},
    )
    assert res.status_code == 200

    db_session.expire_all()
    row = db_session.query(models.MediaRelation).one()
    assert row.relation_type == "adaptation"
    assert (row.from_type, row.from_id) == ("manga", sample_manga_entry.system_id)
    assert (row.to_type, row.to_id) == ("anime", sample_anime.system_id)


def test_swapping_a_symmetric_kind_leaves_the_row_alone(
    owner_client, db_session, sample_anime, second_anime
):
    # Alternative sorts its endpoints, so both directions are the same row.
    # The swap normalizes straight back rather than erroring.
    created = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "alternative",
            "to_type": "anime", "to_id": str(second_anime.system_id),
        },
    ).json()

    res = owner_client.patch(
        f"/api/media-relation/{created['system_id']}",
        json={"swap": True},
    )
    assert res.status_code == 200

    db_session.expire_all()
    row = db_session.query(models.MediaRelation).one()
    assert str(row.from_id) == created["from_id"]
    assert str(row.to_id) == created["to_id"]


def test_swapping_into_an_existing_relation_is_refused(
    owner_client, db_session, sample_anime, sample_manga_entry
):
    # The flipped row would duplicate one already stored, which the unique
    # index would otherwise turn into a 500.
    kept = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "manga", "from_id": str(sample_manga_entry.system_id),
            "kind": "adaptation",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    ).json()
    # The second row of the pair is one stored before the one-relation rule:
    # create would refuse it now.
    other_row = models.MediaRelation(
        system_id=uuid.uuid4(),
        from_type="anime", from_id=sample_anime.system_id,
        relation_type="adaptation",
        to_type="manga", to_id=sample_manga_entry.system_id,
    )
    db_session.add(other_row)
    db_session.flush()
    other = {"system_id": str(other_row.system_id)}

    res = owner_client.patch(
        f"/api/media-relation/{other['system_id']}",
        json={"swap": True},
    )
    assert res.status_code == 409

    db_session.expire_all()
    assert db_session.query(models.MediaRelation).count() == 2
    assert kept["system_id"] != other["system_id"]


def test_swapping_and_changing_the_kind_together(
    owner_client, db_session, sample_anime, sample_manga_entry
):
    created = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(sample_anime.system_id),
            "kind": "adaptation",
            "to_type": "manga", "to_id": str(sample_manga_entry.system_id),
        },
    ).json()

    res = owner_client.patch(
        f"/api/media-relation/{created['system_id']}",
        json={"swap": True, "kind": "side_story"},
    )
    assert res.status_code == 200

    db_session.expire_all()
    row = db_session.query(models.MediaRelation).one()
    assert row.relation_type == "side_story"
    assert (row.from_type, row.from_id) == ("manga", sample_manga_entry.system_id)


def test_deleting_removes_the_row(
    owner_client, db_session, sample_anime, second_anime
):
    created = owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime", "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime", "to_id": str(sample_anime.system_id),
        },
    ).json()

    res = owner_client.delete(f"/api/media-relation/{created['system_id']}")
    assert res.status_code == 200
    assert db_session.query(models.MediaRelation).count() == 0


def test_deleting_an_unknown_id_is_404(owner_client):
    assert owner_client.delete(
        f"/api/media-relation/{uuid.uuid4()}"
    ).status_code == 404


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------


def test_graph_lists_every_scope_entry_including_unconnected_ones(
    client, sample_franchise, sample_anime, second_anime
):
    # No relations exist between them, yet both must be drawable: you cannot
    # drag a line from a node that is not on the canvas.
    res = client.get(
        "/api/media-relation/graph",
        params={"franchise_id": str(sample_franchise.system_id)},
    )
    assert res.status_code == 200
    body = res.json()
    keys = {n["key"] for n in body["nodes"]}
    assert f"anime:{sample_anime.system_id}" in keys
    assert f"anime:{second_anime.system_id}" in keys
    assert all(n["in_scope"] for n in body["nodes"])
    assert body["edges"] == []


def test_graph_edges_carry_both_labels_and_the_family(
    owner_client, client, sample_franchise, sample_anime, second_anime
):
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime",
            "to_id": str(sample_anime.system_id),
            "remark": "the direct continuation",
        },
    )

    body = client.get(
        "/api/media-relation/graph",
        params={"franchise_id": str(sample_franchise.system_id)},
    ).json()

    assert len(body["edges"]) == 1
    edge = body["edges"][0]
    assert edge["from"] == f"anime:{second_anime.system_id}"
    assert edge["to"] == f"anime:{sample_anime.system_id}"
    assert edge["relation_type"] == "sequel"
    assert edge["label"] == "Sequel"
    assert edge["inverse_label"] == "Prequel"
    assert edge["family"] == "timeline"
    assert edge["remark"] == "the direct continuation"


def test_graph_adds_a_ghost_node_for_an_out_of_scope_endpoint(
    owner_client, client, db_session, sample_franchise, sample_anime
):
    import uuid as _uuid

    from app import models

    other_franchise = models.Franchise(
        system_id=_uuid.uuid4(), franchise_name_en="Somewhere Else"
    )
    db_session.add(other_franchise)
    db_session.flush()
    outsider = models.Anime(
        system_id=_uuid.uuid4(),
        franchise_id=other_franchise.system_id,
        anime_name_en="Outside Entry",
    )
    db_session.add(outsider)
    db_session.flush()

    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(sample_anime.system_id),
            "kind": "spin_off",
            "to_type": "anime",
            "to_id": str(outsider.system_id),
        },
    )

    body = client.get(
        "/api/media-relation/graph",
        params={"franchise_id": str(sample_franchise.system_id)},
    ).json()

    ghost = next(
        n for n in body["nodes"] if n["key"] == f"anime:{outsider.system_id}"
    )
    assert ghost["in_scope"] is False
    assert ghost["missing"] is False
    assert ghost["display_name"] == "Outside Entry"
    assert ghost["franchise_id"] == str(other_franchise.system_id)


def test_graph_draws_no_ghost_for_a_deleted_entry(
    owner_client, client, db_session, sample_franchise, sample_anime
):
    """
    Deleting the far end of a relation takes the relation with it, so the
    canvas has no missing node to draw. The out-of-scope ghost is checked
    present first, so its absence afterwards is the delete's doing.
    """
    other_franchise = models.Franchise(
        system_id=uuid.uuid4(), franchise_type="Manga", franchise_name_en="Elsewhere"
    )
    db_session.add(other_franchise)
    db_session.flush()
    manga = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=other_franchise.system_id,
        manga_name_en="Gone Soon",
    )
    db_session.add(manga)
    db_session.flush()
    db_session.add(
        models.MediaRelation(
            system_id=uuid.uuid4(),
            from_type="anime",
            from_id=sample_anime.system_id,
            relation_type="adaptation",
            to_type="manga",
            to_id=manga.system_id,
        )
    )
    db_session.flush()
    key = f"manga:{manga.system_id}"

    def graph():
        return client.get(
            "/api/media-relation/graph",
            params={"franchise_id": str(sample_franchise.system_id)},
        ).json()

    before = graph()
    assert any(n["key"] == key for n in before["nodes"])
    assert len(before["edges"]) == 1

    res = owner_client.delete(f"/api/manga/{manga.system_id}")
    assert res.status_code == 200, res.text
    db_session.expire_all()

    after = graph()
    assert all(n["key"] != key for n in after["nodes"])
    assert all(not n["missing"] for n in after["nodes"])
    assert after["edges"] == []


def test_graph_scope_can_be_a_collection(
    client, db_session, sample_franchise, sample_anime
):
    from app import models

    collection = models.Collection(collection_name_en="A Collection")
    db_session.add(collection)
    db_session.flush()
    sample_franchise.collection_id = collection.system_id
    db_session.flush()

    body = client.get(
        "/api/media-relation/graph",
        params={"collection_id": str(collection.system_id)},
    ).json()

    assert f"anime:{sample_anime.system_id}" in {n["key"] for n in body["nodes"]}


def test_graph_scope_can_be_a_series(
    client, db_session, sample_series, sample_anime, second_anime
):
    # Only the first anime joins the series; the second stays franchise-only,
    # so a series graph must draw one node and not the other.
    sample_anime.series_id = sample_series.system_id
    db_session.flush()

    body = client.get(
        "/api/media-relation/graph",
        params={"series_id": str(sample_series.system_id)},
    ).json()

    keys = {n["key"] for n in body["nodes"]}
    assert f"anime:{sample_anime.system_id}" in keys
    assert f"anime:{second_anime.system_id}" not in keys


def test_graph_series_scope_ghosts_a_sibling_outside_the_series(
    owner_client, client, db_session, sample_series, sample_anime, second_anime
):
    # A relation to an entry in the same franchise but a different series is
    # out of scope here, so it has to arrive as a ghost rather than vanish.
    sample_anime.series_id = sample_series.system_id
    db_session.flush()
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime",
            "to_id": str(sample_anime.system_id),
        },
    )

    body = client.get(
        "/api/media-relation/graph",
        params={"series_id": str(sample_series.system_id)},
    ).json()

    ghost = next(n for n in body["nodes"] if not n["in_scope"])
    assert ghost["key"] == f"anime:{second_anime.system_id}"
    assert ghost["missing"] is False
    assert len(body["edges"]) == 1


def test_graph_requires_exactly_one_scope(client):
    assert client.get("/api/media-relation/graph").status_code == 400
    assert (
        client.get(
            "/api/media-relation/graph",
            params={"franchise_id": str(uuid.uuid4()), "collection_id": str(uuid.uuid4())},
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/api/media-relation/graph",
            params={"franchise_id": str(uuid.uuid4()), "series_id": str(uuid.uuid4())},
        ).status_code
        == 400
    )


def test_graph_is_public(client, sample_franchise):
    res = client.get(
        "/api/media-relation/graph",
        params={"franchise_id": str(sample_franchise.system_id)},
    )
    assert res.status_code == 200


# ---------------------------------------------------------------------------
# Reset a whole scope
# ---------------------------------------------------------------------------


def test_resetting_a_franchise_clears_every_relation_it_draws(
    owner_client, db_session, sample_franchise, sample_anime, second_anime
):
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime",
            "to_id": str(sample_anime.system_id),
        },
    )

    res = owner_client.delete(
        "/api/media-relation/scope",
        params={"franchise_id": str(sample_franchise.system_id)},
    )

    assert res.status_code == 200
    assert res.json()["deleted"] == 1
    assert db_session.query(models.MediaRelation).count() == 0


def test_resetting_removes_a_link_reaching_out_of_the_scope(
    owner_client, db_session, sample_franchise, sample_anime
):
    # A cross-franchise link is drawn on this canvas as a ghost, so Reset has
    # to take it too - otherwise the press leaves a line still on screen.
    other_franchise = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_type="Anime",
        franchise_name_en="Other Franchise",
    )
    db_session.add(other_franchise)
    db_session.flush()
    outsider = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=other_franchise.system_id,
        anime_name_en="Outsider",
    )
    db_session.add(outsider)
    db_session.flush()
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(outsider.system_id),
            "kind": "sequel",
            "to_type": "anime",
            "to_id": str(sample_anime.system_id),
        },
    )

    res = owner_client.delete(
        "/api/media-relation/scope",
        params={"franchise_id": str(sample_franchise.system_id)},
    )

    assert res.json()["deleted"] == 1
    assert db_session.query(models.MediaRelation).count() == 0


def test_resetting_one_scope_leaves_an_unrelated_franchise_alone(
    owner_client, db_session, sample_franchise, sample_anime, second_anime
):
    other = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_type="Anime",
        franchise_name_en="Untouched Franchise",
    )
    db_session.add(other)
    db_session.flush()
    left = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=other.system_id,
        anime_name_en="Untouched One",
    )
    right = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=other.system_id,
        anime_name_en="Untouched Two",
    )
    db_session.add_all([left, right])
    db_session.flush()
    for pair in ((second_anime, sample_anime), (right, left)):
        owner_client.post(
            "/api/media-relation/",
            json={
                "from_type": "anime",
                "from_id": str(pair[0].system_id),
                "kind": "sequel",
                "to_type": "anime",
                "to_id": str(pair[1].system_id),
            },
        )

    res = owner_client.delete(
        "/api/media-relation/scope",
        params={"franchise_id": str(sample_franchise.system_id)},
    )

    assert res.json()["deleted"] == 1
    remaining = db_session.query(models.MediaRelation).all()
    assert len(remaining) == 1
    assert str(remaining[0].to_id) == str(left.system_id)


def test_resetting_a_series_takes_only_that_series(
    owner_client, db_session, sample_series, sample_anime, second_anime
):
    # second_anime shares the franchise but not the series, so the row is
    # drawn on the series canvas as a ghost link and goes with the reset.
    sample_anime.series_id = sample_series.system_id
    db_session.flush()
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(second_anime.system_id),
            "kind": "sequel",
            "to_type": "anime",
            "to_id": str(sample_anime.system_id),
        },
    )

    res = owner_client.delete(
        "/api/media-relation/scope",
        params={"series_id": str(sample_series.system_id)},
    )

    assert res.json()["deleted"] == 1
    assert db_session.query(models.MediaRelation).count() == 0


def test_resetting_a_collection_covers_its_franchises(
    owner_client, db_session, sample_collection, sample_collected_franchise
):
    first = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_collected_franchise.system_id,
        anime_name_en="Collected One",
    )
    second = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_collected_franchise.system_id,
        anime_name_en="Collected Two",
    )
    db_session.add_all([first, second])
    db_session.flush()
    owner_client.post(
        "/api/media-relation/",
        json={
            "from_type": "anime",
            "from_id": str(second.system_id),
            "kind": "sequel",
            "to_type": "anime",
            "to_id": str(first.system_id),
        },
    )

    res = owner_client.delete(
        "/api/media-relation/scope",
        params={"collection_id": str(sample_collection.system_id)},
    )

    assert res.json()["deleted"] == 1
    assert db_session.query(models.MediaRelation).count() == 0


def test_resetting_an_empty_scope_is_not_an_error(owner_client, sample_franchise):
    res = owner_client.delete(
        "/api/media-relation/scope",
        params={"franchise_id": str(sample_franchise.system_id)},
    )
    assert res.status_code == 200
    assert res.json()["deleted"] == 0


def test_reset_requires_exactly_one_scope(owner_client):
    assert owner_client.delete("/api/media-relation/scope").status_code == 400
    assert (
        owner_client.delete(
            "/api/media-relation/scope",
            params={
                "franchise_id": str(uuid.uuid4()),
                "series_id": str(uuid.uuid4()),
            },
        ).status_code
        == 400
    )


def test_reset_requires_admin(client, sample_franchise):
    res = client.delete(
        "/api/media-relation/scope",
        params={"franchise_id": str(sample_franchise.system_id)},
    )
    assert res.status_code in (401, 403)


def test_a_corresponding_chain_expands_on_the_entry_page_but_not_the_graph(
    owner_client, client, db_session, sample_franchise, sample_anime, second_anime
):
    # The two halves of one rule, pinned together because they only make sense
    # as a pair: a chain of peers reads as a set on an entry's page, while the
    # canvas keeps drawing the rows an admin wrote. Three routes are two lines
    # there, not three - and a bigger group would be a mesh rather than a
    # picture.
    third = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Third Route",
    )
    db_session.add(third)
    db_session.flush()

    for left, right in ((sample_anime, second_anime), (second_anime, third)):
        res = owner_client.post(
            "/api/media-relation/",
            json={
                "from_type": "anime", "from_id": str(left.system_id),
                "kind": "corresponding",
                "to_type": "anime", "to_id": str(right.system_id),
            },
        )
        assert res.status_code == 201, res.text

    # The entry page sees both peers, the far one marked as inferred.
    entry = client.get(
        "/api/media-relation/for-entry",
        params={"media_type": "anime", "entry_id": str(sample_anime.system_id)},
    )
    assert entry.status_code == 200
    rows = entry.json()
    assert len(rows) == 2
    by_id = {r["other"]["entry_id"]: r for r in rows}
    assert by_id[str(second_anime.system_id)]["derived"] is False
    inferred = by_id[str(third.system_id)]
    assert inferred["derived"] is True
    assert inferred["system_id"] is None
    assert inferred["via"] == "Second Season"
    assert inferred["label"] == "Corresponding"

    # The canvas holds the two stored rows and nothing else.
    graph = client.get(
        "/api/media-relation/graph",
        params={"franchise_id": str(sample_franchise.system_id)},
    )
    assert graph.status_code == 200
    edges = graph.json()["edges"]
    assert len(edges) == 2
    drawn = {
        frozenset((e["from"], e["to"]))
        for e in edges
    }
    assert drawn == {
        frozenset((f"anime:{sample_anime.system_id}", f"anime:{second_anime.system_id}")),
        frozenset((f"anime:{second_anime.system_id}", f"anime:{third.system_id}")),
    }
    assert all(e["relation_type"] == "corresponding" for e in edges)
