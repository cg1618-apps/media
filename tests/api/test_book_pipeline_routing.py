"""
Book fill eligibility and source routing.

Book is the only media type with two sources. MAL wins whenever it is
available, because Tenrai returns strictly more (serialization status, end
date, volume and chapter totals, ratings); Open Library fills only the entries
MAL does not have.
"""

import uuid

from app import models
from app.services.domain.autofill import autofill_book_from_openlibrary
from app.services.domain.credits import replace_credits
from app.services.pipelines.specs import PIPELINES

SPEC = PIPELINES["book"]


def make_book(db_session, **kwargs):
    defaults = dict(
        system_id=uuid.uuid4(),
        book_name_en="Mistborn",
        mal_link=None,
        mal_id=None,
        openlibrary_id=None,
        openlibrary_link=None,
        release_date_jp=None,
        cover_image_file=None,
        serialization_status=None,
        end_date=None,
        mal_rating=None,
        mal_rank=None,
    )
    defaults.update(kwargs)
    book = models.Book(**defaults)
    db_session.add(book)
    db_session.flush()
    return book


class TestFillEligible:
    def test_an_open_library_book_with_no_mal_link_is_eligible(self, db_session):
        """The headline change: this was False before Open Library existed."""
        book = make_book(db_session, openlibrary_id="OL5738148W")
        assert SPEC.fill_eligible(db_session, book) is True

    def test_a_book_with_neither_source_is_not_eligible(self, db_session):
        book = make_book(db_session)
        assert SPEC.fill_eligible(db_session, book) is False

    def test_a_mal_book_with_gaps_is_still_eligible(self, db_session):
        book = make_book(
            db_session, mal_link="https://myanimelist.net/manga/23390/", mal_id=23390
        )
        assert SPEC.fill_eligible(db_session, book) is True

    def test_a_mal_complete_book_is_not_eligible_via_open_library(self, db_session):
        """Both ids, MAL and AniList fields and both MAL credits complete,
        no TW release date. Routing would send this to Tenrai, which never
        writes the TW date - so calling it eligible through Open Library's
        clause would re-request it on every single run, forever."""
        from app.services.domain.sources import upsert_main_source
        from app.utils.source_fields import ANILIST_VALUE

        book = make_book(
            db_session,
            mal_link="https://myanimelist.net/manga/23390/",
            mal_id=23390,
            openlibrary_id="OL5738148W",
            serialization_status="完結",
            release_date_jp="2006-04-01",
            end_date="2011-03-01",
            mal_rating=8.5,
            mal_rank="123",
            cover_image_file="cover.jpg",
            vol_total_original=3,
            ch_total=30,
            anilist_rating=80,
            anilist_rank=100,
            anilist_popularity_rank=200,
        )
        upsert_main_source(
            db_session, book.system_id, "reference", ANILIST_VALUE,
            "https://anilist.co/manga/1",
        )
        # MAL's genres already recorded: the source-value clause admits
        # nothing either.
        from app.services.domain.aliases import record_source_values

        record_source_values(
            db_session, book, "book", "mal", {"genre": ["Drama"]}, additive=False
        )
        for role in ("author", "illustrator"):
            replace_credits(db_session, "book", book.system_id, role, [role])
        db_session.flush()
        assert book.release_date_tw is None
        assert SPEC.fill_eligible(db_session, book) is False

    def test_an_empty_string_mal_link_agrees_with_routing(self, db_session, monkeypatch):
        """An empty-string mal_link (reachable via direct POST/PATCH, not the UI
        or Sheets) must not disagree with `fill`'s truthiness routing: eligible
        via the wrong branch but routed to Open Library would re-fetch Open
        Library forever, since it can never satisfy the MAL-only fields."""
        called = []
        monkeypatch.setattr(
            "app.services.pipelines.specs.autofill_book_from_openlibrary",
            lambda e, db: called.append("openlibrary"),
        )
        monkeypatch.setattr(
            "app.services.pipelines.specs.autofill_book_from_mal",
            lambda e, force_replace_ratings=True, db=None, additive_tags=True: called.append("mal"),
        )
        book = make_book(db_session, mal_link="", openlibrary_id="OL5738148W")
        assert SPEC.fill_eligible(db_session, book) is True
        PIPELINES["book"].fill(db_session, book)
        assert called == ["openlibrary"]


