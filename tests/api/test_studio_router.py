"""The studio router."""

import uuid

from app import models


def _anime_id(db_session, name="測試"):
    """media_credit.media_id is a real FK, so the entry has to exist."""
    a = models.Anime(anime_name_cn=name)
    db_session.add(a)
    db_session.flush()
    return a.system_id


def test_create_and_list(owner_client, guest_reader):
    owner_client.post("/api/studio/", json={"name_en": "MAPPA"})
    assert [s["name_en"] for s in guest_reader.get("/api/studio/").json()] == ["MAPPA"]


def test_update_changes_the_countries_and_ignores_a_rating(owner_client):
    created = owner_client.post(
        "/api/studio/", json={"name_en": "MAPPA"}
    ).json()
    r = owner_client.put(
        f"/api/studio/{created['system_id']}",
        json={"name_en": "MAPPA", "countries": ["Japan"], "my_rating": "S"},
    )
    # The rating is the writer's own, written through PUT /api/me/ratings.
    assert (r.json()["countries"], r.json()["my_rating"]) == (["Japan"], None)


def test_countries_are_trimmed_and_deduplicated_in_order(owner_client):
    created = owner_client.post(
        "/api/studio/",
        json={"name_en": "Studio Trigger", "countries": [" Japan ", "", "China", "japan"]},
    ).json()
    assert created["countries"] == ["Japan", "China"]


def test_no_countries_is_stored_as_null(owner_client, db_session):
    """[] and a list of blanks are both "none known" - null, never []."""
    created = owner_client.post(
        "/api/studio/", json={"name_en": "Studio 4C", "countries": ["Japan"]}
    ).json()
    r = owner_client.put(
        f"/api/studio/{created['system_id']}",
        json={"name_en": "Studio 4C", "countries": [" ", ""]},
    )
    assert r.json()["countries"] is None
    db_session.expire_all()
    studio = db_session.get(models.Studio, uuid.UUID(created["system_id"]))
    assert studio.countries is None


def test_renaming_a_studio_changes_every_entry_that_credits_it(
    owner_client, client, db_session
):
    created = owner_client.post(
        "/api/studio/", json={"name_en": "MAPPA"}
    ).json()
    entry_id = _anime_id(db_session)
    db_session.add(
        models.MediaCredit(
            media_id=entry_id,
            role="studio",
            studio_id=created["system_id"],
        )
    )
    db_session.commit()

    owner_client.put(
        f"/api/studio/{created['system_id']}", json={"name_en": "MAPPA Inc."}
    )
    from app.services.domain.credits import credit_names

    assert credit_names(db_session, entry_id, "studio") == ["MAPPA Inc."]


def test_delete_cascades_the_credits(owner_client, db_session):
    created = owner_client.post(
        "/api/studio/", json={"name_en": "MAPPA"}
    ).json()
    db_session.add(
        models.MediaCredit(
            media_id=_anime_id(db_session),
            role="studio",
            studio_id=created["system_id"],
        )
    )
    db_session.commit()

    owner_client.delete(f"/api/studio/{created['system_id']}", params={"credits": 1})
    assert db_session.query(models.MediaCredit).count() == 0


def test_writes_require_admin(client):
    assert client.post("/api/studio/", json={"name_en": "X"}).status_code in (
        401,
        403,
    )


def test_create_rejects_a_studio_with_no_name(owner_client):
    assert owner_client.post("/api/studio/", json={"countries": ["Japan"]}).status_code == 422


def test_response_carries_the_display_name(owner_client):
    created = owner_client.post(
        "/api/studio/",
        json={"name_en": "Kyoto Animation", "name_alt": "KyoAni",
              "display_name_field": "alt"},
    ).json()
    assert created["display_name"] == "KyoAni"


def test_list_is_sorted_by_display_name(owner_client, guest_reader):
    owner_client.post("/api/studio/", json={"name_en": "WIT STUDIO"})
    owner_client.post("/api/studio/", json={"name_en": "MAPPA"})
    names = [s["display_name"] for s in guest_reader.get("/api/studio/").json()]
    assert names == ["MAPPA", "WIT STUDIO"]


def test_profile_columns_round_trip(owner_client, monkeypatch):
    # The update route fills from MAL, and mal_id 569 is a real producer: without
    # this stub the test fetches Tenrai and downloads MAPPA's logo into the
    # developer's static/covers on every run.
    monkeypatch.setattr(
        "app.services.domain.autofill.fetch_tenrai_producer_data",
        lambda mal_id: None,
    )
    created = owner_client.post("/api/studio/", json={"name_en": "MAPPA"}).json()
    r = owner_client.put(
        f"/api/studio/{created['system_id']}",
        json={"name_en": "MAPPA", "countries": ["Japan"], "founded_date": "2011-06",
              "website_url": "https://mappa.co.jp", "mal_id": 569},
    )
    assert r.json()["countries"] == ["Japan"]
    assert r.json()["founded_date"] == "2011-06"
