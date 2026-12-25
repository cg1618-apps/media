"""
POST /api/options/{id}/move: a tag value moves to another category of its
group, with the media entries tagged with it
(app/services/domain/option_move.py).
"""

import uuid

import pytest

from app import models
from app.services.domain.credits import replace_tags, tag_values
from app.utils.credit_roles import TAG_FIELDS, TAG_MOVE_GROUPS, tag_move_targets


def _entry(db, model, **fields):
    entry = model(system_id=uuid.uuid4(), **fields)
    db.add(entry)
    db.flush()
    return entry


def _option(db, category, value, scopes=(), aliases=(), **fields):
    """`aliases` are (source, value, media types)."""
    option = models.SystemOption(category=category, value=value, **fields)
    option.scopes = [models.SystemOptionScope(scope=s) for s in scopes]
    db.add(option)
    db.flush()
    for source, name, types in aliases:
        alias = models.SystemOptionAlias(
            option_id=option.system_id, source=source, value=name
        )
        alias.types = [models.SystemOptionAliasType(media_type=t) for t in types]
        db.add(alias)
    db.flush()
    return option


@pytest.fixture
def anime(db_session):
    return _entry(db_session, models.Anime, anime_name_en="Frieren")


@pytest.fixture
def game(db_session):
    return _entry(db_session, models.Game, game_name_en="Elden Ring")


def _move(client, option_id, category, preview=False):
    return client.post(
        f"/api/options/{option_id}/move", json={"category": category, "preview": preview}
    )


def _held(db, category, value):
    db.expire_all()
    return (
        db.query(models.SystemOption).filter_by(category=category, value=value).one_or_none()
    )


def _scopes(option):
    return sorted(s.scope for s in option.scopes)


def _aliases(option):
    return sorted((a.source, a.value, tuple(sorted(a.media_types))) for a in option.aliases)


# --- the groups -------------------------------------------------------------


def test_every_movable_category_backs_exactly_one_field():
    for group in TAG_MOVE_GROUPS:
        for category in group:
            assert [f.key for f in TAG_FIELDS.values() if f.category == category], category
            assert len([f for f in TAG_FIELDS.values() if f.category == category]) == 1


def test_the_groups_never_mix():
    assert tag_move_targets("Genre Main") == ("Genre Sub", "Label")
    assert tag_move_targets("Game Theme") == ("Game Genre", "Label")
    assert tag_move_targets("Label") == (
        "Genre Main", "Genre Sub", "Game Genre", "Game Theme",
    )
    assert tag_move_targets("H Game Genre") == ("H Game Theme",)
    assert tag_move_targets("H Genre Plot") == ("H Genre Appearance", "H Genre Relation")
    assert tag_move_targets("Game Mode") == ()


@pytest.mark.parametrize(
    "source, target",
    [
        ("Genre Main", "Game Genre"),
        ("Game Theme", "Genre Sub"),
        ("H Game Genre", "Game Genre"),
        ("Genre Main", "Genre Main"),
        ("Platform", "Label"),
    ],
)
def test_a_move_outside_the_group_is_refused(owner_client, db_session, source, target):
    option = _option(db_session, source, "奇幻")
    assert _move(owner_client, option.system_id, target).status_code == 422
    assert _held(db_session, source, "奇幻") is not None


# --- a plain move -----------------------------------------------------------


def test_the_value_and_its_media_entries_move(owner_client, db_session, anime):
    option = _option(db_session, "Genre Sub", "中古奇幻", ["anime"], remark="r")
    replace_tags(db_session, anime.system_id, "genre_sub", ["中古奇幻", "校園"])
    replace_tags(db_session, anime.system_id, "genre_main", ["奇幻"])
    db_session.commit()

    r = _move(owner_client, option.system_id, "Genre Main")
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["entries"], body["merged"], body["stays"]) == (1, False, False)
    assert body["option"]["system_id"] == str(option.system_id)
    assert body["option"]["category"] == "Genre Main"

    moved = _held(db_session, "Genre Main", "中古奇幻")
    assert (moved.remark, _scopes(moved)) == ("r", ["anime"])
    assert _held(db_session, "Genre Sub", "中古奇幻") is None
    # After the tags already there, and nothing else touched.
    assert tag_values(db_session, anime.system_id, "genre_main") == ["奇幻", "中古奇幻"]
    assert tag_values(db_session, anime.system_id, "genre_sub") == ["校園"]


