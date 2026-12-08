"""
MAL-aware studio and person matching (app/services/domain/credits.py).

A MAL studio or author is matched on its MAL id first, then by name the way
every other credit is (_find_by_name), and a person also on the western-order
form of MAL's "Family, Given". The find_* functions never write;
match_mal_item never creates a row either - it gives a name-matched row with
no MAL id the one MAL names, and MAL's spelling to a row found by MAL id.
"""

import pytest

from app import models
from app.services.domain import credits as svc

MADHOUSE_URL = "https://myanimelist.net/anime/producer/11/Madhouse"
ODA_URL = "https://myanimelist.net/people/1881/Eiichiro_Oda"


def _studio(db, **names):
    row = models.Studio(**names)
    db.add(row)
    db.flush()
    return row


def _person(db, **names):
    row = models.Person(**names)
    db.add(row)
    db.flush()
    return row


class TestFindStudioForMal:
    def test_the_mal_id_beats_a_name_held_by_a_different_studio(self, db_session):
        # Both would match if the lookup went by name first: `impostor` holds
        # MAL's name exactly, `linked` holds a different one and the MAL id.
        impostor = _studio(db_session, name_en="Madhouse")
        linked = _studio(db_session, name_en="Madhouse Inc.", mal_id=11)

        found = svc.find_studio_for_mal(db_session, 11, "Madhouse")

        assert found.system_id == linked.system_id
        assert found.system_id != impostor.system_id

    def test_falls_back_to_a_name_in_an_alt_list(self, db_session):
        studio = _studio(db_session, name_jp="マッドハウス", name_alt="MAD, Madhouse")
        _studio(db_session, name_en="Bones", mal_id=4)

        assert svc.find_studio_for_mal(db_session, 11, "Madhouse").system_id == studio.system_id

    def test_none_when_nothing_matches(self, db_session):
        _studio(db_session, name_en="Bones", mal_id=4)
        assert svc.find_studio_for_mal(db_session, 11, "Madhouse") is None

    def test_an_ambiguous_name_raises(self, db_session):
        _studio(db_session, name_en="Madhouse")
        _studio(db_session, name_jp="Madhouse")
        with pytest.raises(svc.AmbiguousNameError):
            svc.find_studio_for_mal(db_session, 11, "Madhouse")

    def test_finding_writes_nothing(self, db_session):
        studio = _studio(db_session, name_en="Madhouse")
        svc.find_studio_for_mal(db_session, 11, "Madhouse")
        assert studio.mal_id is None
        assert studio.mal_link is None


class TestFindPersonForMal:
    def test_the_mal_id_beats_a_name_held_by_a_different_person(self, db_session):
        impostor = _person(db_session, name_en="Eiichiro Oda")
        linked = _person(db_session, name_jp="尾田栄一郎", mal_id=1881)

        found = svc.find_person_for_mal(db_session, 1881, "Oda, Eiichiro")

        assert found.system_id == linked.system_id != impostor.system_id

    def test_matches_the_western_order_form(self, db_session):
        oda = _person(db_session, name_en="Eiichiro Oda")
        assert svc.find_person_for_mal(db_session, 1881, "Oda, Eiichiro").system_id == oda.system_id

    def test_matches_the_name_as_mal_writes_it(self, db_session):
        # "Oda, Eiichiro" cannot sit in an alt list - the comma splits it - so
        # a row holding MAL's own order holds it in a single-name column.
        oda = _person(db_session, name_jp="Oda, Eiichiro")
        assert svc.find_person_for_mal(db_session, 1881, "Oda, Eiichiro").system_id == oda.system_id

    def test_none_when_nothing_matches(self, db_session):
        _person(db_session, name_en="Akira Toriyama", mal_id=2)
        assert svc.find_person_for_mal(db_session, 1881, "Oda, Eiichiro") is None


def _studio_item(mal_id=11, name="Madhouse"):
    return {"mal_id": mal_id, "name": name, "url": MADHOUSE_URL}


