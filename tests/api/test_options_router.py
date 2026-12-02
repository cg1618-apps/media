"""The reworked options router."""

from app import models


def test_create_returns_the_new_uuid(owner_client):
    r = owner_client.post(
        "/api/options/", json={"category": "Genre Main", "value": "Action"}
    )
    assert r.status_code == 200
    assert r.json()["system_id"]


def test_create_rejects_an_exact_duplicate(owner_client):
    body = {"category": "Genre Main", "value": "Action"}
    owner_client.post("/api/options/", json=body)
    assert owner_client.post("/api/options/", json=body).status_code == 400


def test_create_rejects_a_value_differing_only_in_case_or_spaces(owner_client):
    owner_client.post("/api/options/", json={"category": "Genre Main", "value": "Action"})
    r = owner_client.post(
        "/api/options/", json={"category": "Genre Main", "value": " action "}
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "This option already exists."


def test_the_same_spelling_in_another_category_is_created(owner_client):
    """The mirror: the spelling the test above refuses, one category over."""
    owner_client.post("/api/options/", json={"category": "Genre Main", "value": "Action"})
    r = owner_client.post(
        "/api/options/", json={"category": "Genre Sub", "value": " action "}
    )
    assert r.status_code == 200


def test_update_rejects_another_values_spelling(owner_client):
    owner_client.post("/api/options/", json={"category": "Genre Main", "value": "Action"})
    drama = owner_client.post(
        "/api/options/", json={"category": "Genre Main", "value": "Drama"}
    ).json()
    r = owner_client.put(
        f"/api/options/{drama['system_id']}",
        json={"category": "Genre Main", "value": "ACTION"},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "This exact option already exists."


def test_update_may_respell_its_own_value(owner_client):
    """The mirror: the only row holding the spelling is the one being saved."""
    owner_client.post("/api/options/", json={"category": "Genre Main", "value": "Drama"})
    action = owner_client.post(
        "/api/options/", json={"category": "Genre Main", "value": "Action"}
    ).json()
    r = owner_client.put(
        f"/api/options/{action['system_id']}",
        json={"category": "Genre Main", "value": "ACTION"},
    )
    assert r.status_code == 200
    assert r.json()["value"] == "ACTION"


def test_create_records_scopes(owner_client):
    r = owner_client.post(
        "/api/options/",
        json={
            "category": "Official Source",
            "value": "Netflix",
            "scopes": ["tv-show", "cartoon"],
        },
    )
    assert sorted(r.json()["scopes"]) == ["cartoon", "tv-show"]


def test_reading_a_category_filters_by_scope(client, owner_client):
    owner_client.post(
        "/api/options/",
        json={"category": "Official Source", "value": "Netflix", "scopes": ["tv-show"]},
    )
    owner_client.post(
        "/api/options/",
        json={"category": "Official Source", "value": "Disney+", "scopes": ["cartoon"]},
    )
    values = [
        o["value"]
        for o in client.get("/api/options/Official Source?scope=tv-show").json()
    ]
    assert values == ["Netflix"]


def test_an_unscoped_value_is_offered_everywhere(client, owner_client):
    owner_client.post(
        "/api/options/", json={"category": "Official Source", "value": "官網"}
    )
    values = [
        o["value"]
        for o in client.get("/api/options/Official Source?scope=cartoon").json()
    ]
    assert "官網" in values


def test_results_come_back_in_sort_order_then_value(client, owner_client):
    owner_client.post(
        "/api/options/",
        json={"category": "Genre Main", "value": "Zombie", "sort_order": 1},
    )
    owner_client.post(
        "/api/options/",
        json={"category": "Genre Main", "value": "Action", "sort_order": 2},
    )
    values = [o["value"] for o in client.get("/api/options/Genre Main").json()]
    assert values == ["Zombie", "Action"]


def test_update_replaces_the_scope_set(owner_client):
    created = owner_client.post(
        "/api/options/",
        json={"category": "Official Source", "value": "Netflix", "scopes": ["tv-show"]},
    ).json()
    r = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={
            "category": "Official Source",
            "value": "Netflix",
            "scopes": ["cartoon"],
        },
    )
    assert r.json()["scopes"] == ["cartoon"]


def test_delete_cascades_the_tags(owner_client, db_session):
    created = owner_client.post(
        "/api/options/", json={"category": "Genre Main", "value": "Action"}
    ).json()
    anime = models.Anime(anime_name_cn="測試")
    db_session.add(anime)
    db_session.flush()
    db_session.add(
        models.MediaTag(
            media_id=anime.system_id,
            field="genre_main",
            option_id=created["system_id"],
        )
    )
    db_session.commit()

    assert owner_client.delete(f"/api/options/{created['system_id']}").status_code == 200
    assert db_session.query(models.MediaTag).count() == 0


def test_writes_require_admin(client):
    r = client.post("/api/options/", json={"category": "Genre Main", "value": "X"})
    assert r.status_code in (401, 403)


def test_using_an_unscoped_value_does_not_narrow_it(owner_client, client, db_session):
    """
    Ruling R27, the whole point of removing the derive-on-save.

    Add a value with no scopes (offered everywhere), assign it to ONE tv-show,
    and it must still be offered to cartoon. It used to acquire scope=tv-show
    on that save and then vanish from every other dropdown, with no warning and
    no way for an admin to put it back.
    """
    from app.services.domain.credits import replace_tags

    owner_client.post(
        "/api/options/",
        json={"category": "Platform", "value": "Disney+", "scopes": []},
    )
    show = models.TVShows(tv_name_cn="A")
    db_session.add(show)
    db_session.commit()
    replace_tags(db_session, show.system_id, "original_source", ["Disney+"])
    db_session.commit()

    offered = {
        o["value"]
        for o in client.get("/api/options/Platform?scope=cartoon").json()
    }
    assert "Disney+" in offered

    option = (
        db_session.query(models.SystemOption)
        .filter_by(category="Platform", value="Disney+")
        .one()
    )
    assert option.scopes == [], "a save wrote a scope row it had no business writing"


def test_an_explicit_scope_still_narrows(owner_client, client):
    """Scoping remains a real, admin-chosen restriction."""
    owner_client.post(
        "/api/options/",
        json={
            "category": "Official Source",
            "value": "Bahamut",
            "scopes": ["anime"],
        },
    )
    anime_offered = {
        o["value"] for o in client.get("/api/options/Official Source?scope=anime").json()
    }
    cartoon_offered = {
        o["value"]
        for o in client.get("/api/options/Official Source?scope=cartoon").json()
    }
    assert "Bahamut" in anime_offered
    assert "Bahamut" not in cartoon_offered


def test_an_unknown_scope_is_rejected(owner_client):
    """A typo'd scope would hide the value from every dropdown at once."""
    r = owner_client.post(
        "/api/options/",
        json={"category": "Genre Main", "value": "Action", "scopes": ["anime_movie"]},
    )
    assert r.status_code == 422


def test_scopes_are_editable_after_creation(owner_client, client):
    """The repair path the Options form now exposes."""
    created = owner_client.post(
        "/api/options/",
        json={"category": "Genre Main", "value": "Mecha", "scopes": ["anime"]},
    ).json()
    updated = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={"category": "Genre Main", "value": "Mecha", "scopes": []},
    )
    assert updated.status_code == 200
    assert updated.json()["scopes"] == []
    offered = {
        o["value"] for o in client.get("/api/options/Genre Main?scope=comic").json()
    }
    assert "Mecha" in offered


