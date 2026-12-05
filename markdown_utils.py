from __future__ import annotations

import nh3
from markdown_it import MarkdownIt


_MARKDOWN = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
_ALLOWED_TAGS = {
    "p", "br", "h1", "h2", "h3", "h4", "strong", "em", "ul", "ol", "li",
    "blockquote", "code", "pre", "hr",
}


def render_markdown(value: str) -> str:
    rendered = _MARKDOWN.render(value)
    return nh3.clean(
        rendered,
        tags=_ALLOWED_TAGS,
        attributes={},
        url_schemes=set(),
        strip_comments=True,
    )
