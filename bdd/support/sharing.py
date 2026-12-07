"""What the share block on a page hands out: its app links and its ready texts."""

from urllib.parse import unquote

# How much of an app link names it in the found texts.
LINK_LABEL_CHARS = 40

# The ready texts of the share block (reports/_share.html), by their labels.
FIELDS = {
    "link": "Poveznica na ovaj oglas",
    "message": "Tekst za poruku",
    "group": "Tekst za Facebook grupu",
    "caption": "Opis za Instagram",
}


def texts(page) -> dict[str, str]:
    """Every text the share block on ``page`` offers to send somewhere: each
    ready text, and each app link with its address decoded."""
    block = page.locator("section.spread")
    found = {
        f"the field {label}": block.locator(f'[id="{field_id}"]').input_value()
        for label, field_id in (
            (FIELDS["link"], "share-link"),
            (FIELDS["message"], "share-message"),
            (FIELDS["group"], "share-group"),
            (FIELDS["caption"], "share-caption"),
        )
    }
    hrefs = block.locator("a[href]").evaluate_all("links => links.map(a => a.getAttribute('href'))")
    for href in hrefs:
        found[f"the link {href[:LINK_LABEL_CHARS]}"] = unquote(href)
    data = block.evaluate(
        "b => [b.dataset.title, b.dataset.url, b.dataset.textWithoutLink].join(' ')"
    )
    found["what the share sheet gets"] = data
    return found
