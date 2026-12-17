"""scripts/check_docs.py: page sizes and links, on a small tree of its own.

It never reads this repository's docs. A documentation-only pull request skips
pytest, so whether the real pages pass is the CI step's job, not this file's.
"""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_docs.py"
spec = importlib.util.spec_from_file_location("check_docs", SCRIPT)
check_docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_docs)


@pytest.fixture
def repo(tmp_path):
    """A repository whose docs are all fine."""
    root = tmp_path.resolve()
    (root / "docs" / "notes").mkdir(parents=True)
    (root / "CLAUDE.md").write_text("# Rules\n", encoding="utf-8")
    (root / "docs" / "api.md").write_text(
        "# API\n\n## Games — `/api/game`\n\n## Games — `/api/game`\n",
        encoding="utf-8",
    )
    return root


def write(root, name, text):
    (root / name).write_text(text, encoding="utf-8")


def test_a_clean_tree_has_no_problems(repo):
    write(
        repo,
        "docs/page.md",
        "[file](api.md) [heading](api.md#games--apigame) "
        "[repeated](api.md#games--apigame-1) [web](https://example.com/x.md) "
        "[here](#own)\n\n## Own\n",
    )
    assert check_docs.check(repo) == []


@pytest.mark.parametrize(
    ("name", "limit"),
    [("CLAUDE.md", check_docs.CLAUDE_LIMIT), ("docs/big.md", check_docs.PAGE_LIMIT)],
)
def test_a_page_over_its_limit_is_a_problem(repo, name, limit):
    write(repo, name, "word " * limit)
    assert check_docs.check(repo) == []
    write(repo, name, "word " * (limit + 1))
    assert check_docs.check(repo) == [f"{name}: {limit + 1} words, the limit is {limit}"]


def test_notes_have_no_size_limit_but_their_links_are_checked(repo):
    write(
        repo,
        "docs/notes/history.md",
        "word " * (check_docs.PAGE_LIMIT + 1) + "\n[gone](gone.md)\n",
    )
    assert check_docs.check(repo) == ["docs/notes/history.md:2: no such file: gone.md"]


def test_a_missing_heading_is_a_problem(repo):
    write(repo, "docs/page.md", "# Page\n\n[x](api.md#films)\n")
    assert check_docs.check(repo) == ["docs/page.md:3: no such heading: api.md#films"]


def test_a_link_whose_text_wraps_is_checked(repo):
    write(repo, "docs/page.md", "# Page\n\n[two\nlines](gone.md)\n")
    assert check_docs.check(repo) == ["docs/page.md:3: no such file: gone.md"]


def test_links_and_headings_inside_code_are_ignored(repo):
    write(
        repo,
        "docs/page.md",
        "`[x](gone.md)`\n\n```\n[y](gone.md)\n# Not a heading\n```\n",
    )
    assert check_docs.check(repo) == []
    write(
        repo,
        "docs/page.md",
        "[z](#not-a-heading)\n\n```\n# Not a heading\n```\n",
    )
    assert check_docs.check(repo) == ["docs/page.md:1: no such heading: #not-a-heading"]


def test_a_link_out_of_the_repository_is_not_checked(repo):
    write(repo, "docs/page.md", "[platform](../../docs/registry.md)\n")
    assert check_docs.check(repo) == []
