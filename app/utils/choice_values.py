"""
How a fixed-choice value is stored, apart from whether it is on its list.

Whether a value is on its list is app/services/domain/fixed_choices.py's
question, asked only of what a save changes. These two only tidy what is
stored - text stripped, a blank None, a list in order - and never refuse a
value for being off its list, so a value already stored, restored by a Pull,
survives them.
"""

from typing import Any, Optional


def clean_choice(value: Any) -> Any:
    """A single choice as stored: text stripped, a blank None."""
    if isinstance(value, str):
        return value.strip() or None
    return value


def clean_choice_list(
    value: Any, allowed: tuple[str, ...], label: str
) -> Optional[list]:
    """
    A multi-choice field as stored: each value once, those on the list in its
    order, then any that are not, in the order given. None stays None
    (unknown); [] stays [] (none of them). Not a list is a ValueError.
    """
    if value is None:
        return None
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{label} must be a list of values.")
    chosen: list = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"{label} must be a list of values.")
        if item not in chosen:
            chosen.append(item)
    known = [option for option in allowed if option in chosen]
    return known + [item for item in chosen if item not in allowed]
