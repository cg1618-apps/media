"""Shared ORM mixins used across media models."""

from app.utils.name_normalize import names_of
from app.utils.name_order import DISPLAY_ORDER, SORT_ORDER, first_name


class NameFallbackMixin:
    """
    Mixin providing standardized multi-language fallback logic for display names.
    Ensures consistent UI presentation across different media levels.
    """

    _name_fields: list = []
    # The order display_name reads _name_fields in (app/utils/name_order.py).
    # Comic overrides it with display_order_for("comic").
    _name_display_order: tuple = DISPLAY_ORDER

    @property
    def display_name(self) -> str:
        """The name shown for this row: the first filled name in its display
        order, or "" when it has none. Characters, identities and the
        companies and people override this with a chosen display name."""
        return first_name(self, self._name_fields, self._name_display_order)

    @property
    def sort_name(self) -> str:
        """The name this row sorts by: the first filled name in SORT_ORDER."""
        return first_name(self, self._name_fields, SORT_ORDER)

    def get_fallback_name(self, sequence_keys: list, start_from: str = "CN") -> str:
        """
        Sequence: Iterate through provided fields and return the first non-empty value.
        """
        # Determine starting index based on preference
        start_idx = 0
        for i, (lang, _) in enumerate(sequence_keys):
            if lang == start_from:
                start_idx = i
                break

        # Return first non-empty string found from start point
        for i in range(start_idx, len(sequence_keys)):
            val = sequence_keys[i][1]
            if val and str(val).strip():
                return str(val).strip()
        return ""

    def get_all_names(self) -> set:
        """
        Every name this row answers to, lowercased. An `*_alt` column is a
        comma-separated list, so each of its fragments is a name of its own
        (see names_of).
        """
        return {name.lower() for name in names_of(self, self._name_fields)}
