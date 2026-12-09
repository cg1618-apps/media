"""Reading and replacing an entry's credits and tags in one call."""

import pytest

from app import models


def _anime(db_session):
    a = models.Anime(anime_name_cn="測試")
    db_session.add(a)
    db_session.commit()
    return a


def test_read_returns_empty_maps_for_a_bare_entry(client, db_session):
    a = _anime(db_session)
    body = client.get(f"/api/credits/anime/{a.system_id}").json()
    assert body == {"credits": {}, "tags": {}}


def test_replace_then_read_round_trips(owner_client, client, db_session):
    a = _anime(db_session)
    owner_client.put(
        f"/api/credits/anime/{a.system_id}",
        json={
            "credits": {"studio": ["MAPPA"], "director": ["新海誠"]},
            "tags": {"genre_main": ["Action"]},
        },
    )
    body = client.get(f"/api/credits/anime/{a.system_id}").json()
    assert body["credits"]["studio"] == ["MAPPA"]
    assert body["tags"]["genre_main"] == ["Action"]


def test_replace_only_touches_the_roles_named(owner_client, client, db_session):
    a = _anime(db_session)
    owner_client.put(
        f"/api/credits/anime/{a.system_id}",
        json={"credits": {"studio": ["MAPPA"], "director": ["新海誠"]}, "tags": {}},
    )
    owner_client.put(
        f"/api/credits/anime/{a.system_id}",
        json={"credits": {"director": []}, "tags": {}},
    )
    body = client.get(f"/api/credits/anime/{a.system_id}").json()
    assert body["credits"]["studio"] == ["MAPPA"]
    assert "director" not in body["credits"]


def test_a_role_the_media_type_does_not_have_is_rejected(owner_client, db_session):
    a = _anime(db_session)
    r = owner_client.put(
        f"/api/credits/anime/{a.system_id}",
        json={"credits": {"author": ["X"]}, "tags": {}},
    )
    assert r.status_code == 422


def test_an_unknown_media_type_is_rejected(client):
    import uuid

    assert client.get(f"/api/credits/nope/{uuid.uuid4()}").status_code == 400


def test_a_missing_entry_is_a_404(client):
    import uuid

    assert client.get(f"/api/credits/anime/{uuid.uuid4()}").status_code == 404


def test_writes_require_admin(client, db_session):
    a = _anime(db_session)
    r = client.put(
        f"/api/credits/anime/{a.system_id}", json={"credits": {}, "tags": {}}
    )
    assert r.status_code in (401, 403)


def test_exclusive_source_rejects_a_second_value(owner_client, sample_anime):
    r = owner_client.put(
        f"/api/credits/anime/{sample_anime.system_id}",
        json={"tags": {"exclusive_source": ["Netflix", "Crunchyroll"]}},
    )
    assert r.status_code == 422


def test_anime_payload_carries_linkable_studio_refs(
    owner_client, db_session, sample_anime
):
    studio = models.Studio(name_en="MAPPA")
    db_session.add(studio)
    db_session.flush()
    db_session.add(
        models.MediaCredit(
            media_id=sample_anime.system_id,
            role="studio",
            studio_id=studio.system_id,
            position=0,
        )
    )
    db_session.commit()

    body = owner_client.get(f"/api/anime/{sample_anime.system_id}").json()
    assert body["studio"] == "MAPPA"          # legacy string, unchanged
    # public_id rides along so the page can build /studio/<id>/<slug> without
    # a second fetch; the UUID stays for every other call.
    assert body["studio_refs"] == [
        {
            "system_id": str(studio.system_id),
            "public_id": studio.public_id,
            "display_name": "MAPPA",
        }
    ]


