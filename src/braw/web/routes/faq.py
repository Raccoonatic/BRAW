# **************************************************************************** #
#                                                                              #
#                                                    ▒▓              ▓▒        #
#    faq.py                                         ▒▒ ▓▓▓        ▓▓▓ ▒▒       #
#                                                   ▒▒▒░░▒▒░▓░░▓░▒▒░░▒▒▒       #
#    By: Mapache <luis.torcate@huellatina.org>       █░  ░░░ ░░ ░░░  ░█        #
#                                                    ███████░░░░███████        #
#    Created: 2026/12/23 22:51:12 by Mapache        ░▒▒██ ▓  ██  ▓ ██▒▒░       #
#    Updated: 2026/12/23 22:51:23 by Mapache            ▒ ░██  ██░ ▒           #
#                                                          ██████              #
#                                                                              #
# **************************************************************************** #

"""Routes for BRAW's searchable local Markdown FAQ library."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, abort, render_template, request

from braw.core.faq import get_faq_article, search_faq_articles
from braw.web.auth import login_required

faq_bp = Blueprint("faq", __name__)


@faq_bp.get("/faq")
@login_required
def index() -> Any:
    """List and filter FAQ articles by search keyword."""
    query = request.args.get("q", "").strip()
    articles = search_faq_articles(query)
    return render_template("faq.html", articles=articles, query=query)


@faq_bp.get("/faq/<slug>")
@login_required
def detail(slug: str) -> Any:
    """Display one full rendered Markdown FAQ article."""
    article = get_faq_article(slug)
    if article is None:
        abort(404)
    return render_template("faq_article.html", article=article)
