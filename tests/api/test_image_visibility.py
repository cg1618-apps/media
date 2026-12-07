"""
The image library answers only for the records the caller can see: detach
checks the owner as attach does, and the library list, its owner-type filter,
its cast photo count and the delete refusal leave hidden attachments out.

`nsfw_label` (through `hidden_anime`) is load-bearing: without a label in the
graph nothing is hidden and every refusal below would pass vacuously. Each
refusal is paired with the same call from a writer whose mode shows the label.
"""

import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image as PILImage

from app import models
from app.main import app
from app.services.integrations import image_library
from app.services.rbac.permissions import (
    ENTITY_VIEW_PERMISSIONS,
    PERM_MANAGE_CATALOG,
    PERM_MANAGE_IMAGES,
)
from app.services.rbac.seed import default_user_permissions
from tests.api.conftest import (  # noqa: F401
    catalog_writer,
    hidden_anime,
    make_viewer,
    nsfw_label,
)


@pytest.fixture(autouse=True)
def _library_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(image_library, "STATIC_DIR", str(tmp_path))


def _png(color=(200, 30, 30)):
    buf = io.BytesIO()
    PILImage.new("RGB", (40, 30), color).save(buf, format="PNG")
    return buf.getvalue()


def _upload(client, color=(200, 30, 30)):
    response = client.post(
        "/api/images", files={"file": ("c.png", _png(color), "image/png")}
    )
    assert response.status_code == 201
    return response.json()


