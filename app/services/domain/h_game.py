"""
The rules that make an h-game an h-game, on every write path.

Two invariants, and one place that keeps them:

  values    The fixed-choice fields carry closed vocabularies from
            app/utils/constants.py: playstyle, language_availability and
            is_main are single choices, dialogue_audio, sound_effect,
            h_presentation, art_style, h_art_style and platform lists. A
            value a save changes to that is off its list is refused (422) by
            the shared check (fixed_choices.py); one already stored is kept.
            A list is de-duplicated and kept in vocabulary order, so two ways
            of ticking the same boxes store the same list. An empty list is
            kept as an answer ("none of these"), distinct from null
            ("unknown").

  label     Every h-game entry carries the `h-game` content label, and every
            franchise whose type includes `H-Game` carries it too. The
            machinery is every gated type's (gated_labels.py); this module
            only stamps it in the hook.

The write paths that reach them:

  form create / update, tracker PATCH   the router's fixed-choice check
                                        (fixed_choices.py), then the
                                        registry's progress hook
                                        (app/registry.py)
  Pull, sheet restore                   the parser keeps known values only;
                                        gated_labels' generic pass re-attaches
                                        the label after the tab lands
  Calculate                             the same generic pass

H-Game has no rule of its own beyond these - no region, nothing derived - so
it has no invariant pass of its own: the label is the only thing a restore
could break, and the pass every gated type shares covers it.
"""

import logging
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.services.domain.gated_labels import ensure_entry_label
from app.services.domain.hierarchy import check_entry_franchise_family
from app.utils.choice_values import clean_choice, clean_choice_list
from app.utils.constants import (
    GAME_IS_MAIN,
    H_GAME_ART_STYLES,
    H_GAME_AUDIO_AVAILABILITY,
    H_GAME_H_ART_STYLES,
    H_GAME_H_PRESENTATIONS,
    H_GAME_LANGUAGE_AVAILABILITY,
    H_GAME_PLATFORMS,
    H_GAME_PLAYSTYLES,
)

logger = logging.getLogger(__name__)

MEDIA_TYPE = "h-game"
# Named here as well as in gated_types.REQUIRED_LABEL_FOR_TYPE so this module
# does not import the rbac layer at module scope; a unit test pins the two.
LABEL_KEY = "h-game"

# column -> (vocabulary, what an error calls it). The multi-choice lists.
CHOICE_LISTS: dict[str, tuple[tuple[str, ...], str]] = {
    "dialogue_audio": (H_GAME_AUDIO_AVAILABILITY, "dialogue audio"),
    "sound_effect": (H_GAME_AUDIO_AVAILABILITY, "sound effect"),
    "h_presentation": (H_GAME_H_PRESENTATIONS, "H presentation"),
    "art_style": (H_GAME_ART_STYLES, "art style"),
    "h_art_style": (H_GAME_H_ART_STYLES, "H art style"),
    "platform": (H_GAME_PLATFORMS, "platform"),
}

# The single choices, the same way.
SINGLE_CHOICES: dict[str, tuple[tuple[str, ...], str]] = {
    "playstyle": (H_GAME_PLAYSTYLES, "playstyle"),
    "language_availability": (H_GAME_LANGUAGE_AVAILABILITY, "language availability"),
    # Game's vocabulary, shared with it - see check_game_is_main.
    "is_main": (GAME_IS_MAIN, "is_main"),
}


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------


def lenient_choice_list(value, allowed: tuple[str, ...], label: str) -> Optional[list[str]]:
    """
    The Sheets parser's form of clean_choice_list (app/utils/choice_values.py): a restore must not
    abort a whole tab over one hand-typed cell, so an unknown value is logged
    and dropped rather than raised. Accepts a list or a comma-separated
    string.
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",") if part.strip()]
    if not isinstance(value, (list, tuple)):
        logger.warning("%s: %r is not a list of values; cleared.", label, value)
        return None
    known = [item for item in value if isinstance(item, str) and item in allowed]
    dropped = [item for item in value if item not in known]
    if dropped:
        logger.warning("%s: unknown value(s) %r dropped.", label, dropped)
    return [option for option in allowed if option in set(known)]


# ---------------------------------------------------------------------------
# The write paths
# ---------------------------------------------------------------------------


def _clean_catalog(entry) -> None:
    """Every h-game vocabulary column, tidied on the entry as it will be:
    a blank single choice is None, a list de-duplicated in list order."""
    for column in SINGLE_CHOICES:
        setattr(entry, column, clean_choice(getattr(entry, column)))
    for column, (allowed, label) in CHOICE_LISTS.items():
        setattr(entry, column, clean_choice_list(getattr(entry, column), allowed, label))


def h_game_progress_hook(db: Session, entry) -> None:
    """
    The catalogue half of every form and tracker write: tidy the values,
    keep the label on. Raised as a 422 here because this is the one place
    every write path passes through; whether a value is on its list is the
    router's check (fixed_choices.py), which looks only at what the save
    changes.
    """
    try:
        _clean_catalog(entry)
        # The router factory checks this too; the hook keeps it with the
        # type, as h-comic's does, so the rule holds whichever runs.
        check_entry_franchise_family(
            db, getattr(entry, "franchise_id", None), MEDIA_TYPE
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if entry.system_id is not None:
        db.flush()
        ensure_entry_label(db, entry.system_id, LABEL_KEY)


def h_game_progress_hook_list(row, entry) -> None:
    """The player's half: a blank usefulness is None."""
    row.usefulness = clean_choice(row.usefulness)
