"""Measuring the public pages in a browser: what overflows the screen, which
pill wraps or spills, where things sit (layout.feature).

Phone widths are measured in a browser that behaves like a phone (a touch
screen, a mobile viewport, two device pixels per CSS pixel); 768 px and
wider in a desk browser. The header and the footer are left out: their own
sweep is in languages.feature, and another part of the site owns them.
"""

from contextlib import contextmanager

from .connections import SHARED_ADDRESS, header

WIDTHS = (320, 360, 375, 390, 412, 430, 768, 1024, 1280, 1440)
PHONE_BELOW = 768
LANGUAGES = {"Croatian": ("", "hr-HR"), "English": ("/en", "en-GB")}

# The public pages by the names the scenarios use, as Croatian paths. A
# "{report}" is the scenario's report page.
PAGES = {
    "the home page": "/",
    "the list of reports": "/oglasi/",
    "the map of reports": "/oglasi/karta/",
    "the report page": "{report}",
    "the form for a lost pet": "/prijava/nestao/",
    "the form for a found animal": "/prijava/pronaden/",
    "the form for a sighting": "/prijava/viden/",
    "the alerts page": "/obavijesti/",
    "the lost-link page": "/izgubljena-poveznica/",
    "the about page": "/o-nama/",
    "the privacy page": "/privatnost/",
}

# Open every fold, so what a person sees after pressing it is measured too.
OPEN_FOLDS = "() => document.querySelectorAll('main details').forEach(d => { d.open = true; })"

# Everything in <main> that sticks out of the screen. Left out: what scrolls
# sideways on purpose (the card strip, the photo strip), the map's own
# panes, and what is hidden from sight on purpose.
OVERFLOW = """async () => {
  await document.fonts.ready;
  const width = document.documentElement.clientWidth;
  const skip = '.leaflet-container, .cards-strip > *, .gallery > *, .hp-field, '
    + '.visually-hidden, .skip-link';
  const out = [];
  for (const el of document.querySelectorAll('main, main *')) {
    if (el.closest(skip)) continue;
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height) continue;
    if (box.right > width + 0.5 || box.left < -0.5) {
      out.push(`${el.tagName.toLowerCase()}.${String(el.className).trim().replace(/\\s+/g, '.')} `
        + `"${(el.innerText || '').trim().slice(0, 30)}" `
        + `${Math.round(box.left)}..${Math.round(box.right)}`);
    }
  }
  return {width, overflowing: out.slice(0, 10)};
}"""

# Every visible pill in <main>: buttons, chips, badges and the choice pills
# of forms and filters. A pill is one line, exactly its height, and what is
# in it stays inside its border.
PILLS = """async () => {
  await document.fonts.ready;
  const kinds = [['.button', 48], ['.choices label', 48], ['.chip', 24], ['.badge', 24]];
  const out = [];
  for (const [selector, height] of kinds) {
    for (const el of document.querySelectorAll(`main ${selector}`)) {
      if (el.closest('.hp-field, .leaflet-container')) continue;
      if (!el.checkVisibility()) continue;
      const box = el.getBoundingClientRect();
      if (!box.width) continue;
      const name = `${selector} "${(el.innerText || '').trim().slice(0, 30)}"`;
      if (Math.abs(box.height - height) > 0.5) {
        out.push(`${name} is ${box.height.toFixed(1)} px tall, not ${height}`);
        continue;
      }
      const range = document.createRange();
      range.selectNodeContents(el);
      const parts = [...range.getClientRects()].filter(r => r.width && r.height);
      const inside = parts.every(r => r.left >= box.left - 0.5 && r.right <= box.right + 0.5);
      if (!inside || el.scrollWidth > el.clientWidth + 1) {
        const right = Math.max(...parts.map(r => r.right));
        out.push(`${name}: its content runs to ${right.toFixed(1)}, `
          + `its border ends at ${box.right.toFixed(1)}`);
      }
    }
  }
  return out.slice(0, 10);
}"""

