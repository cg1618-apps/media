"""
Below 0 is refused on every write schema that carries a count.

Mixed into the Create and Update schemas (and a book unit's and an order
step's write schemas), never into a Response: a Pull keeps what the sheet
held, and a read must not refuse a stored value. The labels and the rule are
app/services/domain/count_limits.py's, which the raw-dict write paths (the
entry PATCH and PUT /api/me/list) apply too.
"""

from pydantic import BaseModel, ValidationInfo, field_validator

from app.services.domain.count_limits import COUNT_LABELS, below_zero_message


class NonNegativeCounts(BaseModel):
    @field_validator(*COUNT_LABELS, check_fields=False)
    @classmethod
    def _not_below_zero(cls, value, info: ValidationInfo):
        if value is not None and value < 0:
            raise ValueError(below_zero_message(info.field_name))
        return value
