"""Keeps "e-mail" whole on every page: a phone never breaks it at its hyphen.

A browser may break a line after any hyphen, and CSS cannot forbid that
inside a text node, so on a phone "e-" ended a line and "mail" began the
next in about 145 Croatian strings. ``NoBreakEmailMiddleware`` wraps the
word in every HTML page in ``<span class="no-break">`` (``static/css/site.css``)
after it is rendered, so the strings, the catalogues and the tests keep the
plain word. Only text a person reads is touched: never a tag, an attribute,
a form's value or a raw-text element. Emails are not HTTP responses and are
never wrapped.
"""

import re
from html.parser import HTMLParser

NO_BREAK_CLASS = "no-break"
NO_BREAK_OPEN = f'<span class="{NO_BREAK_CLASS}">'
NO_BREAK_CLOSE = "</span>"
HTML_CONTENT_TYPE = "text/html"
# A quick test before parsing; every form of the word contains it.
WORD_HINT = "-mail"
# Elements whose text is not shown as page text, is a form's value, or must
# stay as written; a span inside them would be shown, sent or invalid.
UNTOUCHED_ELEMENTS = frozenset(
    {
        "script",
        "style",
        "textarea",
        "title",
        "pre",
        "code",
        "option",
        "optgroup",
        "svg",
        "math",
        "noscript",
    }
)
# "e-mail" with any Croatian ending ("e-mailom"), in any capitals; not in an
# address ("moj-e-mail@x.hr", "x@e-mail.hr"). The ending is kept outside the
# span: nothing can break the word between the span and the letters after it.
EMAIL_WORD = re.compile(
    r"(?P<word>e-mail)(?P<ending>[^\W\d_]*+)(?![\w@]|\.\w)",
    re.IGNORECASE,
)
WRAPPED_EMAIL_WORD = rf"{NO_BREAK_OPEN}\g<word>{NO_BREAK_CLOSE}\g<ending>"
# How much of a misplaced text an error message shows.
SHOWN_TEXT_CHARS = 40


class _TextRuns(HTMLParser):
    """Collects (line, column, text) of every run of page text outside the
    untouched elements and outside spans that already do not break."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.runs = []
        self._untouched_depth = 0
        self._spans_untouched = []

    def handle_starttag(self, tag, attrs):
        if tag in UNTOUCHED_ELEMENTS:
            self._untouched_depth += 1
        elif tag == "span":
            classes = (dict(attrs).get("class") or "").split()
            is_no_break = NO_BREAK_CLASS in classes
            self._spans_untouched.append(is_no_break)
            if is_no_break:
                self._untouched_depth += 1

    def handle_endtag(self, tag):
        if tag in UNTOUCHED_ELEMENTS:
            self._untouched_depth = max(0, self._untouched_depth - 1)
        elif tag == "span" and self._spans_untouched and self._spans_untouched.pop():
            self._untouched_depth -= 1

    def handle_data(self, data):
        if not self._untouched_depth and WORD_HINT in data.lower():
            line, column = self.getpos()
            self.runs.append((line, column, data))


def _line_starts(html: str) -> list[int]:
    return [0] + [match.end() for match in re.finditer("\n", html)]


def wrap_email_word(html: str) -> str:
    """The page with every "e-mail" in its text inside a span that does not break."""
    if WORD_HINT not in html.lower():
        return html
    parser = _TextRuns()
    parser.feed(html)
    parser.close()
    starts = _line_starts(html)
    pieces = []
    done = 0
    for line, column, text in parser.runs:
        offset = starts[line - 1] + column
        if html[offset : offset + len(text)] != text:
            raise ValueError(
                f"wrap_email_word: text {text[:SHOWN_TEXT_CHARS]!r} is not at line {line}, "
                f"column {column}"
            )
        pieces += [html[done:offset], EMAIL_WORD.sub(WRAPPED_EMAIL_WORD, text)]
        done = offset + len(text)
    return "".join(pieces) + html[done:]


class NoBreakEmailMiddleware:
    """Wraps "e-mail" in every whole HTML response; streaming ones are left alone."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.streaming or not response.get("Content-Type", "").startswith(HTML_CONTENT_TYPE):
            return response
        html = response.content.decode(response.charset)
        wrapped = wrap_email_word(html)
        if wrapped != html:
            response.content = wrapped.encode(response.charset)
            if response.has_header("Content-Length"):
                response["Content-Length"] = str(len(response.content))
        return response