def _author_item(mal_id=1881, name_mal="Oda, Eiichiro"):
    return {"mal_id": mal_id, "name": "Eiichiro Oda", "name_mal": name_mal, "url": ODA_URL}


class TestMatchMalItem:
    """R11: found by MAL id, then by name; nothing is ever created."""

    def test_nothing_found_creates_nothing(self, db_session):
        match = svc.match_mal_item(db_session, "studio", _studio_item())
        assert (match.row, match.kind) == (None, "none")
        assert db_session.query(models.Studio).count() == 0

    def test_one_name_match_is_used_and_given_the_mal_id_and_link(self, db_session):
        existing = _studio(db_session, name_en="Madhouse")
        match = svc.match_mal_item(db_session, "studio", _studio_item())
        assert match.row.system_id == existing.system_id
        assert (existing.mal_id, existing.mal_link) == (11, MADHOUSE_URL)
        assert db_session.query(models.Studio).count() == 1

    def test_an_alt_piece_is_a_name(self, db_session):
        existing = _studio(db_session, name_en="Madhouse Inc.", name_alt="MAD, Madhouse")
        assert svc.match_mal_item(db_session, "studio", _studio_item()).row is existing

    def test_several_by_name_is_held_with_the_candidates(self, db_session):
        a = _studio(db_session, name_en="Madhouse")
        b = _studio(db_session, name_jp="Madhouse")
        match = svc.match_mal_item(db_session, "studio", _studio_item())
        assert (match.row, match.kind) == (None, "several")
        assert {c.system_id for c in match.candidates} == {a.system_id, b.system_id}
        assert db_session.query(models.Studio).count() == 2

    def test_found_by_mal_id_takes_mals_spelling_into_its_alt_name(self, db_session):
        linked = _studio(db_session, name_en="Madhouse Inc.", mal_id=11)
        match = svc.match_mal_item(db_session, "studio", _studio_item())
        assert match.row is linked
        assert linked.name_alt == "Madhouse"

    def test_found_by_mal_id_under_one_of_its_names_adds_nothing(self, db_session):
        """The mirror: MAL's spelling is already a name of the row."""
        linked = _studio(db_session, name_en="Madhouse", mal_id=11)
        svc.match_mal_item(db_session, "studio", _studio_item())
        assert linked.name_alt is None

    def test_a_name_match_never_overwrites_a_different_mal_id(self, db_session):
        existing = _studio(db_session, name_en="Madhouse", mal_id=999, mal_link="https://keep")
        match = svc.match_mal_item(db_session, "studio", _studio_item())
        assert match.row is existing
        assert (existing.mal_id, existing.mal_link) == (999, "https://keep")

    def test_a_person_matches_in_either_order(self, db_session):
        oda = _person(db_session, name_en="Oda, Eiichiro")
        assert svc.match_mal_item(db_session, "person", _author_item()).row is oda

    def test_a_person_found_by_mal_id_takes_the_western_spelling(self, db_session):
        oda = _person(db_session, name_jp="尾田栄一郎", mal_id=1881)
        svc.match_mal_item(db_session, "person", _author_item())
        assert oda.name_alt == "Eiichiro Oda"

    def test_several_people_by_name_across_both_orders(self, db_session):
        _person(db_session, name_en="Eiichiro Oda")
        _person(db_session, name_en="Oda, Eiichiro")
        match = svc.match_mal_item(db_session, "person", _author_item())
        assert (match.row, match.kind, len(match.candidates)) == (None, "several", 2)


class TestReplaceCreditTargets:
    def test_writes_resolved_rows_in_order(self, db_session, sample_anime):
        a = _studio(db_session, name_en="A")
        b = _studio(db_session, name_en="B")
        svc.replace_credit_targets(db_session, sample_anime.system_id, "studio", [b, a])
        assert svc.credit_names(db_session, sample_anime.system_id, "studio") == ["B", "A"]

    def test_replace_credits_still_resolves_names(self, db_session, sample_anime):
        svc.replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["X", "Y"])
        svc.replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["Y"])
        assert svc.credit_names(db_session, sample_anime.system_id, "studio") == ["Y"]
