"""HTML -> main text for the LLM (develop.md §6 step 2)."""

import hashlib
import re

from selectolax.lexbor import LexborHTMLParser as HTMLParser

_DROP = "script, style, noscript, svg, iframe, template, textarea, nav, footer, header, form"
_BLOCK = {
    "p",
    "div",
    "li",
    "br",
    "tr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "section",
    "article",
    "dd",
    "dt",
    "table",
    "ul",
    "ol",
    "pre",
}


def visible_text(html: str) -> str:
    tree = HTMLParser(html)
    body = tree.body or tree.root
    if body is None:
        return ""
    for n in body.css(_DROP):
        n.decompose()
    # Put a newline after block elements so lines survive text extraction.
    for n in body.traverse():
        if n.tag in _BLOCK:
            n.insert_after("\n")
    text = body.text(separator=" ", strip=False)
    lines = (re.sub(r"[ \t 　]+", " ", ln).strip() for ln in text.splitlines())
    out: list[str] = []
    for ln in lines:
        if ln and (not out or out[-1] != ln):
            out.append(ln)
    return "\n".join(out)


def page_title(html: str) -> str:
    node = HTMLParser(html).css_first("title")
    return node.text(strip=True) if node else ""


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