def test_a_preview_writes_nothing(owner_client, db_session, anime):
    option = _option(db_session, "Genre Sub", "中古奇幻", ["anime"])
    replace_tags(db_session, anime.system_id, "genre_sub", ["中古奇幻"])
    db_session.commit()

    r = _move(owner_client, option.system_id, "Genre Main", preview=True)
    assert r.json()["entries"] == 1
    assert _held(db_session, "Genre Main", "中古奇幻") is None
    assert tag_values(db_session, anime.system_id, "genre_sub") == ["中古奇幻"]


def test_an_unused_unscoped_value_moves_and_stays_unscoped(owner_client, db_session):
    option = _option(db_session, "H Genre Plot", "純愛")
    assert _move(owner_client, option.system_id, "H Genre Relation").status_code == 200
    assert _scopes(_held(db_session, "H Genre Relation", "純愛")) == []


def test_an_alias_and_the_provenance_of_its_tags_follow(owner_client, db_session, anime):
    option = _option(db_session, "Genre Main", "日常", [], [("mal", "Slice of Life", [])])
    alias_id = option.aliases[0].id
    replace_tags(
        db_session, anime.system_id, "genre_main", ["日常"], {option.system_id: alias_id}
    )
    db_session.commit()

    assert _move(owner_client, option.system_id, "Label").status_code == 200
    moved = _held(db_session, "Label", "日常")
    # Label is on games too: the alias is held to the types it covered.
    assert [a.id for a in moved.aliases] == [alias_id]
    assert "game" not in moved.aliases[0].media_types
    assert len(moved.aliases[0].media_types) == 8
    tag = db_session.query(models.MediaTag).filter_by(media_id=anime.system_id).one()
    assert (tag.field, tag.alias_id) == ("label", alias_id)


# --- the target already holds the value -------------------------------------


def test_a_held_value_merges(owner_client, db_session, anime):
    other = _entry(db_session, models.Manga, manga_name_en="Berserk")
    source = _option(
        db_session, "Genre Sub", "校園", ["anime", "manga"], [("mal", "School", ["anime"])]
    )
    target = _option(
        db_session, "Genre Main", "校園", ["movie"],
        [("mal", "school", ["manga"]), ("tmdb", "Campus", [])],
    )
    alias_id = source.aliases[0].id
    # The anime holds it in both fields; the manga only in the one that moves.
    replace_tags(db_session, anime.system_id, "genre_main", ["校園"])
    replace_tags(db_session, anime.system_id, "genre_sub", ["校園"])
    replace_tags(
        db_session, other.system_id, "genre_sub", ["校園"], {source.system_id: alias_id}
    )
    db_session.commit()

    preview = _move(owner_client, source.system_id, "Genre Main", preview=True).json()
    assert (preview["merged"], preview["entries"]) == (True, 2)

    body = _move(owner_client, source.system_id, "Genre Main").json()
    assert body["option"]["system_id"] == str(target.system_id)
    assert _held(db_session, "Genre Sub", "校園") is None
    kept = _held(db_session, "Genre Main", "校園")
    assert _scopes(kept) == ["anime", "manga", "movie"]
    assert _aliases(kept) == [("mal", "school", ("anime", "manga")), ("tmdb", "Campus", ())]
    assert tag_values(db_session, anime.system_id, "genre_main") == ["校園"]
    assert tag_values(db_session, anime.system_id, "genre_sub") == []
    assert tag_values(db_session, other.system_id, "genre_main") == ["校園"]
    # The tag passes to the alias that absorbed its own.
    joined = next(a.id for a in kept.aliases if a.source == "mal")
    tag = db_session.query(models.MediaTag).filter_by(media_id=other.system_id).one()
    assert tag.alias_id == joined


def test_merging_an_unscoped_value_unscopes_the_survivor(owner_client, db_session):
    source = _option(db_session, "Genre Sub", "校園")
    _option(db_session, "Genre Main", "校園", ["movie"])
    assert _move(owner_client, source.system_id, "Genre Main").status_code == 200
    assert _scopes(_held(db_session, "Genre Main", "校園")) == []


# --- Label, in both groups --------------------------------------------------


@pytest.fixture
def shared_label(db_session, anime, game):
    option = _option(
        db_session, "Label", "治癒", ["anime", "game"],
        [("all", "Healing", []), ("igdb", "Cozy", ["game"]), ("mal", "Iyashikei", [])],
    )
    for entry in (anime, game):
        replace_tags(db_session, entry.system_id, "label", ["治癒"])
    db_session.commit()
    return option


