"""
The rules that make a hentai a hentai, on every write path.

One invariant, and one place that keeps it:

  label     Every hentai entry carries the `hentai` content label, and every
            franchise whose type includes `Hentai` carries it too. A missing
            label means a PUBLIC entry, so this is never left to the admin: it
            is attached server-side, and a request that would take it off is
            refused (422). The mechanics are shared by every gated type and
            live in app/services/domain/gated_labels.py.

Beside it, a blank vocabulary column is stored as None on every write;
whether a value is on its list is the router factory's fixed-choice check
(fixed_choices.py), which looks only at what a save changes. The franchise
family - a hentai sits only in a franchise of the restricted family
(FRANCHISE_FAMILY_FOR_TYPE), which it shares with the h-comic it adapts - is
the router factory's check, run for every media type.

The write paths that reach them:

  form create / update, tracker PATCH   the registry's progress hooks
                                        (app/registry.py), which the router
                                        factory calls on all three
  Pull, sheet restore                   gated_labels.
                                        enforce_gated_label_invariants, run
                                        after the Hentai, Franchise and label
                                        tabs
  Calculate                             the Hentai Sync's Labels part
                                        (calculation.sync_type), the same
                                        function

The invariant is idempotent, so running it twice is always safe.
"""

from sqlalchemy.orm import Session

from app.services.domain import gated_labels
from app.utils.choice_values import clean_choice

MEDIA_TYPE = "hentai"
# The content label every hentai carries. Named here as well as in
# gated_types.REQUIRED_LABEL_FOR_TYPE so this module does not have to import
# the rbac layer at module scope; a unit test pins the two together.
LABEL_KEY = "hentai"

# ---------------------------------------------------------------------------
# The write hooks
# ---------------------------------------------------------------------------


def hentai_progress_hook(db: Session, entry) -> None:
    """
    The catalogue half of every form and tracker write: tidy the vocabulary
    columns (a blank is None), keep the label on.
    """
    entry.source_material = clean_choice(entry.source_material)
    entry.originality = clean_choice(entry.originality)
    entry.airing_status = clean_choice(entry.airing_status)
    if entry.system_id is not None:
        db.flush()
        gated_labels.ensure_entry_label(db, entry.system_id, LABEL_KEY)


def hentai_progress_hook_list(row, entry) -> None:
    """The viewer's half: a blank usefulness is None."""
    row.usefulness = clean_choice(row.usefulness)
