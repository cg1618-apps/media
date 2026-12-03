"""
Which name a media entry, collection, franchise or series shows and sorts by
(app/utils/name_order.py): the first filled name in the display order - CN,
EN, Roman, Alt, JP, KR - or the sort order - EN, Roman, CN, Alt, JP, KR. A
Comic displays in the sort order.

The names are chosen so that the orders each replaced would pick another one:
the old display chains read Alt before Roman and JP, and the old sorts read
Alt before CN.
"""

import re
from pathlib import Path

import pytest

from app import models
from app.utils.name_order import (
    DISPLAY_ORDER,
    SORT_ORDER,
    SORT_ORDER_DISPLAY_TYPES,
    display_order_for,
    first_name,
)


def test_the_orders():
    assert DISPLAY_ORDER == ("cn", "en", "roman", "alt", "jp", "kr")
    assert SORT_ORDER == ("en", "roman", "cn", "alt", "jp", "kr")
    assert display_order_for("comic") == SORT_ORDER
    assert display_order_for("anime") == DISPLAY_ORDER
    assert display_order_for("series") == DISPLAY_ORDER


def _js_list(source: str, name: str) -> list[str]:
    block = re.search(rf"export const {name} = \[(.*?)\];", source, re.DOTALL)
    assert block, f"{name} literal not found in nameOrder.js"
    return re.findall(r'"([^"]+)"', block.group(1))


def test_the_browser_holds_the_same_orders():
    """frontend/src/config/nameOrder.js is a copy; this keeps it in step."""
    source = Path("frontend/src/config/nameOrder.js").read_text(encoding="utf-8")
    assert _js_list(source, "DISPLAY_ORDER") == list(DISPLAY_ORDER)
    assert _js_list(source, "SORT_ORDER") == list(SORT_ORDER)
    assert _js_list(source, "SORT_ORDER_DISPLAY_TYPES") == sorted(SORT_ORDER_DISPLAY_TYPES)


def test_first_name_skips_blank_and_missing_names_and_trims():
    record = {"x_name_cn": "  ", "x_name_en": None, "x_name_alt": " Zvornik "}
    assert first_name(record, list(record), DISPLAY_ORDER) == "Zvornik"
    assert first_name({"x_name_cn": ""}, ["x_name_cn"], DISPLAY_ORDER) == ""


def test_the_alt_name_is_shown_whole():
    record = {"x_name_alt": "Zvornik, Zvornik II"}
    assert first_name(record, list(record), DISPLAY_ORDER) == "Zvornik, Zvornik II"


@pytest.mark.parametrize(
    "row, display, sort",
    [
        # Roman before Alt: the old chain read Alt first.
        (models.Anime(anime_name_roman="Zuvoruniku", anime_name_alt="Zvornik"),
         "Zuvoruniku", "Zuvoruniku"),
        # Alt before JP.
        (models.Game(game_name_jp="ズヴォルニク", game_name_alt="Zvornik"),
         "Zvornik", "Zvornik"),
        # CN before Alt on sort (the old Movie, TV Show and Cartoon sorts
        # read Alt first).
        (models.Movies(movie_name_cn="茲沃爾尼克", movie_name_alt="Zvornik"),
         "茲沃爾尼克", "茲沃爾尼克"),
        (models.TVShows(tv_name_cn="茲沃爾尼克", tv_name_alt="Zvornik"),
         "茲沃爾尼克", "茲沃爾尼克"),
        # Comic displays in sort order: EN before CN.
        (models.Comic(comic_name_cn="茲沃爾尼克", comic_name_en="Zvornik"),
         "Zvornik", "Zvornik"),
        (models.Anime(anime_name_cn="茲沃爾尼克", anime_name_en="Zvornik"),
         "茲沃爾尼克", "Zvornik"),
        # H-Comic: KR last, after JP.
        (models.HComic(h_comic_name_jp="ズヴォルニク", h_comic_name_kr="즈보르니크"),
         "ズヴォルニク", "ズヴォルニク"),
        (models.HComic(h_comic_name_kr="즈보르니크"), "즈보르니크", "즈보르니크"),
        # Groups: Roman before Alt (old pages: Alt first), and the sort reads
        # Roman before CN (old series sort: EN, CN, Alt).
        (models.Series(series_name_roman="Zuvoruniku", series_name_alt="Zvornik",
                       series_name_cn="茲沃爾尼克"),
         "茲沃爾尼克", "Zuvoruniku"),
        (models.Franchise(franchise_name_roman="Zuvoruniku", franchise_name_alt="Zvornik"),
         "Zuvoruniku", "Zuvoruniku"),
        (models.Collection(collection_name_jp="ズヴォルニク", collection_name_alt="Zvornik"),
         "Zvornik", "Zvornik"),
    ],
)
def test_display_and_sort_names(row, display, sort):
    assert row.display_name == display
    assert row.sort_name == sort