def test_a_label_on_games_stays_there_for_them(
    owner_client, db_session, anime, game, shared_label
):
    body = _move(owner_client, shared_label.system_id, "Genre Main").json()
    assert (body["entries"], body["entries_staying"], body["stays"]) == (1, 1, True)
    assert body["aliases_lost"] == []

    assert tag_values(db_session, anime.system_id, "genre_main") == ["治癒"]
    assert tag_values(db_session, anime.system_id, "label") == []
    assert tag_values(db_session, game.system_id, "label") == ["治癒"]

    moved = _held(db_session, "Genre Main", "治癒")
    left = _held(db_session, "Label", "治癒")
    assert (_scopes(moved), _scopes(left)) == (["anime"], ["game"])
    assert _aliases(moved) == [("all", "Healing", ()), ("mal", "Iyashikei", ())]
    assert _aliases(left) == [("all", "Healing", ("game",)), ("igdb", "Cozy", ("game",))]


def test_the_reverse_moves_only_the_games(owner_client, db_session, anime, game, shared_label):
    assert _move(owner_client, shared_label.system_id, "Game Theme").status_code == 200
    assert tag_values(db_session, game.system_id, "game_theme") == ["治癒"]
    assert tag_values(db_session, anime.system_id, "label") == ["治癒"]
    # A game category takes IGDB alone, so the All alias becomes IGDB's.
    assert _aliases(_held(db_session, "Game Theme", "治癒")) == [
        ("igdb", "Cozy", ()), ("igdb", "Healing", ()),
    ]
    left = _held(db_session, "Label", "治癒")
    assert {a.source for a in left.aliases} == {"all", "mal"}
    assert all("game" not in a.media_types and a.media_types for a in left.aliases)


def test_a_label_with_nothing_of_the_target_group_is_refused(owner_client, db_session, game):
    option = _option(db_session, "Label", "治癒", ["game"])
    replace_tags(db_session, game.system_id, "label", ["治癒"])
    db_session.commit()
    assert _move(owner_client, option.system_id, "Genre Main").status_code == 422
    assert _held(db_session, "Genre Main", "治癒") is None
    # The mirror: the same value moves within the games' own group.
    assert _move(owner_client, option.system_id, "Game Genre").status_code == 200


def test_an_alias_the_target_cannot_take_is_listed_and_dropped(owner_client, db_session, anime):
    option = _option(
        db_session, "Label", "日常", ["anime"],
        [("igdb", "Life", []), ("mal", "Slice of Life", ["anime"])],
    )
    replace_tags(db_session, anime.system_id, "label", ["日常"])
    db_session.commit()
    body = _move(owner_client, option.system_id, "Genre Sub").json()
    assert body["aliases_lost"] == [{"source": "igdb", "value": "Life", "media_types": []}]
    assert _aliases(_held(db_session, "Genre Sub", "日常")) == [
        ("mal", "Slice of Life", ("anime",))
    ]


@pytest.mark.parametrize("value", ["NSFW", "輕微色情", "擦邊肉番"])
def test_a_label_tied_to_a_content_label_does_not_move(owner_client, db_session, value):
    option = _held(db_session, "Label", value) or _option(db_session, "Label", value)
    db_session.commit()
    assert _move(owner_client, option.system_id, "Genre Main").status_code == 422
    assert _held(db_session, "Label", value) is not None


# --- who, and the ordinary update -------------------------------------------


def test_a_guest_cannot_move(client, db_session):
    option = _option(db_session, "Genre Sub", "奇幻")
    db_session.commit()
    assert _move(client, option.system_id, "Genre Main").status_code in (401, 403)
    assert _held(db_session, "Genre Sub", "奇幻") is not None


def test_a_missing_option_is_a_404(owner_client):
    assert _move(owner_client, uuid.uuid4(), "Genre Main").status_code == 404


def test_an_update_does_not_change_a_tags_category(owner_client, db_session):
    option = _option(db_session, "Genre Sub", "奇幻")
    db_session.commit()
    url = f"/api/options/{option.system_id}"
    refused = owner_client.put(url, json={"category": "Genre Main", "value": "奇幻"})
    assert refused.status_code == 422
    allowed = owner_client.put(url, json={"category": "Genre Sub", "value": "玄幻"})
    assert allowed.status_code == 200
    assert allowed.json()["move_targets"] == ["Genre Main", "Label"]
