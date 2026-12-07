"""
Content labels survive the Google Sheets round trip.

`content_label` and `media_content_label` had no tab at all, so Backup could
not see which entries were restricted and a Pull All on the second machine
restored every entry unlabelled - i.e. visible to every viewer. That is the
one class of missing tab that fails OPEN, so it gets its own test file.

Both tables mint their own `system_id` per database (each database writes the
code's labels for itself), so both are derived-identity tabs: the sheet's uuid
is a hint, the natural key is the identity. The labels themselves are code, so
the `Content Label` tab restores no names and mints no rows; it travels for
the uuids the link tabs cite. `media_content_label.label_id`
additionally cites the OTHER database's label uuid and must be translated
through the `Content Label` tab before it is stored.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.gated_labels import ensure_label
from app.services.pipelines import pull
from app.services.pipelines.tabs import TAB_NAMES
from app.services.rbac.labels import LABEL_KEYS, label_by_key

LABEL_HEADERS = [
    "system_id",
    "key",
    "label",
    "description",
    "sort_order",
    "created_at",
    "updated_at",
]
MEDIA_LABEL_HEADERS = [
    "system_id",
    "media_id",
    "label_id",
    "position",
    "created_at",
]
FRANCHISE_LABEL_HEADERS = [
    "system_id",
    "franchise_id",
    "label_id",
    "position",
    "created_at",
]


@pytest.fixture
def sheets(monkeypatch):
    """Feed execute_pull_specific fake tabs, keyed by tab name."""

    def _install(tabs):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: tabs[tab])

    return _install


# --- Registry --------------------------------------------------------------


def test_every_table_has_a_tab():
    assert "Content Label" in TAB_NAMES
    assert "Media Content Label" in TAB_NAMES
    assert "Franchise Content Label" in TAB_NAMES


def test_the_link_tab_restores_after_its_label_and_after_the_entries():
    # media_content_label cites a label by uuid and an entry by media_id, a
    # real FK, so both endpoints must already exist.
    assert TAB_NAMES.index("Content Label") < TAB_NAMES.index("Media Content Label")
    assert TAB_NAMES.index("Anime") < TAB_NAMES.index("Media Content Label")
    assert TAB_NAMES.index("Comic") < TAB_NAMES.index("Media Content Label")


def test_the_franchise_link_tab_restores_after_its_label_and_its_franchise():
    # franchise_content_label.franchise_id is a real FK, so the Franchise tab
    # has to have landed first; label_id is translated through Content Label.
    assert TAB_NAMES.index("Content Label") < TAB_NAMES.index(
        "Franchise Content Label"
    )
    assert TAB_NAMES.index("Franchise") < TAB_NAMES.index(
        "Franchise Content Label"
    )


# --- Content Label ---------------------------------------------------------


def test_a_label_with_a_foreign_uuid_keeps_the_local_row_and_the_codes_name(
    db_session, sheets
):
    """
    `key` is UNIQUE and the uuid is minted per database, so honouring the
    sheet's uuid inserts a second "nsfw" and the collision rolls the whole tab
    back. The key is the identity; the local uuid must survive, because
    media_content_label rows already point at it. An older sheet's name,
    description and order columns are ignored: the row holds its id and key,
    and the rest is read from the code.
    """
    local_id = ensure_label(db_session, "nsfw").system_id

    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [str(uuid.uuid4()), "nsfw", "Not safe for work", "adults", "3", "", ""],
            ]
        }
    )

    result = pull.execute_pull_specific(
        db_session, "Content Label", log_action=False, may_restore_authz=True
    )

    assert result["status"] == "success"
    rows = db_session.query(models.ContentLabel).filter_by(key="nsfw").all()
    assert len(rows) == 1
    assert rows[0].system_id == local_id
    definition = label_by_key("nsfw")
    assert rows[0].label == definition.name
    assert rows[0].description == definition.description
    assert rows[0].sort_order == LABEL_KEYS.index("nsfw")
    # An older sheet's columns are known, not reported as unexpected.
    assert not any("is not on this model" in ref for ref in result["unresolved_refs"])


def test_a_label_the_code_does_not_name_is_skipped_and_reported(db_session, sheets):
    """A sheet row is not a way to mint a label: an unknown key is skipped,
    named in unresolved_refs, and the known row beside it still restores."""
    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [str(uuid.uuid4()), "gore", "Gore", "", "1", "", ""],
                [str(uuid.uuid4()), "ecchi", "Ecchi", "", "1", "", ""],
            ]
        }
    )

    result = pull.execute_pull_specific(
        db_session, "Content Label", log_action=False, may_restore_authz=True
    )

    assert result["status"] == "success"
    assert db_session.query(models.ContentLabel).filter_by(key="gore").count() == 0
    assert any("'gore'" in ref for ref in result["unresolved_refs"])
    # The mirror: the code's label in the same tab is there, once.
    assert db_session.query(models.ContentLabel).filter_by(key="ecchi").count() == 1


# --- Media Content Label ---------------------------------------------------


def test_a_labelling_translates_the_foreign_label_uuid(db_session, sheets):
    """
    The sheet spells label_id the way the OTHER database mints it. Stored
    untranslated it is a dangling FK, and the violation at commit rolls the
    whole tab back - so every restriction on every entry would be lost.
    """
    local_label = ensure_label(db_session, "nsfw")
    anime = models.Anime(anime_name_cn="測試")
    db_session.add(anime)
    db_session.flush()

    foreign_label_uuid = str(uuid.uuid4())
    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [foreign_label_uuid, "nsfw", "NSFW", "", "0", "", ""],
            ],
            "Media Content Label": [
                MEDIA_LABEL_HEADERS,
                [
                    str(uuid.uuid4()),
                    str(anime.system_id),
                    foreign_label_uuid,
                    "0",
                    "",
                ],
            ],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "Media Content Label", log_action=False, may_restore_authz=True
    )

    assert result["status"] == "success"
    rows = db_session.query(models.MediaContentLabel).all()
    assert len(rows) == 1
    assert rows[0].label_id == local_label.system_id
    assert rows[0].media_id == anime.system_id


def test_the_same_labelling_under_a_foreign_row_uuid_updates_in_place(
    db_session, sheets
):
    """
    uq_media_content_label_row is (media_id, label_id). A sheet row
    carrying an unknown system_id for a labelling this database already holds
    must update it, not insert a duplicate that collides.
    """
    local_label = ensure_label(db_session, "nsfw")
    anime = models.Anime(anime_name_cn="測試二")
    db_session.add(anime)
    db_session.flush()
    existing = models.MediaContentLabel(
        system_id=uuid.uuid4(),
        media_id=anime.system_id,
        label_id=local_label.system_id,
        position=0,
    )
    db_session.add(existing)
    db_session.flush()
    existing_id = existing.system_id

    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [str(uuid.uuid4()), "nsfw", "NSFW", "", "0", "", ""],
            ],
            "Media Content Label": [
                MEDIA_LABEL_HEADERS,
                [
                    str(uuid.uuid4()),
                    str(anime.system_id),
                    str(local_label.system_id),
                    "5",
                    "",
                ],
            ],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "Media Content Label", log_action=False, may_restore_authz=True
    )

    assert result["status"] == "success"
    rows = db_session.query(models.MediaContentLabel).all()
    assert len(rows) == 1
    assert rows[0].system_id == existing_id
    assert rows[0].position == 5


def test_a_labelling_whose_label_is_unknown_is_skipped_not_fatal(db_session, sheets):
    """
    One unresolvable label must not cost the whole tab: the row is skipped and
    every other labelling still restores. Same treatment as an unresolvable
    series FK or system_option on the Media Source tab.
    """
    local_label = ensure_label(db_session, "nsfw")
    anime = models.Anime(anime_name_cn="測試三")
    db_session.add(anime)
    db_session.flush()

    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [str(uuid.uuid4()), "nsfw", "NSFW", "", "0", "", ""],
            ],
            "Media Content Label": [
                MEDIA_LABEL_HEADERS,
                # First row cites a label neither database's sheet describes.
                [str(uuid.uuid4()), str(anime.system_id),
                 str(uuid.uuid4()), "0", ""],
                [str(uuid.uuid4()), str(anime.system_id),
                 str(local_label.system_id), "1", ""],
            ],
        }
    )

    result = pull.execute_pull_specific(
        db_session, "Media Content Label", log_action=False, may_restore_authz=True
    )

    assert result["status"] == "success"
    rows = db_session.query(models.MediaContentLabel).all()
    assert len(rows) == 1
    assert rows[0].label_id == local_label.system_id


# --- Franchise Content Label -----------------------------------------------


def test_a_franchise_labelling_translates_the_foreign_label_uuid(
    db_session, sheets
):
    """
    Same hazard as the media tab, one tier up. The sheet spells label_id the
    way the OTHER database mints it; stored untranslated it is a dangling FK,
    the violation at commit rolls the whole tab back, and every franchise-level
    restriction is lost - which for this table means every entry under those
    franchises becomes visible too.
    """
    local_label = ensure_label(db_session, "nsfw")
    franchise = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_cn="測試系列"
    )
    db_session.add(franchise)
    db_session.flush()

    foreign_label_uuid = str(uuid.uuid4())
    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [foreign_label_uuid, "nsfw", "NSFW", "", "0", "", ""],
            ],
            "Franchise Content Label": [
                FRANCHISE_LABEL_HEADERS,
                [
                    str(uuid.uuid4()),
                    str(franchise.system_id),
                    foreign_label_uuid,
                    "0",
                    "",
                ],
            ],
        }
    )

    result = pull.execute_pull_specific(
        db_session,
        "Franchise Content Label",
        log_action=False,
        may_restore_authz=True,
    )

    assert result["status"] == "success"
    rows = db_session.query(models.FranchiseContentLabel).all()
    assert len(rows) == 1
    assert rows[0].label_id == local_label.system_id
    assert rows[0].franchise_id == franchise.system_id


def test_the_same_franchise_labelling_under_a_foreign_row_uuid_updates(
    db_session, sheets
):
    """
    uq_franchise_content_label_row is (franchise_id, label_id). A sheet row
    carrying an unknown system_id for a labelling this database already holds
    must update it, not insert a duplicate that collides.
    """
    local_label = ensure_label(db_session, "nsfw")
    franchise = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_cn="測試系列二"
    )
    db_session.add(franchise)
    db_session.flush()
    existing = models.FranchiseContentLabel(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        label_id=local_label.system_id,
        position=0,
    )
    db_session.add(existing)
    db_session.flush()
    existing_id = existing.system_id

    sheets(
        {
            "Content Label": [
                LABEL_HEADERS,
                [str(local_label.system_id), "nsfw", "NSFW", "", "0", "", ""],
            ],
            "Franchise Content Label": [
                FRANCHISE_LABEL_HEADERS,
                [
                    str(uuid.uuid4()),
                    str(franchise.system_id),
                    str(local_label.system_id),
                    "2",
                    "",
                ],
            ],
        }
    )

    result = pull.execute_pull_specific(
        db_session,
        "Franchise Content Label",
        log_action=False,
        may_restore_authz=True,
    )

    assert result["status"] == "success"
    rows = db_session.query(models.FranchiseContentLabel).all()
    assert len(rows) == 1
    assert rows[0].system_id == existing_id
    assert rows[0].position == 2
