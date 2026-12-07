"""
What a quote or meme must hold: text, an image, or both - never neither - and,
for a meme, an owner.

Checked by the quote and meme routers on every write, against the record as
it would be saved (the stored values with the write applied), and by the
image router before it takes the last image off a quote or meme with no text.
Pull and the sheet restore do not pass through here: they keep what the sheet
holds.
"""

from typing import Optional

from fastapi import HTTPException

# The owner types whose image lives in `image_file` and is the record's
# content, not a decoration of it.
CONTENT_IMAGE_OWNERS: frozenset[str] = frozenset({"quote", "meme"})


def is_blank(value) -> bool:
    """None, or a string holding nothing but whitespace."""
    return value is None or (isinstance(value, str) and not value.strip())


def require_text_or_image(kind: str, text: Optional[str], image_file: Optional[str]) -> None:
    """422 unless `text` or `image_file` holds something. `kind` is "quote"
    or "meme", for the message."""
    if is_blank(text) and is_blank(image_file):
        raise HTTPException(
            status_code=422, detail=f"A {kind} needs text or an image."
        )


def require_meme_owner(owner_id) -> None:
    """422 on a meme with no owner, before the database's one-owner CHECK
    would turn it into an integrity error."""
    if owner_id is None or (isinstance(owner_id, str) and not owner_id.strip()):
        raise HTTPException(status_code=422, detail="A meme needs an owner.")


def refuse_removing_the_only_content(owner_type: str, owner) -> None:
    """422 when taking the image off this quote or meme would leave it with
    neither text nor an image. Nothing to check for any other owner, or for
    one that no longer exists."""
    if owner_type not in CONTENT_IMAGE_OWNERS or owner is None:
        return
    if is_blank(owner.text):
        raise HTTPException(
            status_code=422,
            detail=f"A {owner_type} with no text keeps its image; add text first.",
        )
