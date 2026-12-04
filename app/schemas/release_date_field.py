"""The shared release-date field validator, mounted by every media schema."""

from typing import Any, Optional

from pydantic import field_validator

from app.utils.release_date import is_valid, normalize


def coerce_release_date(value: Any) -> Optional[str]:
    """
    The canonical form of a release-date value, or None for blank; ValueError
    when it is not a date on the calendar. Shared with the PATCH routes, which
    take a free-form dict and so check by hand.
    """
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None

    canonical = normalize(value)
    if canonical is None or not is_valid(canonical):
        raise ValueError(
            f"{value!r} is not a release date. Use YYYY, YYYY-MM, or YYYY-MM-DD."
        )
    return canonical


def release_date_validator(*field_names: str):
    """
    A Pydantic validator for the named release-date fields. Accepts anything
    normalize() understands and stores the canonical form, so a client posting
    the legacy "JUL 2001" is corrected rather than rejected.
    """
    def validate(cls, v):
        return coerce_release_date(v)

    # Marked, so release_date_fields() can find the fields it validates.
    validate.release_date = True
    return field_validator(*field_names, mode="before")(classmethod(validate))


def release_date_fields(schema) -> tuple[str, ...]:
    """
    The fields a schema validates as release dates - the PATCH routes, whose
    body has no schema, check the same fields with coerce_release_date.
    """
    fields: list[str] = []
    for decorator in schema.__pydantic_decorators__.field_validators.values():
        func = getattr(decorator.func, "__func__", decorator.func)
        if getattr(func, "release_date", False):
            fields.extend(decorator.info.fields)
    return tuple(fields)
