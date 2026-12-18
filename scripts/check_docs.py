"""Check the Markdown docs: no page too long, no broken link.

Run from anywhere, with any Python 3 and no installed packages:

    python scripts/check_docs.py

Two things are checked:

- **Size.** A page over its word limit is split or trimmed, never waved
  through. ``CLAUDE.md`` has the smallest limit because every session loads it.
  ``docs/notes/`` is history and has none.
- **Links.** A relative link must name a file that exists, and its ``#anchor``
  a heading that file has.

CI runs this on every pull request, documentation-only ones included: they are
the ones that change what it checks.
"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

PAGE_LIMIT = 3000
CLAUDE_LIMIT = 1200

FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LINK = re.compile(r"(?<!!)\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(([^()\s]+(?:\([^()]*\)[^()\s]*)?)\)")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n\s*\n).)*?(?<!`)\1(?!`)", re.DOTALL)


def doc_files(root: Path) -> list[Path]:
    """Every Markdown page the rules cover."""
    pages = [root / "CLAUDE.md", root / "README.md"]
    pages += sorted((root / "docs").rglob("*.md"))
    pages += sorted((root / "deploy").rglob("*.md"))
    return [page for page in pages if page.is_file()]


def word_limit(root: Path, page: Path) -> int | None:
    """The most words ``page`` may hold; None for no limit."""
    relative = page.relative_to(root).as_posix()
    if relative == "CLAUDE.md":
        return CLAUDE_LIMIT
    if relative.startswith("docs/notes/"):
        return None
    return PAGE_LIMIT


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading, before any ``-1`` suffix."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = text.replace("`", "").replace("*", "").strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def prose_lines(text: str):
    """(line number, line) for every line outside a fenced code block."""
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            yield number, line


def anchors(text: str) -> set[str]:
    """Every anchor a page has, repeated headings numbered as GitHub does."""
    found: set[str] = set()
    seen: dict[str, int] = {}
    for _, line in prose_lines(text):
        match = HEADING.match(line)
        if not match:
            continue
        base = slug(match.group(2))
        count = seen.get(base, 0)
        seen[base] = count + 1
        found.add(f"{base}-{count}" if count else base)
    return found


def links(text: str):
    """(line number, target) for every inline link outside code.

    Matched over the whole page, not line by line: a link's text may wrap.
    """
    blanked = [""] * (text.count("\n") + 1)
    for number, line in prose_lines(text):
        blanked[number - 1] = line
    prose = CODE_SPAN.sub(_blank, "\n".join(blanked))
    for match in LINK.finditer(prose):
        yield prose.count("\n", 0, match.start()) + 1, match.group(1)


def _blank(match: re.Match) -> str:
    """Code is not a link; keep its newlines so line numbers stay right."""
    return re.sub(r"[^\n]", "x", match.group(0))


def check(root: Path) -> list[str]:
    """Every problem found, one line each."""
    problems = []
    anchors_of: dict[Path, set[str]] = {}

    for page in doc_files(root):
        name = page.relative_to(root).as_posix()
        text = page.read_text(encoding="utf-8")

        limit = word_limit(root, page)
        words = len(text.split())
        if limit is not None and words > limit:
            problems.append(f"{name}: {words} words, the limit is {limit}")

        for number, target in links(text):
            if re.match(r"[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
                continue
            path, _, anchor = unquote(target).partition("#")
            destination = (page.parent / path).resolve() if path else page
            if not destination.is_relative_to(root):
                # Another repository of the platform: not checked out on CI.
                continue
            if not destination.exists():
                problems.append(f"{name}:{number}: no such file: {target}")
                continue
            if not anchor or destination.suffix != ".md":
                continue
            if destination not in anchors_of:
                anchors_of[destination] = anchors(destination.read_text(encoding="utf-8"))
            if anchor not in anchors_of[destination]:
                problems.append(f"{name}:{number}: no such heading: {target}")

    return problems


def main() -> int:
    problems = check(ROOT)
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problem(s)" if problems else "Docs are fine.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
