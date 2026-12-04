"""
Unit tests for derivation functions in app/services/domain/derivation.py

Uses mocked DB sessions (MagicMock with self-referential chaining) so these
tests run without a real PostgreSQL connection.
"""

import types
import uuid
from unittest.mock import MagicMock

import pytest

from app.services.domain import (
    apply_calculate_seasonal_from_month,
    derive_ep_previous_anime,
    derive_season_1_anime,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FRANCHISE_ID = uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
SERIES_A_ID = uuid.UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
SERIES_B_ID = uuid.UUID("cccccccc-cccc-cccc-cccc-cccccccccccc")


def make_anime(**kwargs):
    defaults = dict(
        system_id=uuid.uuid4(),
        franchise_id=FRANCHISE_ID,
        series_id=None,
        airing_type="TV",
        airing_status="Finished Airing",
        season_part="Season 1",
        ep_previous=None,
        ep_total=12,
        ep_special=None,
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


def make_series(system_id=None, display_name="Series A"):
    obj = MagicMock()
    obj.system_id = system_id or SERIES_A_ID
    obj.display_name = display_name
    return obj


def mock_db_returns(anime_list, series_list=None):
    """
    Returns a mock DB session where any .query().join().filter()...all() chain
    returns the provided anime_list. Series queries return series_list.
    The mock is self-referential so chained .filter().filter() works.
    """
    db = MagicMock()
    series_list = series_list or []

    def make_chain(return_val, count_val=None):
        q = MagicMock()
        q.all.return_value = return_val
        q.count.return_value = count_val if count_val is not None else len(return_val)
        q.filter.return_value = q
        q.filter_by.return_value = q
        q.order_by.return_value = q
        # The parent links live on `media`, so the derivations reach them by
        # joining rather than by reading a column of the entry's own table.
        q.join.return_value = q
        q.first.return_value = return_val[0] if return_val else None
        return q

    from app.models import Series

    def query_side_effect(model):
        if model is Series:
            return make_chain(series_list)
        return make_chain(anime_list)

    db.query.side_effect = query_side_effect
    return db


# ---------------------------------------------------------------------------
# derive_ep_previous_anime
# ---------------------------------------------------------------------------


class TestDeriveEpPrevious:
    def test_season_1_gets_ep_previous_zero(self):
        s1 = make_anime(season_part="Season 1", ep_total=12, ep_previous=None)
        db = mock_db_returns([s1])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert s1.ep_previous == 0

    def test_season_2_gets_sum_from_season_1(self):
        s1 = make_anime(season_part="Season 1", ep_total=12, ep_previous=0)
        s2 = make_anime(season_part="Season 2", ep_total=13, ep_previous=None)
        db = mock_db_returns([s1, s2])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert s2.ep_previous == 12  # 0 + 12

    def test_season_3_cumulative(self):
        s1 = make_anime(season_part="Season 1", ep_total=12, ep_previous=0)
        s2 = make_anime(season_part="Season 2", ep_total=13, ep_previous=12)
        s3 = make_anime(season_part="Season 3", ep_total=12, ep_previous=None)
        db = mock_db_returns([s1, s2, s3])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert s3.ep_previous == 25  # 12 + 13

    def test_already_set_ep_previous_not_overwritten(self):
        s1 = make_anime(season_part="Season 1", ep_total=12, ep_previous=99)
        db = mock_db_returns([s1])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert s1.ep_previous == 99  # untouched

    def test_none_franchise_id_is_noop(self):
        s1 = make_anime(season_part="Season 1", ep_previous=None)
        db = mock_db_returns([s1])
        derive_ep_previous_anime(db, None)
        assert s1.ep_previous is None

    def test_stops_when_prev_ep_total_missing(self):
        # If season 1 has no ep_total, season 2 cannot be derived
        s1 = make_anime(season_part="Season 1", ep_total=None, ep_previous=0)
        s2 = make_anime(season_part="Season 2", ep_previous=None)
        db = mock_db_returns([s1, s2])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert s2.ep_previous is None  # cannot derive

    @pytest.mark.parametrize(
        "spelling", ["Season 1", "Season 1 Part 1", "Part 1", "Cour 1", "Final"]
    )
    def test_the_first_season_and_part_gets_zero_whatever_its_spelling(self, spelling):
        first = make_anime(season_part=spelling, ep_total=12, ep_previous=None)
        later = make_anime(season_part="Season 2", ep_total=13, ep_previous=None)
        db = mock_db_returns([later, first])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert first.ep_previous == 0
        assert later.ep_previous == 12

    def test_cour_2_follows_cour_1(self):
        c1 = make_anime(season_part="Cour 1", ep_total=12, ep_previous=None)
        c2 = make_anime(season_part="Cour 2", ep_total=12, ep_previous=None)
        db = mock_db_returns([c2, c1])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert (c1.ep_previous, c2.ep_previous) == (0, 12)

    def test_a_group_with_a_tied_season_and_part_is_skipped(self):
        """Two entries at Season 1 Part 1 ("Season 1" and "Part 1") cannot
        be ordered, so the whole group is left alone, as sequel seeding
        leaves it."""
        a = make_anime(season_part="Season 1", ep_total=12, ep_previous=None)
        b = make_anime(season_part="Part 1", ep_total=12, ep_previous=None)
        c = make_anime(season_part="Season 2", ep_total=12, ep_previous=None)
        db = mock_db_returns([a, b, c])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert (a.ep_previous, b.ep_previous, c.ep_previous) == (None, None, None)

    def test_an_untied_group_beside_a_tied_one_is_still_derived(self):
        """Mirror: the tie skips only its own group."""
        tied = [
            make_anime(series_id=SERIES_A_ID, season_part="Season 2", ep_previous=None),
            make_anime(series_id=SERIES_A_ID, season_part="Season 2 Part 1", ep_previous=None),
        ]
        s1 = make_anime(series_id=SERIES_B_ID, season_part="Season 1", ep_total=12)
        s2 = make_anime(series_id=SERIES_B_ID, season_part="Season 2", ep_total=12)
        db = mock_db_returns([*tied, s1, s2])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert [t.ep_previous for t in tied] == [None, None]
        assert (s1.ep_previous, s2.ep_previous) == (0, 12)

    def test_a_zero_total_stops_the_group(self):
        s1 = make_anime(season_part="Season 1", ep_total=0, ep_previous=0)
        s2 = make_anime(season_part="Season 2", ep_previous=None)
        db = mock_db_returns([s1, s2])
        derive_ep_previous_anime(db, FRANCHISE_ID)
        assert s2.ep_previous is None


# ---------------------------------------------------------------------------
# derive_season_1_anime
# ---------------------------------------------------------------------------


class TestDeriveSeason1:
    def test_single_tv_in_franchise_gets_season_1(self):
        anime = make_anime(airing_type="TV", season_part=None)
        # DB returns count=1 for TV entries in franchise
        db = mock_db_returns([anime], series_list=[])
        # Override to return count=1
        count_q = MagicMock()
        count_q.count.return_value = 1
        count_q.filter.return_value = count_q
        db.query.return_value = count_q

        derive_season_1_anime(anime, db)
        assert anime.season_part == "Season 1"

    def test_season_part_already_set_is_not_changed(self):
        anime = make_anime(airing_type="TV", season_part="Season 2")
        db = MagicMock()
        derive_season_1_anime(anime, db)
        assert anime.season_part == "Season 2"
        db.query.assert_not_called()

    def test_non_tv_type_skipped(self):
        anime = make_anime(airing_type="Movie", season_part=None)
        db = MagicMock()
        derive_season_1_anime(anime, db)
        assert anime.season_part is None
        db.query.assert_not_called()

    def test_no_franchise_id_skipped(self):
        anime = make_anime(airing_type="TV", season_part=None, franchise_id=None)
        db = MagicMock()
        derive_season_1_anime(anime, db)
        assert anime.season_part is None
        db.query.assert_not_called()

    def test_multiple_tv_entries_in_franchise_not_changed(self):
        anime = make_anime(airing_type="TV", season_part=None)
        count_q = MagicMock()
        count_q.count.return_value = 2  # More than 1 TV entry
        count_q.filter.return_value = count_q
        db = MagicMock()
        db.query.return_value = count_q

        derive_season_1_anime(anime, db)
        assert anime.season_part is None  # Not changed


# ---------------------------------------------------------------------------
# apply_calculate_seasonal_from_month — now reading release_date
# ---------------------------------------------------------------------------

class TestCalculateSeasonalFromReleaseDate:
    def test_month_precision_derives_the_season(self):
        anime = types.SimpleNamespace(release_date_jp="2024-07", release_season=None)
        assert apply_calculate_seasonal_from_month(anime) is True
        assert anime.release_season == "SUM"

    def test_day_precision_derives_the_season_too(self):
        anime = types.SimpleNamespace(release_date_jp="2024-10-05", release_season=None)
        assert apply_calculate_seasonal_from_month(anime) is True
        assert anime.release_season == "FAL"

    def test_year_only_precision_leaves_an_existing_season_untouched(self):
        # Tenrai fills release_season directly, independent of any month.
        # Clearing it here would destroy real data.
        anime = types.SimpleNamespace(release_date_jp="2024", release_season="WIN")
        assert apply_calculate_seasonal_from_month(anime) is False
        assert anime.release_season == "WIN"

    def test_year_only_precision_does_not_invent_a_season(self):
        anime = types.SimpleNamespace(release_date_jp="2024", release_season=None)
        assert apply_calculate_seasonal_from_month(anime) is False
        assert anime.release_season is None

    def test_an_existing_season_is_never_overwritten(self):
        anime = types.SimpleNamespace(release_date_jp="2024-07", release_season="WIN")
        assert apply_calculate_seasonal_from_month(anime) is False
        assert anime.release_season == "WIN"

    def test_a_missing_date_derives_nothing(self):
        anime = types.SimpleNamespace(release_date_jp=None, release_season=None)
        assert apply_calculate_seasonal_from_month(anime) is False
        assert anime.release_season is None


# ---------------------------------------------------------------------------
# apply_extract_season_from_title / season_part_sort_key
# ---------------------------------------------------------------------------


class TestExtractSeasonFromNames:
    """Which entries are read, and in which order their names are read."""

    def _anime(self, **kwargs):
        from app.models import Anime

        return Anime(airing_type=kwargs.pop("airing_type", "TV"), **kwargs)

    def test_tv_and_ona_anime_are_read(self):
        from app.services.domain import apply_extract_season_from_title

        for airing_type in ("TV", "ONA"):
            anime = self._anime(airing_type=airing_type, anime_name_en="X Season 2")
            assert apply_extract_season_from_title(anime) is True
            assert anime.season_part == "Season 2"

    def test_other_airing_types_are_not_read(self):
        from app.services.domain import apply_extract_season_from_title

        for airing_type in ("OVA", "Special", "Movie", None):
            anime = self._anime(airing_type=airing_type, anime_name_en="X Season 2")
            assert apply_extract_season_from_title(anime) is False
            assert anime.season_part is None

    def test_roman_is_read_when_en_has_no_match(self):
        from app.services.domain import apply_extract_season_from_title

        anime = self._anime(anime_name_en="Attack", anime_name_roman="Shingeki 3rd Season")
        apply_extract_season_from_title(anime)
        assert anime.season_part == "Season 3"

    def test_en_wins_over_roman_and_cn(self):
        from app.services.domain import apply_extract_season_from_title

        anime = self._anime(
            anime_name_en="X Part 2",
            anime_name_roman="X Season 4",
            anime_name_cn="X 第五季",
        )
        apply_extract_season_from_title(anime)
        assert anime.season_part == "Part 2"

    def test_cn_is_read_last(self):
        from app.services.domain import apply_extract_season_from_title

        anime = self._anime(anime_name_en="X", anime_name_roman="X", anime_name_cn="X 第二季 下半")
        apply_extract_season_from_title(anime)
        assert anime.season_part == "Season 2 Part 2"

    def test_the_alt_name_is_never_read(self):
        from app.models import TVShows
        from app.services.domain import apply_extract_season_from_title

        show = TVShows(airing_type="TV", tv_name_en="X", tv_name_alt="X Season 2")
        assert apply_extract_season_from_title(show) is False

    def test_tv_show_reads_en_then_cn(self):
        from app.models import TVShows
        from app.services.domain import apply_extract_season_from_title

        show = TVShows(airing_type="TV", tv_name_en="Fargo", tv_name_cn="冰血暴 第3季")
        apply_extract_season_from_title(show)
        assert show.season_part == "Season 3"

    def test_cartoon_of_type_tv_only(self):
        from app.models import Cartoon
        from app.services.domain import apply_extract_season_from_title

        tv = Cartoon(airing_type="TV", cartoon_name_en="Bluey Season 2")
        apply_extract_season_from_title(tv)
        assert tv.season_part == "Season 2"
        movie = Cartoon(airing_type="Movie", cartoon_name_en="Bluey Season 2")
        assert apply_extract_season_from_title(movie) is False
        assert movie.season_part is None


def test_season_part_sort_key_reads_cour_as_part():
    from app.services.domain.derivation import season_part_sort_key

    assert season_part_sort_key("Cour 2") == (1, 2)
    assert season_part_sort_key("Season 3 Cour 2") == (3, 2)
