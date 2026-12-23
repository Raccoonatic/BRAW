# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    faq.py                                         ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:50:19 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:51:25 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Markdown FAQ article loader, keyword search, and HTML renderer."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import markdown

DEFAULT_FAQ_DIR = Path(__file__).resolve().parents[1] / "web" / "faq"
TAGS_RE = re.compile(r"<!--\s*tags:\s*([^>]+?)\s*-->", re.IGNORECASE)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


@dataclass(frozen=True)
class FaqArticle:
    """Single parsed FAQ guide stored as a local Markdown file."""

    slug: str
    title: str
    summary: str
    tags: tuple[str, ...]
    raw_markdown: str
    html_body: str


def _parse_markdown_file(md_path: Path) -> FaqArticle:
    raw = md_path.read_text(encoding="utf-8")

    # Extract optional <!-- tags: ... --> before stripping HTML comments.
    tags_match = TAGS_RE.search(raw)
    tags = tuple(
        t.strip().lower()
        for t in (tags_match.group(1).split(",") if tags_match else [])
        if t.strip()
    )

    cleaned = HTML_COMMENT_RE.sub("", raw).strip()
    title = md_path.stem.replace("-", " ").title()
    summary = ""
    body_lines: list[str] = []

    for line in cleaned.splitlines():
        stripped = line.strip()
        if stripped.startswith("# ") and not body_lines and title == md_path.stem.replace("-", " ").title():
            title = stripped[2:].strip()
            continue
        body_lines.append(line)
        if not summary and stripped and not stripped.startswith(("#", "-", "*", "1.", ">")):
            # Strip simple Markdown bold/code markers for clean card previews.
            summary = stripped.replace("**", "").replace("`", "")

    body_md = "\n".join(body_lines).strip()
    html_body = markdown.markdown(body_md, extensions=["fenced_code", "tables"])

    return FaqArticle(
        slug=md_path.stem,
        title=title,
        summary=summary[:180],
        tags=tags,
        raw_markdown=cleaned,
        html_body=html_body,
    )


def load_faq_articles(faq_dir: Path = DEFAULT_FAQ_DIR) -> list[FaqArticle]:
    """Load and sort all local Markdown FAQ guides."""
    if not faq_dir.is_dir():
        return []
    return [
        _parse_markdown_file(path)
        for path in sorted(faq_dir.glob("*.md"), key=lambda p: p.name)
    ]


def search_faq_articles(query: str, faq_dir: Path = DEFAULT_FAQ_DIR) -> list[FaqArticle]:
    """Filter FAQ guides by keyword across title, tags, and full article text."""
    articles = load_faq_articles(faq_dir)
    terms = [term.lower() for term in query.strip().split() if term]
    if not terms:
        return articles

    matches: list[FaqArticle] = []
    for article in articles:
        haystack = f"{article.title} {' '.join(article.tags)} {article.raw_markdown}".lower()
        if all(term in haystack for term in terms):
            matches.append(article)
    return matches


def get_faq_article(slug: str, faq_dir: Path = DEFAULT_FAQ_DIR) -> FaqArticle | None:
    """Safely look up one FAQ guide by exact slug (immune to path traversal)."""
    for article in load_faq_articles(faq_dir):
        if article.slug == slug:
            return article
    return None
