"""
routers/account.py
The caller's own account settings.

Separate from routers/users.py, which is admin-only at the router level and
acts on other people. Everything here acts on the caller and only the caller:
no path takes a user id, and the update payload carries no identity, so there
is no shape of request that could point one of these at another account.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.routers.auth import check_username_limit, count_failed_password
from app.services.rbac.permissions import PERM_SELF_PASSWORD
from app.services.rbac.resolver import Viewer, get_viewer, require_permission
from app.services.security import (
    get_password_hash,
    validate_new_password,
    verify_password,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/account", tags=["Account"])


def _current_user(db: Session, viewer: Viewer) -> models.User:
    """
    The row behind the session, or 401.

    resolve_viewer never raises - a bad cookie resolves to the guest viewer
    with username None - so "who is asking" and "is anyone asking" are two
    questions and this asks the second. 401 with the same detail and header
    every other refusal in this app sends, so the SPA sees one shape.
    """
    unauthenticated = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or insufficient permissions",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not viewer.user_id:
        raise unauthenticated
    user = db.get(models.User, viewer.user_id)
    if user is None:
        raise unauthenticated
    return user


def _to_response(user: models.User) -> schemas.AccountSettingsResponse:
    return schemas.AccountSettingsResponse(
        username=user.username,
        role_name=user.role_ref.name if user.role_ref else "guest",
    )


@router.get(
    "/settings",
    response_model=schemas.AccountSettingsResponse,
    summary="My Account Settings",
)
def get_settings(
    db: Session = Depends(get_db), viewer: Viewer = Depends(get_viewer)
):
    return _to_response(_current_user(db, viewer))


@router.put("/password", summary="Change My Password")
def change_password(
    payload: schemas.OwnPasswordChange,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_permission(PERM_SELF_PASSWORD)),
):
    """
    Change your own password, given the current one.

    A wrong current password is 400, not 401: the SPA reads 401 as a lost
    session and would sign the person out for a typo. It counts against the
    username as a failed sign-in does, and shares that limit: once the
    username is locked, this answers 429 as the login does. Does NOT end the
    account's sessions - the person changing it is the one holding them; a
    reset link or the admin setting it does.

    Gated on self.password, which the admin role has locked off: the admin
    sets its own password on /users.
    """
    user = _current_user(db, viewer)
    check_username_limit(user.username)
    if not verify_password(payload.current_password, user.hashed_password):
        count_failed_password(user.username)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your current password is not right.",
        )
    try:
        validate_new_password(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    user.hashed_password = get_password_hash(payload.new_password)
    db.commit()
    logger.info("%s changed their own password", user.username)
    return {"message": "Password changed."}
