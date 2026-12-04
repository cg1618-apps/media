"""hentai's vocabularies and the franchise families. Pure functions, no DB."""

from types import SimpleNamespace

import pytest

from app.services.domain import gated_labels, hentai
from app.services.domain.fixed_choices import (
    ENTRY_CHOICES,
    FixedChoiceError,
    check_changed,
)
from app.services.domain.hierarchy import (
    FRANCHISE_TYPE_FOR,
    check_franchise_type_family,
    entry_family,
    franchise_families,
)
from app.services.rbac import gated_types
from app.services.rbac.labels import label_by_key
from app.services.rbac.seed_modes import MODE_UNRESTRICTED
from app.utils import constants as c


def test_the_label_key_is_the_one_the_gated_type_requires():
    assert gated_types.REQUIRED_LABEL_FOR_TYPE[hentai.MEDIA_TYPE] == hentai.LABEL_KEY
    definition = label_by_key(hentai.LABEL_KEY)
    assert definition is not None
    assert definition.gated_type == hentai.MEDIA_TYPE
    assert definition.lowest_mode == MODE_UNRESTRICTED


@pytest.mark.parametrize(
    "key,good,bad",
    [
        ("source_material", "Game", "Comic"),
        # 原創 is the value before its rename to 原版: a write naming it is refused.
        ("originality", "原版", "原創"),
        ("airing_status", "Finished Airing", "Animated"),
        ("usefulness", "實用", "useful"),
    ],
)
def test_each_vocabulary_accepts_its_values_and_refuses_others(key, good, bad):
    # The shared fixed-choice check (fixed_choices.py), on hentai's lists.
    lists = ENTRY_CHOICES[hentai.MEDIA_TYPE]
    check_changed(lists, {key: good})
    check_changed(lists, {key: None})
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {key: bad})
    # The mirror: the same value, already stored and left as it is, passes.
    check_changed(lists, {key: bad}, stored=lambda _key: bad)


def test_source_materials_are_the_four_the_owner_named():
    assert c.HENTAI_SOURCE_MATERIALS == ("Original", "Manga", "Novel", "Game")


def test_originality_is_the_shared_pair():
    assert c.H_COMIC_ORIGINALITY == ("原版", "同人")


# ---------------------------------------------------------------------------
# Families
# ---------------------------------------------------------------------------


def test_the_family_map_is_the_agreed_one():
    assert c.FRANCHISE_FAMILY_FOR_TYPE == {
        "H-Comic": "restricted",
        "Hentai": "restricted",
        "H-Game": "restricted",
    }
    assert "Hentai" in c.FRANCHISE_TYPES
    assert FRANCHISE_TYPE_FOR["hentai"] == c.FranchiseType.HENTAI


@pytest.mark.parametrize(
    "value,families",
    [
        (None, {"mainstream"}),
        ("", {"mainstream"}),
        ("Anime, Manga", {"mainstream"}),
        ("H-Comic", {"restricted"}),
        ("H-Comic, Hentai", {"restricted"}),
        ("H-Comic, Hentai, H-Game", {"restricted"}),
        ("Anime, Hentai", {"mainstream", "restricted"}),
        ("Anime, H-Game", {"mainstream", "restricted"}),
    ],
)
def test_franchise_families(value, families):
    assert franchise_families(value) == families


def test_a_mixed_franchise_type_is_refused_and_one_family_is_not():
    with pytest.raises(ValueError):
        check_franchise_type_family("Anime, Hentai")
    with pytest.raises(ValueError):
        check_franchise_type_family("Anime, H-Game")
    check_franchise_type_family("H-Comic, Hentai")
    check_franchise_type_family("H-Comic, Hentai, H-Game")
    check_franchise_type_family("Anime, Manga")


def test_entry_families():
    assert entry_family("hentai") == "restricted"
    assert entry_family("h-comic") == "restricted"
    assert entry_family("h-game") == "restricted"
    assert entry_family("anime") == "mainstream"


def test_a_franchise_brings_the_label_of_each_gated_type_it_holds():
    both = SimpleNamespace(franchise_type="H-Comic, Hentai")
    assert gated_labels.franchise_label_keys(both) == ["h-comic", "hentai"]
    assert gated_labels.franchise_label_keys(SimpleNamespace(franchise_type="Anime")) == []
