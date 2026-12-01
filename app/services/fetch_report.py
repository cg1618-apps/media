"""
What the external sources did for one entry, reported past the autofills
that swallow their failures.

Every autofill catches its source's exception and logs it, so one source
down cannot cost the entry what the others return. That kept the run alive
and hid the failure: a Fill counted the entry as filled, and the Autofill
button said it had updated it. The runner now opens a report around each
entry's fetch (`collecting`), the autofills record into it (`fetch_failed`,
`fetch_warning`), and the runner reads it back.

The open report lives in a ContextVar. `run_in_threadpool` runs the fetch in
a copy of the caller's context, so the copy holds the same report object, and
what the worker thread appends is what the runner reads. With no report open
- a route that calls an autofill directly - recording is a no-op.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Iterator, Optional


@dataclass
class FetchReport:
    """One entry's source failures and warnings, as readable reasons such
    as "MAL: fetch failed (timeout)"."""

    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # A source skipped because its daily quota is spent (OMDb). Neither a
    # failure nor an ordinary warning: a run counts these entries apart and
    # says how many, a single action shows it as a warning.
    quota_spent: list[str] = field(default_factory=list)

    @property
    def reasons(self) -> list[str]:
        return self.failures + self.warnings + self.quota_spent


_current: ContextVar[Optional[FetchReport]] = ContextVar("fetch_report", default=None)


@contextmanager
def collecting() -> Iterator[FetchReport]:
    """Open a report for one entry's fetch; the autofills run inside it
    record into it."""
    report = FetchReport()
    token = _current.set(report)
    try:
        yield report
    finally:
        _current.reset(token)


def fetch_failed(source: str, detail: str) -> None:
    """A source raised and its autofill swallowed it. The caller has already
    logged it; this records it for the open report, if there is one."""
    report = _current.get()
    if report is not None:
        report.failures.append(f"{source}: fetch failed ({detail})")


def fetch_warning(source: str, detail: str) -> None:
    """A source answered nothing it could use, without failing - a spent
    budget, say. Recorded for the open report, if there is one."""
    report = _current.get()
    if report is not None:
        report.warnings.append(f"{source}: {detail}")


def fetch_quota_spent(source: str, detail: str) -> None:
    """A source was not asked because its daily quota is spent. Recorded once
    per source and detail for the open report, if there is one; the runner
    counts the entry as not refreshed rather than failed."""
    report = _current.get()
    if report is not None:
        reason = f"{source}: {detail}"
        if reason not in report.quota_spent:
            report.quota_spent.append(reason)
