"""
The fixed-choice registry and its "only what the save changes" check
(app/services/domain/fixed_choices.py).
"""

import json
from pathlib import Path

import pytest

from app.registry import MEDIA_REGISTRY
from app.services.domain.fixed_choices import (
    ENTRY_CHOICES,
    RECORD_CHOICES,
    REGISTRY_JSON,
    FixedChoiceError,
    check_changed,
    registry_payload,
)

ROOT = Path(__file__).resolve().parents[2]


def test_the_spas_copy_is_the_registry():
    """frontend/src/config/fixedChoices.json is written by
    `python -m app.services.domain.fixed_choices`; rerun it when a list
    changes. The SPA's own test pins it to the forms' selects."""
    on_disk = json.loads((ROOT / REGISTRY_JSON).read_text(encoding="utf-8"))
    assert on_disk == registry_payload()


def test_every_media_type_has_its_lists():
    assert set(ENTRY_CHOICES) == {spec.owner_type for spec in MEDIA_REGISTRY.values()}


def test_the_records_with_fixed_choices():
    assert set(RECORD_CHOICES) == {
        "game-copy", "book-unit", "franchise", "character",
        "character-identity", "order-item", "order-follow",
    }


ANIME = ENTRY_CHOICES["anime"]
ANIME_MOVIE = ENTRY_CHOICES["anime-movie"]


def test_add_checks_every_value_sent():
    check_changed(ANIME, {"airing_status": "Airing", "broadcast_day": None})
    with pytest.raises(FixedChoiceError) as refused:
        check_changed(ANIME, {"airing_status": "Airng"})
    assert str(refused.value) == (
        "Airing status 'Airng' is not on its list "
        "(Not Yet Aired, Airing, Finished Airing, Canceled)."
    )


def test_modify_skips_a_value_equal_to_the_stored_one():
    stored = {"airing_status": "Airng"}.get
    check_changed(ANIME, {"airing_status": "Airng"}, stored)
    with pytest.raises(FixedChoiceError):
        check_changed(ANIME, {"airing_status": "Airingg"}, stored)


def test_a_field_without_a_list_is_not_looked_at():
    check_changed(ANIME, {"anime_name_en": "anything", "remark": "x"})


def test_a_required_field_may_not_be_blanked():
    with pytest.raises(FixedChoiceError, match="is required"):
        check_changed(ANIME_MOVIE, {"release_type": ""}, {"release_type": "Cinema"}.get)
    # Left blank as stored, it is not a change.
    check_changed(ANIME_MOVIE, {"release_type": None}, {}.get)


def test_franchise_type_checks_only_the_tokens_a_save_adds():
    lists = RECORD_CHOICES["franchise"]
    stored = {"franchise_type": "Anime, Drama"}.get
    check_changed(lists, {"franchise_type": "Anime, Drama, Manga"}, stored)
    with pytest.raises(FixedChoiceError, match="'Opera'"):
        check_changed(lists, {"franchise_type": "Anime, Drama, Opera"}, stored)
    with pytest.raises(FixedChoiceError, match="'Drama'"):
        check_changed(lists, {"franchise_type": "Anime, Drama"})