# The filter chips of report types: [left, top, width, height] each.
TYPE_CHIPS = """async () => {
  await document.fonts.ready;
  return [...document.querySelectorAll('main .choices-type label')]
    .filter(el => el.checkVisibility())
    .map(el => {
      const b = el.getBoundingClientRect();
      return [b.left, b.top, b.width, b.height];
    });
}"""

# [left, top] of the first visible element for each selector, keyed by name.
PLACES = """async (wanted) => {
  await document.fonts.ready;
  const out = {};
  for (const [name, selector] of Object.entries(wanted)) {
    const el = [...document.querySelectorAll(selector)].find(e => e.checkVisibility());
    if (!el) { out[name] = null; continue; }
    const b = el.getBoundingClientRect();
    out[name] = [b.left, b.top + window.scrollY];
  }
  return out;
}"""

# The chips of the colours and of the animal on a form: [left, width] each.
FORM_CHIPS = """async () => {
  await document.fonts.ready;
  const boxes = selector => [...document.querySelectorAll(selector)]
    .filter(el => el.checkVisibility())
    .map(el => { const b = el.getBoundingClientRect(); return [b.left, b.width]; });
  return {
    colours: boxes('main .choices-colours label'),
    animal: boxes('main .choices-species label'),
  };
}"""

# The date and the time fields of a form: [top, height] each.
DATE_AND_TIME = """async () => {
  await document.fonts.ready;
  const box = selector => {
    const b = document.querySelector(selector).getBoundingClientRect();
    return [b.top + window.scrollY, b.height];
  };
  return {date: box('main #id_event_date'), time: box('main #id_event_time')};
}"""

# Every set of app pills (WhatsApp, Viber, Facebook) on the page: the set's
# left edge and width, and [left, top, width] of each pill.
APP_PILLS = """async () => {
  await document.fonts.ready;
  return [...document.querySelectorAll('main .spread-main')]
    .filter(el => el.checkVisibility())
    .map(list => {
      const b = list.getBoundingClientRect();
      const pills = [...list.querySelectorAll('.button')].map(el => {
        const p = el.getBoundingClientRect();
        return [p.left, p.top, p.width];
      });
      return {left: b.left, width: b.width, pills};
    });
}"""

# The buttons of the report page's action row: [left, top, width, height] each.
ACTION_ROW = """async () => {
  await document.fonts.ready;
  const buttons = [...document.querySelectorAll('main .detail-actions .button')];
  return buttons.map(el => {
    const b = el.getBoundingClientRect();
    return [b.left, b.top + window.scrollY, b.width, b.height];
  });
}"""

# What is compared between the languages on each page, by CSS selector.
LANDMARKS = {
    "the home page": {
        "the heading": "main h1",
        "the first button": "main .entry-choices .button",
    },
    "the list of reports": {
        "the switch to the map": "main .page-links .button",
        "the type chips": "main .choices-type",
        "the first filter": "main .filters-more > summary, main .filters select",
    },
    "the map of reports": {
        "the type chips": "main .choices-type",
    },
}
# The first tick box of each form: the box's left edge only.
FIRST_BOX = "main form .checkbox-field input[type=checkbox]"


def phone(width: int) -> bool:
    return width < PHONE_BELOW


@contextmanager
def screen(browser, width: int, height: int, language: str):
    """A page in a fresh browser of this size: a phone below 768 px."""
    small = phone(width)
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=small,
        has_touch=small,
        device_scale_factor=2 if small else 1,
        locale=LANGUAGES[language][1],
        timezone_id="Europe/Zagreb",
    )
    context.set_extra_http_headers(header(SHARED_ADDRESS))
    try:
        yield context.new_page()
    finally:
        context.close()


def address(base_url: str, page_name: str, language: str, report_path: str = "") -> str:
    path = PAGES[page_name].replace("{report}", report_path)
    return base_url + LANGUAGES[language][0] + path


def open_page(page, url: str) -> None:
    response = page.goto(url, wait_until="load")
    assert response is not None and response.status == 200, (
        f"{url} answered {response.status if response else 'nothing'}"
    )