def test_update_keeps_a_scope_the_option_already_had(owner_client):
    """
    Editing a value without touching its scopes must not fail.

    `db_option.scopes = [...]` left the old rows to delete-orphan, but within
    one flush SQLAlchemy emits this table's INSERTs before its DELETEs, so
    re-saving a scope the option already had inserted a duplicate
    (option_id, scope) while the old row was still there and tripped
    uq_system_option_scope with a 500.
    """
    created = owner_client.post(
        "/api/options/",
        json={"category": "Label", "value": "會跳OP", "scopes": ["anime"]},
    ).json()

    r = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={"category": "Label", "value": "會跳ED", "scopes": ["anime"]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["value"] == "會跳ED"
    assert r.json()["scopes"] == ["anime"]


def test_update_can_add_and_drop_scopes_at_once(owner_client, db_session):
    """A kept scope, a new one and a dropped one in a single save."""
    created = owner_client.post(
        "/api/options/",
        json={
            "category": "Official Source",
            "value": "Netflix",
            "scopes": ["tv-show", "cartoon"],
        },
    ).json()

    r = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={
            "category": "Official Source",
            "value": "Netflix",
            "scopes": ["tv-show", "movie"],
        },
    )
    assert r.status_code == 200, r.text
    assert sorted(r.json()["scopes"]) == ["movie", "tv-show"]
    # No orphan left behind for the dropped scope.
    rows = (
        db_session.query(models.SystemOptionScope)
        .filter_by(option_id=created["system_id"])
        .all()
    )
    assert sorted(row.scope for row in rows) == ["movie", "tv-show"]


def test_update_can_clear_every_scope(owner_client):
    """Empty scopes means offered everywhere, and must be reachable."""
    created = owner_client.post(
        "/api/options/",
        json={"category": "Label", "value": "很多福利", "scopes": ["anime"]},
    ).json()

    r = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={"category": "Label", "value": "很多福利", "scopes": []},
    )
    assert r.status_code == 200, r.text
    assert r.json()["scopes"] == []


def test_create_records_usages(owner_client):
    r = owner_client.post(
        "/api/options/",
        json={
            "category": "Platform",
            "value": "Fox",
            "scopes": ["tv-show"],
            "usages": ["origin"],
        },
    )
    assert r.status_code == 200
    assert r.json()["usages"] == ["origin"]