def _attach(client, image, owner_type, owner_id):
    response = client.post(
        f"/api/images/{image['system_id']}/attach",
        json={"owner_type": owner_type, "owner_id": str(owner_id), "role": "cover"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def blind(catalog_writer):  # noqa: F811
    return catalog_writer(
        extra={PERM_MANAGE_IMAGES}, username="blindimages", label_keys=()
    )


@pytest.fixture
def seeing(db_session, blind):
    """The same writer with nsfw shown, on a client of its own so the two
    sessions can be asked in one test."""
    return make_viewer(
        db_session,
        TestClient(app),
        "seeingimages",
        default_user_permissions()
        | ENTITY_VIEW_PERMISSIONS
        | {PERM_MANAGE_CATALOG, PERM_MANAGE_IMAGES},
        label_keys=("nsfw",),
    )


# --- Detach -----------------------------------------------------------------


def test_detach_404s_for_a_writer_who_cannot_see_the_owner(
    db_session, owner_client, blind, hidden_anime  # noqa: F811
):
    image = _upload(owner_client)
    attachment = _attach(owner_client, image, "anime", hidden_anime.system_id)

    response = blind.delete(
        f"/api/images/{image['system_id']}/attach/{attachment['system_id']}"
    )

    assert response.status_code == 404
    assert db_session.query(models.ImageAttachment).count() == 1


def test_detach_succeeds_for_a_writer_who_can_see_the_owner(
    db_session, owner_client, seeing, hidden_anime  # noqa: F811
):
    image = _upload(owner_client)
    attachment = _attach(owner_client, image, "anime", hidden_anime.system_id)

    response = seeing.delete(
        f"/api/images/{image['system_id']}/attach/{attachment['system_id']}"
    )

    assert response.status_code == 204
    assert db_session.query(models.ImageAttachment).count() == 0


def test_a_quote_on_a_hidden_entry_is_hidden_with_it(
    db_session, owner_client, owner_user, blind, seeing, hidden_anime  # noqa: F811
):
    quote = models.Quote(
        system_id=uuid.uuid4(),
        media_id=hidden_anime.system_id,
        author_id=owner_user.id,
        text="q",
    )
    db_session.add(quote)
    db_session.commit()
    image = _upload(owner_client)
    attachment = _attach(owner_client, image, "quote", quote.system_id)
    url = f"/api/images/{image['system_id']}/attach/{attachment['system_id']}"

    assert blind.get("/api/images").json()["total"] == 0
    assert blind.delete(url).status_code == 404
    assert seeing.delete(url).status_code == 204


@pytest.mark.parametrize("owner_type", ["character-identity", "book-unit"])
def test_an_attachment_whose_owner_is_gone_can_still_be_detached(
    db_session, owner_client, owner_type
):
    """Only a hidden owner is refused: an identity or a book unit that no
    longer exists would otherwise leave its attachment stuck for good."""
    image = _upload(owner_client)
    attachment = models.ImageAttachment(
        image_id=uuid.UUID(image["system_id"]),
        owner_type=owner_type,
        owner_id=uuid.uuid4(),
        role="cover",
        position=0,
    )
    db_session.add(attachment)
    db_session.commit()

    response = owner_client.delete(
        f"/api/images/{image['system_id']}/attach/{attachment.system_id}"
    )

    assert response.status_code == 204


# --- The library list -------------------------------------------------------


def test_an_image_attached_only_to_hidden_records_is_left_out(
    owner_client, blind, seeing, hidden_anime, sample_anime  # noqa: F811
):
    hidden_only = _upload(owner_client)
    _attach(owner_client, hidden_only, "anime", hidden_anime.system_id)
    visible = _upload(owner_client, color=(30, 30, 200))
    _attach(owner_client, visible, "anime", sample_anime.system_id)

    body = blind.get("/api/images").json()
    assert [row["system_id"] for row in body["images"]] == [visible["system_id"]]
    assert body["total"] == 1

    # The mirror: the label shown, both are listed.
    body = seeing.get("/api/images").json()
    assert {row["system_id"] for row in body["images"]} == {
        hidden_only["system_id"],
        visible["system_id"],
    }
    assert body["total"] == 2


def test_hidden_attachments_are_left_out_of_a_listed_image(
    owner_client, blind, seeing, hidden_anime, sample_anime  # noqa: F811
):
    image = _upload(owner_client)
    _attach(owner_client, image, "anime", hidden_anime.system_id)
    _attach(owner_client, image, "anime", sample_anime.system_id)

    (row,) = blind.get("/api/images").json()["images"]
    assert [a["owner_id"] for a in row["attachments"]] == [str(sample_anime.system_id)]

    (row,) = seeing.get("/api/images").json()["images"]
    assert len(row["attachments"]) == 2


def test_the_owner_type_filter_ignores_hidden_attachments(
    db_session, owner_client, blind, seeing, hidden_anime, sample_anime  # noqa: F811
):
    image = _upload(owner_client)
    _attach(owner_client, image, "anime", hidden_anime.system_id)
    character = models.Character(system_id=uuid.uuid4(), name_en="Shown")
    db_session.add(character)
    db_session.commit()
    _attach(owner_client, image, "character", character.system_id)

    assert blind.get("/api/images?owner_type=anime").json()["total"] == 0
    assert seeing.get("/api/images?owner_type=anime").json()["total"] == 1


def _cast_photo(db_session, entry, storage_key):
    character = models.Character(system_id=uuid.uuid4(), name_en="Cast")
    db_session.add(character)
    db_session.flush()
    db_session.add(
        models.CharacterCasting(
            character_id=character.system_id,
            media_type="anime",
            entry_id=entry.system_id,
            photo_file=storage_key,
        )
    )
    db_session.commit()


def test_the_cast_photo_count_ignores_hidden_castings(
    db_session, owner_client, blind, seeing, hidden_anime, sample_anime  # noqa: F811
):
    image = _upload(owner_client)
    _cast_photo(db_session, hidden_anime, image["storage_key"])
    _cast_photo(db_session, sample_anime, image["storage_key"])

    (row,) = blind.get("/api/images").json()["images"]
    assert row["cast_photo_count"] == 1
    (row,) = seeing.get("/api/images").json()["images"]
    assert row["cast_photo_count"] == 2


# --- Delete -----------------------------------------------------------------


def test_the_delete_refusal_counts_visible_attachments_only(
    owner_client, blind, hidden_anime, sample_anime  # noqa: F811
):
    image = _upload(owner_client)
    _attach(owner_client, image, "anime", hidden_anime.system_id)
    _attach(owner_client, image, "anime", sample_anime.system_id)

    response = blind.delete(f"/api/images/{image['system_id']}")

    assert response.status_code == 409
    assert "attached to 1 owner(s)" in response.json()["detail"]


def test_an_image_every_use_of_which_is_hidden_is_not_found(
    db_session, owner_client, blind, seeing, hidden_anime  # noqa: F811
):
    image = _upload(owner_client)
    _attach(owner_client, image, "anime", hidden_anime.system_id)

    assert blind.delete(f"/api/images/{image['system_id']}").status_code == 404
    # The mirror: a writer who sees the owner is refused for the use instead.
    assert seeing.delete(f"/api/images/{image['system_id']}").status_code == 409
    assert db_session.query(models.Image).count() == 1