def test_manga_genre_and_label_round_trip_onto_its_detail(
    owner_client, client, manga_entry
):
    """
    Genre Main, Genre Sub and Label serve every mainstream type, not only
    anime. A write through /api/credits lands on the manga's own detail
    response under the field key.
    """
    r = owner_client.put(
        f"/api/credits/manga/{manga_entry.system_id}",
        json={
            "tags": {
                "genre_main": ["奇幻", "冒險"],
                "genre_sub": ["異世界"],
                "label": ["神作"],
            }
        },
    )
    assert r.status_code == 200, r.text

    tags = client.get(f"/api/credits/manga/{manga_entry.system_id}").json()["tags"]
    assert tags["genre_main"] == ["奇幻", "冒險"]

    body = client.get(f"/api/manga/{manga_entry.system_id}").json()
    assert body["genre_main"] == "奇幻, 冒險"
    assert body["genre_sub"] == "異世界"
    assert body["label"] == "神作"


def test_genre_main_is_still_refused_on_a_game(owner_client, db_session):
    """Game keeps its own Game Genre vocabulary; Label is the mirror case."""
    g = models.Game(game_name_en="Hades")
    db_session.add(g)
    db_session.commit()

    refused = owner_client.put(
        f"/api/credits/game/{g.system_id}", json={"tags": {"genre_main": ["奇幻"]}}
    )
    assert refused.status_code == 422

    accepted = owner_client.put(
        f"/api/credits/game/{g.system_id}", json={"tags": {"label": ["神作"]}}
    )
    assert accepted.status_code == 200, accepted.text


@pytest.mark.parametrize(
    "media_type, route, name_field",
    [
        ("game", "game", "game_name_en"),
        ("h-game", "h-game", "h_game_name_en"),
        ("hentai", "hentai", "hentai_name_cn"),
    ],
)
def test_every_type_with_a_studio_role_carries_linkable_studio_refs(
    owner_client, db_session, franchise_for, media_type, route, name_field
):
    """A game's developer links to its studio page the way its 發行商 links
    to the publisher's: studio_refs is offered to every type whose roles
    include studio, not to anime and anime-movie alone. The studio exists
    and is credited, so an empty list means the refs were never built."""
    db_session.add(models.Studio(name_en="Zvornik Dev Studio"))
    db_session.commit()
    body = owner_client.post(f"/api/{route}/", json={
        name_field: "Zvornik Developer Entry",
        "franchise_id": str(franchise_for(media_type).system_id),
    })
    assert body.status_code in (200, 201), body.text
    entry_id = body.json()["system_id"]
    r = owner_client.put(
        f"/api/credits/{media_type}/{entry_id}",
        json={"credits": {"studio": ["Zvornik Dev Studio"]}},
    )
    assert r.status_code == 200, r.text
    studio = db_session.query(models.Studio).filter_by(name_en="Zvornik Dev Studio").one()

    payload = owner_client.get(f"/api/{route}/{entry_id}").json()
    assert payload["studio"] == "Zvornik Dev Studio"
    assert payload["studio_refs"] == [
        {
            "system_id": str(studio.system_id),
            "public_id": studio.public_id,
            "display_name": "Zvornik Dev Studio",
        }
    ]


# ---------------------------------------------------------------------------
# A game's developer and publisher are typed, matched and created like
# anime's studio. Each test seeds an existing studio and publisher beside the
# new name, so a match proves the names were looked up one by one.
# ---------------------------------------------------------------------------


def _game_with_companies(db_session):
    g = models.Game(game_name_en="Zvornik Typed Game")
    studio = models.Studio(name_en="Zvornik Known Studio")
    publisher = models.Publisher(name_en="Zvornik Known Publisher")
    db_session.add_all([g, studio, publisher])
    db_session.commit()
    return g, studio, publisher