def test_an_unknown_usage_is_rejected(owner_client):
    r = owner_client.post(
        "/api/options/",
        json={"category": "Platform", "value": "Bad", "usages": ["streaming"]},
    )
    assert r.status_code == 422


def test_a_usage_on_a_category_other_than_platform_is_rejected(owner_client):
    """
    Usage splits Platform between the Main Sources and Official Source
    pickers. No other category feeds two pickers, so a usage anywhere else
    would save and then do nothing.
    """
    r = owner_client.post(
        "/api/options/",
        json={"category": "Genre Main", "value": "動作", "usages": ["watch"]},
    )
    assert r.status_code == 422
    assert "Genre Main" in r.text


def test_a_category_other_than_platform_may_be_saved_without_usages(owner_client):
    """The restriction is on the usage rows, not on the category itself."""
    r = owner_client.post(
        "/api/options/",
        json={"category": "Genre Main", "value": "懸疑", "usages": []},
    )
    assert r.status_code == 200
    assert r.json()["usages"] == []


def test_reading_a_category_filters_by_usage(client, owner_client):
    owner_client.post(
        "/api/options/",
        json={"category": "Platform", "value": "ABC", "usages": ["origin"]},
    )
    owner_client.post(
        "/api/options/", json={"category": "Platform", "value": "Netflix"}
    )

    values = [o["value"] for o in client.get("/api/options/Platform?usage=watch").json()]
    assert "Netflix" in values
    assert "ABC" not in values


def test_an_unrestricted_value_serves_every_usage(client, owner_client):
    owner_client.post(
        "/api/options/", json={"category": "Platform", "value": "Prime Video"}
    )
    for usage in ("watch", "origin"):
        values = [
            o["value"] for o in client.get(f"/api/options/Platform?usage={usage}").json()
        ]
        assert "Prime Video" in values


def test_update_replaces_the_usage_set(owner_client):
    created = owner_client.post(
        "/api/options/",
        json={"category": "Platform", "value": "HBO Max", "usages": ["origin"]},
    ).json()

    r = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={
            "category": "Platform",
            "value": "HBO Max",
            "sort_order": 0,
            "remark": None,
            "scopes": [],
            "usages": [],
        },
    )
    assert r.status_code == 200
    assert r.json()["usages"] == []


# ── Common options: the category decides the scope, not the form ──────────
#
# A common option category's values are read only where the category's
# readers are (COMMON_OPTION_SCOPES), and the Add and Modify forms do not
# show a scope picker for one. So the API applies the category's own scope on
# create, whatever the payload says, and leaves a value's scope rows alone on
# update. The payloads below send a scope deliberately: a test that sent none
# could not tell "applied the category's scope" from "recorded the payload".


def test_a_value_added_to_a_scoped_common_category_gets_its_scope(owner_client):
    r = owner_client.post(
        "/api/options/",
        json={"category": "Song Type", "value": "TV size", "scopes": ["movie"]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["scopes"] == ["anime"]


def test_a_scoped_common_category_scopes_a_value_sent_with_no_scope(owner_client):
    r = owner_client.post(
        "/api/options/", json={"category": "Song Source", "value": "niconico"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["scopes"] == ["anime"]


def test_a_game_guide_category_scopes_a_value_to_both_game_types(owner_client):
    r = owner_client.post(
        "/api/options/",
        json={"category": "Character Group", "value": "Boss", "scopes": ["anime"]},
    )
    assert r.status_code == 200, r.text
    assert sorted(r.json()["scopes"]) == ["game", "h-game"]


def test_a_value_added_to_an_unscoped_common_category_gets_no_scope(owner_client):
    for category, value in (("Country", "日本"), ("Needs Work Note", "缺封面")):
        r = owner_client.post(
            "/api/options/",
            json={"category": category, "value": value, "scopes": ["anime"]},
        )
        assert r.status_code == 200, r.text
        assert r.json()["scopes"] == [], category


def test_updating_a_common_option_leaves_its_scopes_alone(owner_client, db_session):
    created = owner_client.post(
        "/api/options/", json={"category": "Song Type", "value": "short"}
    ).json()

    r = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={"category": "Song Type", "value": "short ver.", "scopes": ["movie"]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["value"] == "short ver."
    assert r.json()["scopes"] == ["anime"]
    rows = (
        db_session.query(models.SystemOptionScope)
        .filter_by(option_id=created["system_id"])
        .all()
    )
    assert [row.scope for row in rows] == ["anime"]


def test_updating_a_common_option_keeps_a_scope_it_was_seeded_with(
    owner_client, db_session
):
    """A seeded value may carry scope rows the category would not give it."""
    option = models.SystemOption(category="Country", value="台灣")
    option.scopes = [models.SystemOptionScope(scope="anime")]
    db_session.add(option)
    db_session.commit()

    r = owner_client.put(
        f"/api/options/{option.system_id}",
        json={"category": "Country", "value": "臺灣", "scopes": []},
    )
    assert r.status_code == 200, r.text
    assert r.json()["scopes"] == ["anime"]
