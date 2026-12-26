"""Convert Azure DevOps rich text to plain text for indexing and evaluation."""

import re
from html import unescape
from html.parser import HTMLParser


class _TextParser(HTMLParser):
    _blocks = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "pre", "blockquote"}
    _ignored = {"script", "style", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.image_sources = []
        self.lists = []
        self.skip = 0
        self.pre = False

    def handle_starttag(self, tag, attrs):
        if tag in self._ignored:
            self.skip += 1
        if self.skip:
            return
        if tag in self._blocks:
            self.parts.append("\n")
        if tag == "pre":
            self.pre = True
        elif tag in {"ol", "ul"}:
            self.lists.append(0 if tag == "ol" else None)
        elif tag == "li":
            if self.lists and self.lists[-1] is not None:
                self.lists[-1] += 1
                self.parts.append(f"{self.lists[-1]}. ")
            else:
                self.parts.append("- ")
        elif tag in {"td", "th"}:
            self.parts.append(" ")
        elif tag == "img":
            if source := dict(attrs).get("src"):
                self.image_sources.append(source)
            self.parts.append(" [Imagem anexada ao ticket] ")

    def handle_endtag(self, tag):
        if tag in self._ignored:
            self.skip = max(0, self.skip - 1)
        elif not self.skip:
            if tag in self._blocks:
                self.parts.append("\n")
            if tag in {"ol", "ul"} and self.lists:
                self.lists.pop()
            if tag == "pre":
                self.pre = False

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data if self.pre else re.sub(r"[^\S\n]+", " ", data))


def image_sources(value: str) -> list[str]:
    parser = _TextParser()
    parser.feed(value)
    parser.close()
    return parser.image_sources


def html_to_text(value: str) -> str:
    parser = _TextParser()
    parser.feed(value)
    parser.close()
    # Some Azure fields contain doubly encoded entities. Decode without
    # parsing a second time so technical expressions remain literal text.
    text = unescape("".join(parser.parts)).replace("\xa0", " ")
    text = re.sub(r"(?m)^(-|\d+\.) +\n+", r"\1 ", text)
    return "\n".join(line.rstrip() for line in text.splitlines() if line.strip()).strip()
