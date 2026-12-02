"""
The fetch report: what an entry's sources did, recorded past the autofills
that swallow their failures, and read back by the runner.
"""

import asyncio

from starlette.concurrency import run_in_threadpool

from app.services.fetch_report import collecting, fetch_failed, fetch_warning


def test_records_into_the_open_report():
    with collecting() as report:
        fetch_failed("MAL", "timeout")
        fetch_warning("Comic Vine", "hourly budget spent; try again later")

    assert report.failures == ["MAL: fetch failed (timeout)"]
    assert report.warnings == ["Comic Vine: hourly budget spent; try again later"]
    assert report.reasons == [
        "MAL: fetch failed (timeout)",
        "Comic Vine: hourly budget spent; try again later",
    ]


def test_recording_with_no_report_open_is_a_no_op():
    fetch_failed("MAL", "timeout")
    fetch_warning("AniList", "nothing")
    with collecting() as report:
        pass
    assert report.reasons == []


def test_a_report_closes_with_its_block():
    with collecting() as first:
        pass
    fetch_failed("MAL", "after the block")
    assert first.failures == []


def test_records_from_inside_run_in_threadpool():
    """The runner fetches in a worker thread; what the thread records must
    reach the report the event-loop side opened."""

    def fetch():
        fetch_failed("TMDB", "503")

    async def run():
        with collecting() as report:
            await run_in_threadpool(fetch)
        return report

    report = asyncio.run(run())
    assert report.failures == ["TMDB: fetch failed (503)"]


def test_two_entries_get_two_reports():
    async def run():
        reports = []
        for source in ("MAL", "AniList"):
            with collecting() as report:
                await run_in_threadpool(fetch_failed, source, "down")
            reports.append(report)
        return reports

    first, second = asyncio.run(run())
    assert first.failures == ["MAL: fetch failed (down)"]
    assert second.failures == ["AniList: fetch failed (down)"]
