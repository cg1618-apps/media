"""
A quote or meme holds text, an image, or both - never neither - and a meme
has an owner. Checked on POST, PUT and PATCH against the record as it would
be saved, and on taking the last image off a quote or meme with no text.
"""

import io
import uuid

import pytest
from PIL import Image as PILImage

from app import models
from app.services.integrations import image_library


@pytest.fixture(autouse=True)
def _library_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(image_library, "STATIC_DIR", str(tmp_path))


def _png():
    buf = io.BytesIO()
    PILImage.new("RGB", (20, 20), (10, 120, 10)).save(buf, format="PNG")
    return buf.getvalue()


# --- Quotes -----------------------------------------------------------------


@pytest.mark.parametrize("body", [{}, {"text": "   "}, {"text": "", "image_file": " "}])
def test_a_quote_with_no_text_and_no_image_is_refused(owner_client, db_session, body):
    response = owner_client.post("/api/quote/", json=body)

    assert response.status_code == 422
    assert db_session.query(models.Quote).count() == 0


@pytest.mark.parametrize(
    "body", [{"text": "名台詞"}, {"image_file": "library/a.jpg"}]
)
def test_a_quote_with_text_or_an_image_is_saved(owner_client, body):
    assert owner_client.post("/api/quote/", json=body).status_code == 200


def test_a_quote_edit_is_checked_against_the_merged_result(owner_client):
    quote = owner_client.post("/api/quote/", json={"text": "名台詞"}).json()
    url = f"/api/quote/{quote['system_id']}"

    assert owner_client.patch(url, json={"text": " "}).status_code == 422
    assert owner_client.put(url, json={"text": None}).status_code == 422
    # The mirror: an image in the same edit keeps it non-empty.
    assert (
        owner_client.patch(url, json={"text": "", "image_file": "library/a.jpg"}).status_code
        == 200
    )
    # And a later edit leaving the image alone still has it.
    assert owner_client.patch(url, json={"speaker": "誰"}).status_code == 200


# --- Memes ------------------------------------------------------------------


def _meme_body(sample_anime, **extra):
    return {"owner_type": "anime", "owner_id": str(sample_anime.system_id), **extra}


def test_a_meme_with_no_text_and_no_image_is_refused(owner_client, sample_anime):
    response = owner_client.post("/api/meme/", json=_meme_body(sample_anime, text=" "))
    assert response.status_code == 422


@pytest.mark.parametrize("extra", [{"text": "梗"}, {"image_file": "library/m.jpg"}])
def test_a_text_only_or_image_only_meme_is_saved(owner_client, sample_anime, extra):
    response = owner_client.post("/api/meme/", json=_meme_body(sample_anime, **extra))
    assert response.status_code == 200


def test_a_meme_with_no_owner_is_refused_before_the_database(owner_client, db_session):
    response = owner_client.post("/api/meme/", json={"text": "沒有擁有者"})

    assert response.status_code == 422
    assert "owner" in response.json()["detail"]
    assert db_session.query(models.Meme).count() == 0


def test_a_meme_edit_is_checked_against_the_merged_result(owner_client, sample_anime):
    meme = owner_client.post("/api/meme/", json=_meme_body(sample_anime, text="梗")).json()
    url = f"/api/meme/{meme['system_id']}"

    assert owner_client.patch(url, json={"text": ""}).status_code == 422
    assert owner_client.put(url, json={"text": None}).status_code == 422
    assert owner_client.patch(url, json={"owner_id": None}).status_code == 422
    assert owner_client.patch(url, json={"episode": "3"}).status_code == 200


# --- Taking the last image off ----------------------------------------------


def _with_image(client, owner_type, owner_id):
    image = client.post(
        "/api/images", files={"file": ("q.png", _png(), "image/png")}
    ).json()
    attachment = client.post(
        f"/api/images/{image['system_id']}/attach",
        json={"owner_type": owner_type, "owner_id": owner_id, "role": owner_type},
    )
    assert attachment.status_code == 201
    return image, attachment.json()


@pytest.mark.parametrize("text", [None, "有字"])
def test_detaching_the_image_of_a_quote_with_no_text_is_refused(
    owner_client, db_session, text
):
    body = {"image_file": "library/placeholder.jpg"} if text is None else {"text": text}
    quote = owner_client.post("/api/quote/", json=body).json()
    image, attachment = _with_image(owner_client, "quote", quote["system_id"])

    response = owner_client.delete(
        f"/api/images/{image['system_id']}/attach/{attachment['system_id']}"
    )

    # The mirror: a quote with text loses its image freely.
    assert response.status_code == (422 if text is None else 204)


@pytest.mark.parametrize("text", [None, "有字"])
def test_clearing_the_image_of_a_meme_with_no_text_is_refused(
    owner_client, sample_anime, text
):
    extra = {"image_file": "library/placeholder.jpg"} if text is None else {"text": text}
    meme = owner_client.post("/api/meme/", json=_meme_body(sample_anime, **extra)).json()
    _with_image(owner_client, "meme", meme["system_id"])

    response = owner_client.delete(f"/api/images/owners/meme/{meme['system_id']}/meme")

    assert response.status_code == (422 if text is None else 204)


def test_detach_of_a_quote_that_no_longer_exists_is_allowed(owner_client, db_session):
    image = owner_client.post(
        "/api/images", files={"file": ("q.png", _png(), "image/png")}
    ).json()
    attachment = models.ImageAttachment(
        image_id=uuid.UUID(image["system_id"]),
        owner_type="quote",
        owner_id=uuid.uuid4(),
        role="quote",
        position=0,
    )
    db_session.add(attachment)
    db_session.commit()

    response = owner_client.delete(
        f"/api/images/{image['system_id']}/attach/{attachment.system_id}"
    )
    assert response.status_code == 204
