"""An anime's season year: the JP date's year, next year for a December WIN."""

import pytest

from app.services.domain.seasonal import anime_season_label, anime_season_year


@pytest.mark.parametrize(
    "season, jp_date, expected",
    [
        ("WIN", "2026-12-05", 2027),
        ("WIN", "2026-12", 2027),
        ("WIN", "2027-01-15", 2027),
        ("WIN", "2026", 2026),
        ("FAL", "2026-12-05", 2026),
        ("SPR", "2026-04-01", 2026),
        ("WIN", None, None),
        ("WIN", "", None),
    ],
)
def test_anime_season_year(season, jp_date, expected):
    assert anime_season_year(season, jp_date) == expected


def test_anime_season_label_joins_season_and_year():
    assert anime_season_label("WIN", "2026-12-05") == "WIN 2027"
    assert anime_season_label(None, "2026-12-05") is None
    assert anime_season_label("WIN", None) is None