class TestFillRouting:
    def test_routes_to_open_library_when_there_is_no_mal_link(
        self, db_session, monkeypatch
    ):
        called = []
        monkeypatch.setattr(
            "app.services.pipelines.specs.autofill_book_from_openlibrary",
            lambda e, db: called.append("openlibrary"),
        )
        monkeypatch.setattr(
            "app.services.pipelines.specs.autofill_book_from_mal",
            lambda e, force_replace_ratings=True, db=None, additive_tags=True: called.append("mal"),
        )
        book = make_book(db_session, openlibrary_id="OL5738148W")
        PIPELINES["book"].fill(db_session, book)
        assert called == ["openlibrary"]

    def test_routes_to_mal_when_both_ids_are_present(self, db_session, monkeypatch):
        called = []
        monkeypatch.setattr(
            "app.services.pipelines.specs.autofill_book_from_openlibrary",
            lambda e, db: called.append("openlibrary"),
        )
        monkeypatch.setattr(
            "app.services.pipelines.specs.autofill_book_from_mal",
            lambda e, force_replace_ratings=True, db=None, additive_tags=True: called.append("mal"),
        )
        book = make_book(
            db_session,
            mal_link="https://myanimelist.net/manga/23390/",
            mal_id=23390,
            openlibrary_id="OL5738148W",
        )
        PIPELINES["book"].fill(db_session, book)
        assert called == ["mal"]


class TestBulkReplace:
    def test_selects_a_book_linked_only_to_open_library(self, db_session):
        book = make_book(
            db_session, openlibrary_link="https://openlibrary.org/works/OL5738148W"
        )
        assert book in SPEC.replace_select(db_session)

    def test_selects_a_book_linked_to_mal(self, db_session):
        book = make_book(db_session, mal_link="https://myanimelist.net/manga/23390/")
        assert book in SPEC.replace_select(db_session)

    def test_does_not_select_a_book_with_neither_source(self, db_session):
        """The mirror: the selection is not simply every book."""
        book = make_book(db_session)
        assert book not in SPEC.replace_select(db_session)

    def test_replace_routes_an_open_library_book_to_open_library(
        self, db_session, monkeypatch
    ):
        called = []
        monkeypatch.setattr(
            "app.services.domain.post_processing.autofill_book_from_openlibrary",
            lambda e, db: called.append(("openlibrary", e.openlibrary_id)),
        )
        monkeypatch.setattr(
            "app.services.domain.post_processing.autofill_book_from_mal",
            lambda e, force_replace_ratings=True, db=None, additive_tags=True: called.append("mal"),
        )
        book = make_book(
            db_session, openlibrary_link="https://openlibrary.org/works/OL5738148W"
        )
        SPEC.replace(db_session, book, True)
        assert called == [("openlibrary", "OL5738148W")]


class TestExtractId:
    def test_the_spec_uses_the_combined_extractor(self, db_session):
        book = make_book(
            db_session,
            mal_link="https://myanimelist.net/manga/23390/",
            openlibrary_link="https://openlibrary.org/works/OL5738148W",
        )
        assert SPEC.extract_id(book) is True
        assert book.mal_id == 23390
        assert book.openlibrary_id == "OL5738148W"


class TestFillClosesTheEligibilityLoop:
    def test_a_completed_open_library_fill_is_no_longer_eligible(self, db_session, monkeypatch):
        """Pins the invariant that the gate and the autofill agree: whatever
        Fill judges fillable, one Fill actually completes. Uses mal_link=""
        (not None) because that is the input that actually exercises the
        bug: with the `is not None` guard, an empty-string mal_link routes
        eligibility through the MAL branch, which Open Library's fill can
        never satisfy (it never writes serialization_status, end_date,
        mal_rating or mal_rank) — so the entry stays eligible forever and
        would be re-fetched on every Fill run."""
        work_result = {
            "work": {"title": "The Final Empire", "covers": [14658160]},
            "editions": [{"publish_date": "2006"}, {"publish_date": "July 2015"}],
            "authors": [{"name": "Brandon Sanderson"}],
        }
        monkeypatch.setattr(
            "app.services.domain.autofill.fetch_openlibrary_work",
            lambda work_id, *, want_editions=True, want_authors=True: work_result,
        )
        monkeypatch.setattr(
            "app.services.domain.autofill.download_cover_image",
            lambda url, owner_type, system_id: "downloaded.jpg",
        )
        book = make_book(db_session, mal_link="", openlibrary_id="OL5738148W")
        assert SPEC.fill_eligible(db_session, book) is True
        autofill_book_from_openlibrary(book, db_session)
        assert SPEC.fill_eligible(db_session, book) is False
