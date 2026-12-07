"""
A studio's and a publisher's IGDB link: derived on save, filled from IGDB by
Autofill and Fill (blank columns only, after MAL for a studio), and the
check that lists the companies an IGDB-linked game credits without one.

IGDB and the logo download are patched at the autofill module's own names.
Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.integrations.igdb import RecordNotFound
from app.services.pipelines.specs import FILL_ALL, PIPELINES
from app.utils.formatter import parse_publisher_from_sheet, parse_studio_from_sheet

CHECK = "/api/data-control/check/companies-without-igdb-link"

FROMSOFT = {
    "id": 1012,
    "name": "FromSoftware",
    "url": "https://www.igdb.com/companies/fromsoftware",
    "logo": {"url": "//images.igdb.com/igdb/image/upload/t_thumb/cl1.jpg"},
    "country": 392,
    "start_date": 531187200,
    "start_date_category": 2,
    "websites": [{"url": "https://www.fromsoftware.jp", "category": 1}],
}

MAPPA = {
    "url": "https://myanimelist.net/anime/producer/569/MAPPA",
    "titles": [{"type": "Japanese", "title": "マッパ"}],
    "images": {"jpg": {"image_url": "https://cdn.myanimelist.net/logo.jpg"}},
    "established": "2011-06-14T00:00:00+00:00",
    "external": [{"name": "mappa.co.jp", "url": "http://www.mappa.co.jp/"}],
}


@pytest.fixture
def sources(monkeypatch):
    calls = {"igdb": [], "mal": [], "slug": [], "download": []}

    def igdb(igdb_id):
        calls["igdb"].append(igdb_id)
        if igdb_id == 404:
            raise RecordNotFound(f"company {igdb_id}")
        return dict(FROMSOFT, id=igdb_id)

    def slug(value):
        calls["slug"].append(value)
        return 1012

    def mal(mal_id):
        calls["mal"].append(mal_id)
        return MAPPA

    monkeypatch.setattr(autofill_module, "fetch_igdb_company", igdb)
    monkeypatch.setattr(autofill_module, "fetch_igdb_company_id_by_slug", slug)
    monkeypatch.setattr(autofill_module, "fetch_tenrai_producer_data", mal)
    monkeypatch.setattr(
        autofill_module,
        "download_cover_image",
        lambda url, owner_type, sid: calls["download"].append((url, owner_type)) or "stored.jpg",
    )
    return calls


API_LINK = "https://api.igdb.com/v4/companies/1012"
PAGE_LINK = "https://www.igdb.com/companies/fromsoftware"


# ---------------------------------------------------------------------------
# Saves derive the id and fetch nothing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_a_save_derives_the_igdb_id_from_an_api_link_and_fetches_nothing(
    owner_client, sources, kind
):
    body = owner_client.post(
        f"/api/{kind}/", json={"name_en": "FromSoftware", "igdb_link": API_LINK}
    ).json()
    assert body["igdb_id"] == 1012
    assert body["igdb_link"] == API_LINK
    assert sources["igdb"] == [] and sources["slug"] == []


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_a_page_link_derives_nothing_on_save(owner_client, sources, kind):
    """A public page carries only the slug; the id is looked up by Autofill."""
    body = owner_client.post(
        f"/api/{kind}/", json={"name_en": "FromSoftware", "igdb_link": PAGE_LINK}
    ).json()
    assert body["igdb_id"] is None
    assert sources["slug"] == []


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_put_and_patch_derive_the_id(owner_client, kind):
    created = owner_client.post(f"/api/{kind}/", json={"name_en": "Zvornik Co"}).json()
    put = owner_client.put(
        f"/api/{kind}/{created['system_id']}",
        json={"name_en": "Zvornik Co", "igdb_link": "https://api.igdb.com/v4/companies/77"},
    ).json()
    assert put["igdb_id"] == 77
    patched = owner_client.patch(
        f"/api/{kind}/{created['system_id']}",
        json={"igdb_link": "https://api.igdb.com/v4/companies/78"},
    ).json()
    assert patched["igdb_id"] == 78


# ---------------------------------------------------------------------------
# Autofill
# ---------------------------------------------------------------------------


def test_studio_autofill_fills_from_igdb_with_no_mal_link(owner_client, sources):
    created = owner_client.post(
        "/api/studio/", json={"name_en": "FromSoftware", "igdb_link": API_LINK}
    ).json()
    body = owner_client.post(f"/api/studio/{created['system_id']}/autofill").json()
    assert sources["mal"] == []
    assert sources["igdb"] == [1012]
    assert body["countries"] == ["Japan"]
    assert body["founded_date"] == "1986"
    assert body["website_url"] == "https://www.fromsoftware.jp"
    assert body["logo_file"] == "stored.jpg"
    assert sources["download"][0][1] == "studio"
    assert body["autofill_warnings"] == []


def test_studio_autofill_asks_mal_first_and_igdb_fills_only_what_is_left(
    owner_client, sources
):
    created = owner_client.post(
        "/api/studio/",
        json={"name_en": "MAPPA", "mal_id": 569, "igdb_link": API_LINK},
    ).json()
    body = owner_client.post(f"/api/studio/{created['system_id']}/autofill").json()
    assert sources["mal"] == [569] and sources["igdb"] == [1012]
    # MAL's, not IGDB's.
    assert body["founded_date"] == "2011-06-14"
    assert body["website_url"] == "http://www.mappa.co.jp/"
    assert body["name_jp"] == "マッパ"
    # Only IGDB has it.
    assert body["countries"] == ["Japan"]
    assert len(sources["download"]) == 1


def test_studio_countries_already_held_are_not_touched(owner_client, sources):
    created = owner_client.post(
        "/api/studio/",
        json={"name_en": "FromSoftware", "igdb_link": API_LINK, "countries": ["USA"]},
    ).json()
    body = owner_client.post(f"/api/studio/{created['system_id']}/autofill").json()
    assert body["countries"] == ["USA"]


def test_studio_autofill_with_neither_link_is_a_422(owner_client, sources):
    created = owner_client.post("/api/studio/", json={"name_en": "Zvornik Bare"}).json()
    response = owner_client.post(f"/api/studio/{created['system_id']}/autofill")
    assert response.status_code == 422
    assert "MAL or IGDB" in response.json()["detail"]


def test_publisher_autofill_fills_from_igdb(owner_client, sources):
    created = owner_client.post(
        "/api/publisher/",
        json={"name_en": "FromSoftware", "igdb_link": API_LINK, "website_url": "https://mine"},
    ).json()
    body = owner_client.post(f"/api/publisher/{created['system_id']}/autofill").json()
    assert body["country"] == "Japan"
    assert body["founded_date"] == "1986"
    assert body["website_url"] == "https://mine"
    assert body["logo_file"] == "stored.jpg"
    assert sources["download"][0][1] == "publisher"


def test_a_page_link_has_its_id_looked_up_by_slug(owner_client, sources):
    created = owner_client.post(
        "/api/publisher/", json={"name_en": "FromSoftware", "igdb_link": PAGE_LINK}
    ).json()
    body = owner_client.post(f"/api/publisher/{created['system_id']}/autofill").json()
    assert sources["slug"] == ["fromsoftware"]
    assert body["igdb_id"] == 1012
    assert body["igdb_link"] == PAGE_LINK


def test_publisher_autofill_with_no_link_is_a_422(owner_client, sources):
    created = owner_client.post("/api/publisher/", json={"name_en": "Zvornik Bare"}).json()
    response = owner_client.post(f"/api/publisher/{created['system_id']}/autofill")
    assert response.status_code == 422
    assert sources["igdb"] == []


def test_an_unknown_company_is_reported(owner_client, sources):
    created = owner_client.post(
        "/api/publisher/",
        json={"name_en": "Zvornik Gone", "igdb_link": "https://api.igdb.com/v4/companies/404"},
    ).json()
    body = owner_client.post(f"/api/publisher/{created['system_id']}/autofill").json()
    assert body["autofill_warnings"] == ["IGDB: fetch failed (no such record)"]


def test_publisher_autofill_needs_manage_catalog(user_client, db_session):
    publisher = models.Publisher(name_en="Zvornik Gate")
    db_session.add(publisher)
    db_session.flush()
    response = user_client.post(f"/api/publisher/{publisher.system_id}/autofill")
    assert response.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Fill
# ---------------------------------------------------------------------------


def test_fill_publisher_runs_right_after_fill_studio():
    order = [spec.key for spec in FILL_ALL]
    assert order.index("publisher") == order.index("studio") + 1
    spec = PIPELINES["publisher"]
    assert spec.fill_only and not spec.in_replace_all


def test_publisher_fill_picks_a_linked_publisher_with_a_blank_column(db_session):
    spec = PIPELINES["publisher"]
    blank = models.Publisher(name_en="Zvornik A", igdb_id=1)
    page = models.Publisher(name_en="Zvornik B", igdb_link=PAGE_LINK)
    unlinked = models.Publisher(name_en="Zvornik C")
    full = models.Publisher(
        name_en="Zvornik D", igdb_id=2, igdb_link="x", logo_file="l.jpg",
        founded_date="2000", website_url="https://d", country="Japan",
    )
    db_session.add_all([blank, page, unlinked, full])
    db_session.flush()
    assert spec.fill_eligible(db_session, blank) is True
    assert spec.fill_eligible(db_session, page) is True
    assert spec.fill_eligible(db_session, unlinked) is False
    assert spec.fill_eligible(db_session, full) is False


def test_studio_fill_picks_an_igdb_linked_studio(db_session):
    spec = PIPELINES["studio"]
    linked = models.Studio(name_en="Zvornik IGDB", igdb_id=5)
    unlinked = models.Studio(name_en="Zvornik None")
    db_session.add_all([linked, unlinked])
    db_session.flush()
    assert spec.fill_eligible(db_session, linked) is True
    assert spec.fill_eligible(db_session, unlinked) is False


def _game(db_session, model=models.Game, **fields):
    name = "h_game_name_en" if model is models.HGame else "game_name_en"
    game = model(system_id=uuid.uuid4(), **{name: "Zvornik Game"}, **fields)
    db_session.add(game)
    db_session.flush()
    return game


def _credit(db_session, game, media_type, role, company):
    column = "studio_id" if role == "studio" else "publisher_id"
    db_session.add(models.MediaCredit(
        media_id=game.system_id, role=role,
        **{column: company.system_id},
    ))
    db_session.flush()


@pytest.fixture
def credited(db_session):
    """An IGDB-linked game crediting an unlinked studio and a linked
    publisher; an unlinked game crediting the same studio; an IGDB-linked
    h-game crediting an unlinked studio of its own."""
    studio = models.Studio(name_en="Zvornik Unlinked Dev")
    linked_pub = models.Publisher(name_en="Zvornik Linked Pub", igdb_id=31)
    h_studio = models.Studio(name_en="Zvornik H Dev")
    db_session.add_all([studio, linked_pub, h_studio])
    db_session.flush()
    game = _game(db_session, igdb_id=1029)
    _credit(db_session, game, "game", "studio", studio)
    _credit(db_session, game, "game", "publisher", linked_pub)
    no_igdb = _game(db_session)
    _credit(db_session, no_igdb, "game", "studio", studio)
    h_game = _game(db_session, models.HGame, igdb_id=1030)
    _credit(db_session, h_game, "h-game", "studio", h_studio)
    return {"game": game, "no_igdb": no_igdb, "h_game": h_game, "studio": studio}


def test_game_fill_picks_a_game_crediting_an_unlinked_company(db_session, credited):
    spec = PIPELINES["game"]
    from app.services.domain.checking import has_unlinked_igdb_companies

    assert has_unlinked_igdb_companies(db_session, credited["game"]) is True
    assert has_unlinked_igdb_companies(db_session, credited["no_igdb"]) is False
    assert spec.fill_eligible(db_session, credited["game"]) is True


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------


def _listed(response):
    assert response.status_code == 200, response.text
    return response.json()


def test_the_check_lists_unlinked_companies_on_igdb_linked_games(owner_client, credited):
    body = _listed(owner_client.get(CHECK))
    names = {(c["kind"], c["name"]) for c in body["companies"]}
    assert ("studio", "Zvornik Unlinked Dev") in names
    assert ("studio", "Zvornik H Dev") in names
    # Linked: not listed - so the listed rows are the missing id, not every credit.
    assert ("publisher", "Zvornik Linked Pub") not in names
    row = next(c for c in body["companies"] if c["name"] == "Zvornik Unlinked Dev")
    # Only the IGDB-linked game, not the one without an IGDB id.
    assert [e["system_id"] for e in row["entries"]] == [str(credited["game"].system_id)]
    assert body["count"] == len(body["companies"])


def test_the_check_hides_a_gated_type_from_a_mode_that_cannot_see_it(mode_client, credited):
    hidden = {c["name"] for c in _listed(mode_client("borderline").get(CHECK))["companies"]}
    assert "Zvornik H Dev" not in hidden
    assert "Zvornik Unlinked Dev" in hidden
    shown = {c["name"] for c in _listed(mode_client("unrestricted").get(CHECK))["companies"]}
    assert "Zvornik H Dev" in shown


def test_the_check_needs_manage_pipelines(user_client):
    assert user_client.get(CHECK).status_code in (401, 403)


def test_calculate_all_reports_the_check(owner_client, credited, monkeypatch):
    from app.services import calculation

    monkeypatch.setattr(calculation, "bulk_check_cover_image",
                        lambda db: {"missing_count": 0, "should_use_count": 0})
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["companies_without_igdb_link"] >= 2
    assert "without an IGDB link" in body["message"]


# ---------------------------------------------------------------------------
# Sheets
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("parse", [parse_studio_from_sheet, parse_publisher_from_sheet])
def test_a_sheet_carries_the_igdb_columns(parse):
    parsed = parse({"name_en": "X", "igdb_id": "1012", "igdb_link": API_LINK})
    assert parsed["igdb_id"] == 1012 and parsed["igdb_link"] == API_LINK


@pytest.mark.parametrize("parse", [parse_studio_from_sheet, parse_publisher_from_sheet])
def test_an_older_sheet_leaves_the_igdb_columns_alone(parse):
    parsed = parse({"name_en": "X"})
    assert "igdb_id" not in parsed and "igdb_link" not in parsed


@pytest.mark.parametrize("kind", ["studio", "publisher"])
def test_a_save_that_keeps_the_link_keeps_a_looked_up_id(owner_client, db_session, kind):
    """Modify sends no igdb_id: an id looked up from a page link survives a
    save that keeps the link, and is cleared by one that changes it."""
    model = models.Studio if kind == "studio" else models.Publisher
    row = model(name_en="Zvornik Slug", igdb_link=PAGE_LINK, igdb_id=1012)
    db_session.add(row)
    db_session.flush()
    kept = owner_client.put(
        f"/api/{kind}/{row.system_id}",
        json={"name_en": "Zvornik Slug Renamed", "igdb_link": PAGE_LINK},
    ).json()
    assert kept["igdb_id"] == 1012
    changed = owner_client.put(
        f"/api/{kind}/{row.system_id}",
        json={"name_en": "Zvornik Slug", "igdb_link": "https://www.igdb.com/companies/other"},
    ).json()
    assert changed["igdb_id"] is None