def test_a_game_credit_matches_known_companies_and_creates_new_ones(
    owner_client, db_session
):
    """A known name lands on its row (a publisher scoped to manga is widened
    to game); a new one is created, the publisher offered on game."""
    g, studio, publisher = _game_with_companies(db_session)
    db_session.add(models.PublisherScope(publisher_id=publisher.system_id, scope="manga"))
    db_session.commit()

    r = owner_client.put(
        f"/api/credits/game/{g.system_id}",
        json={
            "credits": {
                "studio": ["zvornik known studio", "Zvornik New Studio"],
                "publisher": ["Zvornik Known Publisher", "Zvornik New Publisher"],
            }
        },
    )

    assert r.status_code == 200, r.text
    credits = owner_client.get(f"/api/credits/game/{g.system_id}").json()["credits"]
    assert credits == {
        "studio": ["Zvornik Known Studio", "Zvornik New Studio"],
        "publisher": ["Zvornik Known Publisher", "Zvornik New Publisher"],
    }
    db_session.expire_all()
    assert db_session.query(models.Studio).filter_by(name_en="Zvornik Known Studio").count() == 1
    new_publisher = (
        db_session.query(models.Publisher).filter_by(name_en="Zvornik New Publisher").one()
    )
    assert {s.scope for s in new_publisher.scopes} == {"game"}
    scopes = {s.scope for s in db_session.get(models.Publisher, publisher.system_id).scopes}
    assert scopes == {"manga", "game"}


@pytest.mark.parametrize("media_type", ["game", "anime"])
@pytest.mark.parametrize(
    "role, twins",
    [
        ("studio", lambda: [models.Studio(name_en="Zvornik Twin"), models.Studio(name_jp="Zvornik Twin")]),
        (
            "publisher",
            lambda: [models.Publisher(name_en="Zvornik Twin"), models.Publisher(name_cn="Zvornik Twin")],
        ),
    ],
)
def test_an_ambiguous_company_name_is_refused_naming_the_clash(
    owner_client, db_session, media_type, role, twins
):
    """Several companies answer to the typed name: 422 naming it and the
    clashing records, and nothing written - not the other role, not a tag."""
    entry = models.Game(game_name_en="Zvornik G") if media_type == "game" else models.Anime(
        anime_name_cn="Zvornik A"
    )
    db_session.add(entry)
    db_session.add_all(twins())
    db_session.commit()

    r = owner_client.put(
        f"/api/credits/{media_type}/{entry.system_id}",
        json={
            "credits": {role: ["Zvornik Twin"], "director": ["Zvornik Director"]},
            "tags": {"label": ["神作"]},
        },
    )

    assert r.status_code == 422, r.text
    detail = r.json()["detail"]
    assert '"Zvornik Twin" matches 2' in detail
    body = owner_client.get(f"/api/credits/{media_type}/{entry.system_id}").json()
    assert body == {"credits": {}, "tags": {}}
    db_session.expire_all()
    assert db_session.query(models.Person).filter_by(name_en="Zvornik Director").count() == 0


@pytest.mark.parametrize(
    "route, body, twins",
    [
        (
            "/api/studio/",
            {"name_en": "Zvornik Twin"},
            lambda: [models.Studio(name_en="Zvornik Twin"), models.Studio(name_jp="Zvornik Twin")],
        ),
        (
            "/api/publisher/",
            {"name_en": "Zvornik Twin", "scopes": ["game"]},
            lambda: [models.Publisher(name_en="Zvornik Twin"), models.Publisher(name_cn="Zvornik Twin")],
        ),
        (
            "/api/person/",
            {"name": "Zvornik Twin", "roles": [{"role": "director", "scope": "game"}]},
            lambda: [models.Person(name_en="Zvornik Twin"), models.Person(name_jp="Zvornik Twin")],
        ),
    ],
)
def test_an_add_naming_several_records_is_refused(
    owner_client, db_session, route, body, twins
):
    """A studio, publisher or person Add whose name two records already
    hold: a 422 naming both, rather than a server error."""
    db_session.add_all(twins())
    db_session.commit()

    r = owner_client.post(route, json=body)

    assert r.status_code == 422, r.text
    detail = r.json()["detail"]
    assert '"Zvornik Twin" already exists' in detail
    assert detail.count("(#") == 2
