"""
apply_single_replace_book derives BOTH of a book's external ids.

Replace routes on those ids the way Fill does, so the derivation must not skip
openlibrary_id: a book whose Open Library link was pasted just before a Replace
must be fetched from Open Library on that same Replace.

apply_single_replace_book's derivation and routing touch only the entry, so
these are SimpleNamespace fakes in the no-database tier. The MAL autofill is
patched out, and so is the Open Library one — this is about derivation and
routing, not the network.
"""

import types

import pytest

from app.services.domain import post_processing

MAL_LINK = "https://myanimelist.net/manga/23390/"
OL_LINK = "https://openlibrary.org/works/OL5738148W"


def make_book(**kwargs):
    defaults = dict(
        system_id="n1",
        mal_id=None,
        mal_link=None,
        openlibrary_id=None,
        openlibrary_link=OL_LINK,
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Replace calls one of the autofills; nothing here should reach either."""
    monkeypatch.setattr(
        post_processing, "autofill_book_from_mal", lambda *a, **k: None
    )
    monkeypatch.setattr(
        post_processing, "autofill_book_from_openlibrary", lambda *a, **k: None
    )
    # A Replace ends in book's post-processing, which reads list rows from
    # the database; this tier has none, and it is not what is tested here.
    monkeypatch.setattr(
        post_processing, "book_post_processing", lambda *a, **k: None
    )


class TestApplySingleReplaceBook:
    def test_derives_the_open_library_id(self):
        book = make_book()
        post_processing.apply_single_replace_book(None, book)
        assert book.openlibrary_id == "OL5738148W"

    def test_still_derives_the_mal_id(self):
        book = make_book(mal_link=MAL_LINK, openlibrary_link=None)
        post_processing.apply_single_replace_book(None, book)
        assert book.mal_id == 23390

    def test_derives_both_when_both_links_are_present(self):
        book = make_book(mal_link=MAL_LINK)
        post_processing.apply_single_replace_book(None, book)
        assert book.mal_id == 23390
        assert book.openlibrary_id == "OL5738148W"

    def test_an_unparseable_link_leaves_an_existing_id_alone(self):
        book = make_book(openlibrary_id="OL999W", openlibrary_link="not a url")
        post_processing.apply_single_replace_book(None, book)
        assert book.openlibrary_id == "OL999W"


class TestApplySingleReplaceBookRouting:
    """Fill's routing: a MAL link means MAL and AniList; a book with no MAL
    link and an Open Library id is filled from Open Library."""

    @pytest.fixture
    def calls(self, monkeypatch):
        calls = []
        monkeypatch.setattr(
            post_processing,
            "autofill_book_from_mal",
            lambda book, force_replace_ratings=True, db=None: calls.append("mal"),
        )
        monkeypatch.setattr(
            post_processing,
            "autofill_from_anilist",
            lambda book, kind, db: calls.append("anilist"),
        )
        monkeypatch.setattr(
            post_processing,
            "autofill_book_from_openlibrary",
            lambda book, db: calls.append("openlibrary"),
        )
        return calls

    def test_an_open_library_book_is_refetched_from_open_library(self, calls):
        """The id is extracted from its link first, as Fill does."""
        post_processing.apply_single_replace_book(None, make_book())
        assert calls == ["openlibrary"]

    def test_a_mal_book_is_refetched_from_mal_and_anilist_only(self, calls):
        post_processing.apply_single_replace_book(None, make_book(mal_link=MAL_LINK))
        assert calls == ["mal", "anilist"]

    def test_an_empty_mal_link_routes_like_fill(self, calls):
        post_processing.apply_single_replace_book(None, make_book(mal_link=""))
        assert calls == ["openlibrary"]
