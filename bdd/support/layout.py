"""Measuring the public pages in a browser: what overflows the screen, which
pill wraps or spills, where things sit (layout.feature).

Phone widths are measured in a browser that behaves like a phone (a touch
screen, a mobile viewport, two device pixels per CSS pixel); 768 px and
wider in a desk browser. The header and the footer are left out: their own
sweep is in languages.feature, and another part of the site owns them.
"""

from contextlib import contextmanager
from http import HTTPStatus

from .connections import SHARED_ADDRESS, header
from .scenario import report

WIDTHS = (320, 360, 375, 390, 412, 430, 768, 1024, 1280, 1440)
PHONE_BELOW = 768
# A real phone has twice the pixels of its viewport.
PHONE_PIXEL_RATIO = 2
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
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  const LABEL_CHARS = 30;
  const SHOWN = 10;
  await document.fonts.ready;
  const width = document.documentElement.clientWidth;
  const skip = '.leaflet-container, .cards-strip > *, .gallery > *, .hp-field, '
    + '.visually-hidden, .skip-link';
  const out = [];
  for (const el of document.querySelectorAll('main, main *')) {
    if (el.closest(skip)) continue;
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height) continue;
    if (box.right > width + ROUNDING_PX || box.left < -ROUNDING_PX) {
      out.push(`${el.tagName.toLowerCase()}.${String(el.className).trim().replace(/\\s+/g, '.')} `
        + `"${(el.innerText || '').trim().slice(0, LABEL_CHARS)}" `
        + `${Math.round(box.left)}..${Math.round(box.right)}`);
    }
  }
  return {width, overflowing: out.slice(0, SHOWN)};
}"""

# Every visible pill in <main>: buttons, chips, badges and the choice pills
# of forms and filters. A pill is one line, exactly its height, and what is
# in it stays inside its border.
PILLS = """async () => {
  // Buttons and choice pills are 48 px tall, chips and badges 24 px.
  const BUTTON_PX = 48;
  const CHIP_PX = 24;
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  const LABEL_CHARS = 30;
  const SHOWN = 10;
  await document.fonts.ready;
  const kinds = [
    ['.button', BUTTON_PX], ['.choices label', BUTTON_PX], ['.chip', CHIP_PX], ['.badge', CHIP_PX],
  ];
  const out = [];
  for (const [selector, height] of kinds) {
    for (const el of document.querySelectorAll(`main ${selector}`)) {
      if (el.closest('.hp-field, .leaflet-container')) continue;
      if (!el.checkVisibility()) continue;
      const box = el.getBoundingClientRect();
      if (!box.width) continue;
      const name = `${selector} "${(el.innerText || '').trim().slice(0, LABEL_CHARS)}"`;
      if (Math.abs(box.height - height) > ROUNDING_PX) {
        out.push(`${name} is ${box.height.toFixed(1)} px tall, not ${height}`);
        continue;
      }
      const range = document.createRange();
      range.selectNodeContents(el);
      const parts = [...range.getClientRects()].filter(r => r.width && r.height);
      const inside = parts.every(
        r => r.left >= box.left - ROUNDING_PX && r.right <= box.right + ROUNDING_PX);
      if (!inside || el.scrollWidth > el.clientWidth + 1) {
        const right = Math.max(...parts.map(r => r.right));
        out.push(`${name}: its content runs to ${right.toFixed(1)}, `
          + `its border ends at ${box.right.toFixed(1)}`);
      }
    }
  }
  return out.slice(0, SHOWN);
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
def screen(browser, width: int, height: int, language: str, storage_state=None, script=None):
    """A page in a fresh browser of this size: a phone below 768 px.
    ``storage_state``: a person's cookies (their own pages); ``script``: run
    before the page's own (a phone's share sheet)."""
    small = phone(width)
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=small,
        has_touch=small,
        device_scale_factor=PHONE_PIXEL_RATIO if small else 1,
        locale=LANGUAGES[language][1],
        timezone_id="Europe/Zagreb",
        storage_state=storage_state,
    )
    if script:
        context.add_init_script(script)
    context.set_extra_http_headers(header(SHARED_ADDRESS))
    try:
        yield context.new_page()
    finally:
        context.close()


def report_path(context, label: str | None = None) -> str:
    """The path of the scenario's report (or the one called ``label``), without the site's
    address."""
    return report(context, label).url.removeprefix(context.base_url)


def address(base_url: str, page_name: str, language: str, report_path: str = "") -> str:
    manage_path = report_path + "vlasnik/"
    path = PAGES[page_name].replace("{report}", report_path).replace("{manage}", manage_path)
    return base_url + LANGUAGES[language][0] + path


def open_page(page, url: str) -> None:
    response = page.goto(url, wait_until="load")
    assert response is not None and response.status == HTTPStatus.OK, (
        f"{url} answered {response.status if response else 'nothing'}"
    )


def open_any(page, url: str) -> int:
    """Open a page that may answer 404 on purpose; its status."""
    response = page.goto(url, wait_until="load")
    assert response is not None, f"{url} answered nothing"
    return response.status


# A phone's share sheet that takes text, so the share block shows its
# "Podijeli" button as on a phone (static/js/share.js).
SHARE_SHEET = "navigator.share = async () => {}; navigator.canShare = () => true;"

# The pages of one report, by the names the scenarios use: "{report}" is the
# report page's path, "{manage}" its manage page's.
PAGES.update(
    {
        "the image page": "{report}slika/",
        "the flag form": "{report}sumnjiv/",
        "the manage page": "{manage}",
        "the page that asks how the search ended": "{manage}rijeseno/",
        # Rows only for a chosen county (places/views.py).
        "the vets page": "/veterinari/?zupanija=grad-zagreb",
        "the emergency page": "/hitno/",
        "the emergency page for Grad Zagreb": "/hitno/?zupanija=grad-zagreb",
    }
)

# Controls whose row, column and size are compared between the languages,
# by page: the choice chips and the buttons that stand in fixed tracks.
CONTROL_SETS = {
    "the image page": "main .image-kinds .button, main .image-actions .button",
    "the alerts page": "main .choices label",
    "the flag form": "main .choices label",
    "the form for a lost pet": "main .choices label",
    "the vets page": "main .choices label, main .place-actions .button",
    "the emergency page": "main .place-actions .button",
    "the emergency page for Grad Zagreb": "main .place-actions .button",
}

# [group, left, top within its group, width, height, label] of each visible
# control; a group is the set of choices or the row of buttons it stands in.
CONTROLS = """async (selector) => {
  await document.fonts.ready;
  const groups = [];
  return [...document.querySelectorAll(selector)].filter(el => el.checkVisibility()).map(el => {
    const group = el.closest('.choices, .place-actions, .image-actions, .image-kinds');
    let index = groups.indexOf(group);
    if (index < 0) { groups.push(group); index = groups.length - 1; }
    const b = el.getBoundingClientRect();
    const first = group.getBoundingClientRect();
    return [index, b.left, b.top - first.top, b.width, b.height, (el.innerText || '').trim()];
  });
}"""

# Choose (or unchoose) every chip of the page in turn: what changes in its
# box or its weight.
CHOOSING = """async () => {
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  await document.fonts.ready;
  const changed = [];
  for (const label of document.querySelectorAll('main .choices label')) {
    const input = label.querySelector('input');
    if (!input || !label.checkVisibility()) continue;
    const before = label.getBoundingClientRect();
    const weight = getComputedStyle(label).fontWeight;
    const was = input.checked;
    input.checked = !was;
    const after = label.getBoundingClientRect();
    const weightAfter = getComputedStyle(label).fontWeight;
    input.checked = was;
    const name = (label.innerText || '').trim();
    if (Math.abs(after.width - before.width) > ROUNDING_PX
      || Math.abs(after.height - before.height) > ROUNDING_PX
        || Math.abs(after.left - before.left) > ROUNDING_PX) {
      const one = before.width.toFixed(1), other = after.width.toFixed(1);
      changed.push(`"${name}" is ${one} wide one way and ${other} the other`);
    }
    if (weight !== weightAfter) {
      changed.push(`"${name}" is weight ${weight} one way and ${weightAfter} the other`);
    }
  }
  return changed;
}"""

# The header's items: [left, top, width, height] each, the switch last.
HEADER_ITEMS = """async () => {
  await document.fonts.ready;
  return [...document.querySelectorAll('header .nav a, header .language-switch')].map(el => {
    const b = el.getBoundingClientRect();
    return [b.left, b.top, b.width, b.height];
  });
}"""

# Notices and tiles: what breaks the contract (white, a thin line and a 4px
# left rule; a tile's heading an h2 of 20/28).
NOTICES_AND_TILES = """async () => {
  const WHITE = 'rgb(255, 255, 255)';
  const RULE_PX = 4;
  const LABEL_CHARS = 30;
  await document.fonts.ready;
  const wrong = [];
  for (const el of document.querySelectorAll('main .status-band, main .notice, main .message')) {
    if (!el.checkVisibility()) continue;
    const s = getComputedStyle(el);
    const name = `${el.className} "${(el.innerText || '').trim().slice(0, LABEL_CHARS)}"`;
    if (s.backgroundColor !== WHITE) {
      wrong.push(`${name} is filled ${s.backgroundColor}`);
    }
    const sides = [s.borderTopWidth, s.borderRightWidth, s.borderBottomWidth].map(parseFloat);
    if (sides.some(w => w !== 1) || parseFloat(s.borderLeftWidth) !== RULE_PX) {
      wrong.push(`${name} has borders ${sides.join('/')} and a ${s.borderLeftWidth} left rule`);
    }
  }
  for (const tile of document.querySelectorAll('main .next-step')) {
    if (!tile.checkVisibility()) continue;
    const head = tile.querySelector('.next-title');
    if (!head) {
      wrong.push(`a tile has no heading: "${tile.innerText.trim().slice(0, LABEL_CHARS)}"`);
      continue;
    }
    const s = getComputedStyle(head);
    if (head.tagName !== 'H2' || s.fontSize !== '20px' || s.lineHeight !== '28px') {
      const size = `${head.tagName} ${s.fontSize}/${s.lineHeight}`;
      wrong.push(`the tile heading "${head.innerText.trim()}" is ${size}`);
    }
  }
  return wrong;
}"""

# The share block, each set of it (the Croatian one and the folded English
# one): its rows in order, where their words start, the gaps between them,
# the share button's width against the app pills', the group steps; and the
# block's horizontal rules.
SHARE_BLOCK = """async () => {
  await document.fonts.ready;
  const visible = el => el.checkVisibility() && el.getBoundingClientRect().height > 0;
  const words = el => {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.textContent.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const r = [...range.getClientRects()].find(r => r.width);
      if (r) return r.left;
    }
    return null;
  };
  const sets = [];
  for (const set of document.querySelectorAll('main [data-share]')) {
    const own = el => el.closest('[data-share]') === set;
    const found = {rows: [], starts: [], gaps: [], links: 0, sheet: null, pills: null, steps: []};
    const copies = [...set.querySelectorAll('[data-share-copy$="-link"]')];
    found.links = copies.filter(el => own(el) && !el.hidden).length;
    for (const list of set.querySelectorAll('.spread-actions')) {
      if (!own(list)) continue;
      const rows = [...list.querySelectorAll('.link-action')].filter(visible);
      found.rows.push(...rows.map(el => el.innerText.trim().replace(/ \\(.*\\)$/, '')));
      if (list.querySelector('svg')) {
        found.starts.push(rows.map(el => [el.innerText.trim(), words(el)]));
      }
      const items = [...list.children].filter(visible);
      const gaps = items.slice(1).map(
        (li, i) => li.getBoundingClientRect().top - items[i].getBoundingClientRect().bottom
      );
      if (gaps.length) found.gaps.push(gaps);
    }
    const shown = el => own(el) && visible(el);
    const sheet = [...set.querySelectorAll('.spread-sheet .button')].find(shown);
    const pills = [...set.querySelectorAll('.spread-main')].find(shown);
    if (sheet) found.sheet = sheet.getBoundingClientRect().width;
    if (pills) found.pills = pills.getBoundingClientRect().width;
    for (const p of set.querySelectorAll('.spread-steps')) {
      if (!own(p) || !visible(p)) continue;
      const s = getComputedStyle(p);
      found.steps.push([s.fontSize, parseFloat(s.marginTop)]);
    }
    sets.push(found);
  }
  const lines = [];
  for (const el of document.querySelectorAll('main .spread details, main .spread')) {
    if (!visible(el)) continue;
    const s = getComputedStyle(el), b = el.getBoundingClientRect();
    if (parseFloat(s.borderTopWidth) > 0) lines.push(b.top + scrollY);
    if (parseFloat(s.borderBottomWidth) > 0) lines.push(b.bottom + scrollY);
  }
  return {sets, lines: lines.sort((a, b) => a - b)};
}"""

# Each card's date, line by line: a line must not start or end with a dot.
# A dot is a "·" in the text or one drawn before a part and not hidden by
# the clipping box.
CARD_DATES = """async () => {
  // Words whose tops are closer than this stand on one line.
  const SAME_LINE_PX = 4;
  await document.fonts.ready;
  const wrong = [];
  for (const time of document.querySelectorAll('main .card-meta time')) {
    if (!time.checkVisibility()) continue;
    const box = time.getBoundingClientRect();
    const tokens = [];
    const walker = document.createTreeWalker(time, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      for (let i = 0; i < node.textContent.length; i++) {
        if (!node.textContent[i].trim()) continue;
        const range = document.createRange();
        range.setStart(node, i); range.setEnd(node, i + 1);
        const r = range.getBoundingClientRect();
        const dot = node.textContent[i] === '\\u00b7';
        if (r.width) tokens.push({dot, left: r.left, top: r.top});
      }
    }
    for (const part of time.querySelectorAll('span')) {
      const content = getComputedStyle(part, '::before').content;
      if (!content.includes('\\u00b7')) continue;
      const r = part.getBoundingClientRect();
      const half = parseFloat(getComputedStyle(part).fontSize) * .5;
      if (r.left + half > box.left) tokens.push({dot: true, left: r.left, top: r.top});
    }
    const rows = [];
    for (const t of tokens) {
      const row = rows.find(row => Math.abs(row[0].top - t.top) < SAME_LINE_PX);
      if (row) row.push(t); else rows.push([t]);
    }
    for (const row of rows) {
      row.sort((a, b) => a.left - b.left);
      if (row[0].dot || row[row.length - 1].dot) {
        const text = time.innerText.replace(/\\s+/g, ' ').trim();
        wrong.push(`"${text}" has a dot at a line's ${row[0].dot ? 'start' : 'end'}`);
        break;
      }
    }
  }
  return wrong;
}"""

# Points 21px above, below, left and right of the middle of each element:
# those a tap would not reach it at.
TAP_TARGETS = """async (selectors) => {
  // "each is reached 21 px from its middle in every direction"
  const REACH_PX = 21;
  await document.fonts.ready;
  const missed = [];
  for (const [name, selector] of Object.entries(selectors)) {
    const el = [...document.querySelectorAll(selector)].find(e => e.checkVisibility());
    if (!el) { missed.push(`${name} is not shown`); continue; }
    el.scrollIntoView({block: 'center'});
    const b = el.getBoundingClientRect();
    const x = b.left + b.width / 2, y = b.top + b.height / 2;
    for (const [dx, dy] of [[0, -REACH_PX], [0, REACH_PX], [-REACH_PX, 0], [REACH_PX, 0]]) {
      const hit = document.elementFromPoint(x + dx, y + dy);
      if (!hit || !(hit === el || el.contains(hit))) {
        const size = `${b.width.toFixed(0)}x${b.height.toFixed(0)}`;
        missed.push(`${name} (${size}) is not reached ${dx}, ${dy} px from its middle`);
      }
    }
  }
  return missed;
}"""

# The top of the h1, of "when and where" and of the "no photo" line.
HEADING_TOPS = """async () => {
  await document.fonts.ready;
  const top = s => {
    const el = document.querySelector(s);
    return el ? el.getBoundingClientRect().top + scrollY : null;
  };
  return {h1: top('main h1'), when: top('main .detail-when'), nophoto: top('main .detail-nophoto')};
}"""

# The labels of the footer's links that take more than one line.
FOOTER_TWO_LINES = """async () => {
  await document.fonts.ready;
  const links = [...document.querySelectorAll('footer .footer-links a')];
  return links.filter(el => el.checkVisibility()).filter(el => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const lines = [...range.getClientRects()].filter(r => r.width);
    const tops = new Set(lines.map(r => Math.round(r.top)));
    return tops.size > 1;
  }).map(el => el.innerText.trim());
}"""

# The gap between the bottom of the report page's map and the line under it.
UNDER_MAP = """async () => {
  await document.fonts.ready;
  const map = document.querySelector('main #detail-map').getBoundingClientRect();
  const line = document.querySelector('main #detail-map + p').getBoundingClientRect();
  return line.top - map.bottom;
}"""


# Checks the scenarios name ("Marko checks that ... on ..."): each a script
# that returns what breaks the rule on the page, and the argument it takes.

# The first link after the h1 ("Pogledaj oglas" in a conversation): an
# action on its own line, 48px tall, like the manage page's link.
LINK_UNDER_TITLE = """async () => {
  // 48 px, less rounding.
  const MIN_HEIGHT_PX = 47.5;
  await document.fonts.ready;
  const h1 = document.querySelector('main h1');
  const link = [...document.querySelectorAll('main a')].find(
    a => h1.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING
  );
  if (!link) return ['no link after the title'];
  const name = link.innerText.trim(), height = link.getBoundingClientRect().height;
  const wrong = [];
  if (!link.classList.contains('link-action')) wrong.push(`"${name}" is a link in a sentence`);
  if (height < MIN_HEIGHT_PX) wrong.push(`"${name}" is ${height.toFixed(0)} px tall`);
  return wrong;
}"""

# Every <summary> in main is 16px, and nothing inside it is larger.
SUMMARIES = """async () => {
  const SUMMARY_PX = 16;
  const LABEL_CHARS = 40;
  await document.fonts.ready;
  const wrong = [];
  for (const s of document.querySelectorAll('main summary')) {
    if (!s.checkVisibility()) continue;
    const sizes = [s, ...s.querySelectorAll('*')]
      .map(el => parseFloat(getComputedStyle(el).fontSize));
    const own = parseFloat(getComputedStyle(s).fontSize);
    if (own !== SUMMARY_PX || Math.max(...sizes) > SUMMARY_PX) {
      wrong.push(`"${s.innerText.trim().slice(0, LABEL_CHARS)}" is ${Math.max(...sizes)} px`);
    }
  }
  return wrong;
}"""

# The share block's WhatsApp, Viber and Facebook: 16px like every other
# button, at least 12px between the label (with its mark) and each side.
APP_PILL_TYPE = """async () => {
  // 12 px beside each label, less rounding.
  const MIN_SIDE_PX = 11.5;
  await document.fonts.ready;
  const wrong = [];
  let seen = 0;
  for (const b of document.querySelectorAll('main .spread-main .button')) {
    if (!b.checkVisibility()) continue;
    seen++;
    const s = getComputedStyle(b), name = b.innerText.trim();
    if (s.fontSize !== '16px') wrong.push(`"${name}" is ${s.fontSize}`);
    const range = document.createRange();
    range.selectNodeContents(b);
    const words = range.getBoundingClientRect(), box = b.getBoundingClientRect();
    const border = parseFloat(s.borderLeftWidth);
    const left = words.left - box.left - border, right = box.right - border - words.right;
    if (Math.min(left, right) < MIN_SIDE_PX) {
      wrong.push(`"${name}" has ${left.toFixed(1)} and ${right.toFixed(1)} px beside its label`);
    }
  }
  if (!seen) wrong.push('no app pills');
  return wrong;
}"""

# The image page's formats are a choice: the choice chips' 14px semibold, a
# thin grey line; the chosen one tinted with the 2px violet border.
FORMAT_CHIPS = """async () => {
  const CHOSEN_BORDER = '2px rgb(91, 42, 165)';
  const CHOSEN_FILL = 'rgb(243, 238, 251)';
  const BORDER = '1px rgb(123, 120, 134)';
  await document.fonts.ready;
  const wrong = [];
  const pills = [...document.querySelectorAll('main .image-kinds a')];
  if (!pills.length) return ['no format pills'];
  for (const a of pills) {
    const s = getComputedStyle(a), name = a.innerText.trim();
    if (s.fontSize !== '14px' || s.fontWeight !== '600') {
      wrong.push(`"${name}" is ${s.fontSize}/${s.fontWeight}`);
    }
    const border = `${s.borderTopWidth} ${s.borderTopColor}`;
    if (a.hasAttribute('aria-current')) {
      if (border !== CHOSEN_BORDER || s.backgroundColor !== CHOSEN_FILL) {
        wrong.push(`the chosen "${name}" has a ${border} border on ${s.backgroundColor}`);
      }
    } else if (border !== BORDER) {
      wrong.push(`"${name}" has a ${border} border`);
    }
  }
  return wrong;
}"""

# Every copy row of a share block carries the copy icon.
COPY_ICONS = """async () => {
  await document.fonts.ready;
  const rows = [...document.querySelectorAll('main .spread-actions [data-share-copy].link-action')]
    .filter(b => b.checkVisibility());
  if (!rows.length) return ['no copy rows shown'];
  return rows.filter(b => !b.querySelector('svg')).map(b => `"${b.innerText.trim()}" has no icon`);
}"""

# The groups of the argument end at one right edge (each group's rightmost box).
RIGHT_EDGES = """async (groups) => {
  await document.fonts.ready;
  const wrong = [], edges = [];
  for (const [name, selector] of Object.entries(groups)) {
    const boxes = [...document.querySelectorAll(selector)].filter(el => el.checkVisibility());
    if (!boxes.length) { wrong.push(`${name} is not shown`); continue; }
    edges.push([name, Math.max(...boxes.map(el => el.getBoundingClientRect().right))]);
  }
  const rights = edges.map(([, right]) => right);
  if (Math.max(...rights) - Math.min(...rights) > 1) {
    wrong.push(edges.map(([name, right]) => `${name} ends at ${right.toFixed(1)}`).join(', '));
  }
  return wrong;
}"""

# A form's labels are 500, as on the posting form; chips, tick boxes and the
# photo area have their own.
FORM_LABELS = """async () => {
  const LABEL_CHARS = 40;
  await document.fonts.ready;
  return [...document.querySelectorAll('main label')]
    .filter(l => l.checkVisibility())
    .filter(l => !l.closest('.choices, .checkbox-field, .photo-drop, .hp-field'))
    .filter(l => getComputedStyle(l).fontWeight !== '500')
    .map(l => `"${l.innerText.trim().slice(0, LABEL_CHARS)}" is ${getComputedStyle(l).fontWeight}`);
}"""

# "Ili objavi oglas:" on the not-found page: 24px above it, 8px under it.
NOT_FOUND_GAPS = """async () => {
  const ABOVE_PX = 24;
  const BELOW_PX = 8;
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  await document.fonts.ready;
  const line = document.querySelector('main .not-found-more');
  if (!line) return ['no "Or post a report"'];
  const box = line.getBoundingClientRect();
  const above = box.top - line.previousElementSibling.getBoundingClientRect().bottom;
  const below = line.nextElementSibling.getBoundingClientRect().top - box.bottom;
  return Math.abs(above - ABOVE_PX) > ROUNDING_PX || Math.abs(below - BELOW_PX) > ROUNDING_PX
    ? [`${above.toFixed(1)} px above and ${below.toFixed(1)} px below`] : [];
}"""

# The y of every horizontal rule drawn in main: a visible top or bottom
# border of a block at least 100px wide, rules within a pixel counted once.
# Scripts put it first in their body.
RULES = """
  const RULE_MIN_WIDTH_PX = 100;
const rules = () => {
  const ys = [];
  const drawn = (style, side) => parseFloat(style[`border${side}Width`]) > 0
    && style[`border${side}Style`] !== 'none' && !style[`border${side}Color`].endsWith(', 0)')
    && style[`border${side}Color`] !== 'transparent';
  for (const el of document.querySelectorAll('main *')) {
    const style = getComputedStyle(el);
    if (style.display.startsWith('inline') || !el.checkVisibility()) continue;
    const box = el.getBoundingClientRect();
    if (box.width < RULE_MIN_WIDTH_PX) continue;
    // Each rule at its lower edge, whichever side draws it.
    if (drawn(style, 'Top')) ys.push(box.top + parseFloat(style.borderTopWidth));
    if (drawn(style, 'Bottom')) ys.push(box.bottom);
  }
  ys.sort((a, b) => a - b);
  return ys.filter((y, i) => i === 0 || y - ys[i - 1] > 1);
};
"""

# The report page's video and fundraiser sections: the same rule and space
# above them; the video's button as wide as "Podijeli" in the share block.
VIDEO_AND_FUNDRAISER = (
    "async () => {\n"
    + RULES
    + """  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  // 32 px plus rounding.
  const MAX_GAP_PX = 32.5;
  await document.fonts.ready;
  const video = document.querySelector('main section.video');
  const fundraiser = document.querySelector('main section.fundraiser');
  if (!video || !fundraiser) return ['no video or no fundraiser'];
  const wrong = [], lines = rules();
  const gaps = [video, fundraiser].map(section => {
    const top = section.querySelector('h2').getBoundingClientRect().top;
    const above = lines.filter(y => y <= top + ROUNDING_PX);
    return above.length ? top - Math.max(...above) : Infinity;
  });
  if (Math.abs(gaps[0] - gaps[1]) > ROUNDING_PX || gaps[0] > MAX_GAP_PX) {
    wrong.push(`the video's heading is ${gaps[0].toFixed(1)} px under a rule, `
      + `the fundraiser's ${gaps[1].toFixed(1)} px`);
  }
  const button = video.querySelector('.button').getBoundingClientRect().width;
  const sheet = document.querySelector('main .spread-sheet .button');
  if (!sheet || !sheet.checkVisibility()) wrong.push('no "Podijeli"');
  else if (Math.abs(button - sheet.getBoundingClientRect().width) > 1) {
    const share = sheet.getBoundingClientRect().width.toFixed(0);
    wrong.push(`the video's button is ${button.toFixed(0)} px, "Podijeli" ${share} px`);
  }
  return wrong;
}"""
)

# The group text's steps: a lead line and a numbered list of at least two
# steps, in help text.
GROUP_STEPS = """async () => {
  const LABEL_CHARS = 30;
  // A numbered list of at least two steps.
  const MIN_STEPS = 2;
  await document.fonts.ready;
  const wrong = [];
  let seen = 0;
  for (const group of document.querySelectorAll('main .spread-group')) {
    if (!group.checkVisibility()) continue;
    seen++;
    const list = group.querySelector('ol');
    const lead = (group.querySelector('.spread-steps') || group).innerText.trim()
      .slice(0, LABEL_CHARS);
    if (!list || list.querySelectorAll('li').length < MIN_STEPS)
      wrong.push(`"${lead}" is one paragraph`);
    else if (getComputedStyle(list).fontSize !== '14px') {
      wrong.push(`the steps are ${getComputedStyle(list).fontSize}`);
    }
  }
  if (!seen) wrong.push('no group steps');
  return wrong;
}"""

# The vertical gap between each two parts of main that stand one under the
# other, at every depth: one of 0, 8, 16, 24, 32 and 48px. Left out: the
# inside of small components (a card, a button, a chip, a message, a form
# field, the map, a fact's row) and a block of words (its own text or inline
# words beside its blocks).
SPACING = """async () => {
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  await document.fonts.ready;
  const SCALE = [0, 8, 16, 24, 32, 48];
  const INSIDE = '.card, .button, .choices, .msg, .field, .checkbox-field, .map, '
    + '.leaflet-container, '
    + 'svg, label, summary, .gallery, .badges, .poster, .facts > div, .donation > div, select, '
    + '.spread-copy, .card-meta';
  const shown = el => el.checkVisibility() && el.getBoundingClientRect().height > 0;
  const name = el => el.tagName.toLowerCase()
    + (typeof el.className === 'string' && el.className.trim()
      ? '.' + el.className.trim().split(/\\s+/).join('.') : '');
  const wrong = [];
  const walk = el => {
    if (el.matches(INSIDE)) return;
    // A block with words of its own, or inline words beside its blocks, is
    // one block of text, not a stack of parts.
    if ([...el.childNodes].some(n => (n.nodeType === Node.TEXT_NODE && n.textContent.trim())
      || (n.nodeType === Node.ELEMENT_NODE && getComputedStyle(n).display.startsWith('inline')
        && n.innerText.trim()))) return;
    const parts = [...el.children].filter(k => {
      if (!shown(k)) return false;
      const s = getComputedStyle(k);
      if (s.position === 'absolute' || s.position === 'fixed' || s.float !== 'none') return false;
      return !s.display.startsWith('inline') && s.display !== 'contents';
    });
    for (let i = 1; i < parts.length; i++) {
      const a = parts[i - 1].getBoundingClientRect(), b = parts[i].getBoundingClientRect();
      if (b.top < a.bottom - ROUNDING_PX) continue;
      const gap = b.top - a.bottom;
      if (!SCALE.some(v => Math.abs(gap - v) <= ROUNDING_PX)) {
        wrong.push(`${name(el)}: ${name(parts[i - 1])} to ${name(parts[i])} ${gap.toFixed(1)} px`);
      }
    }
    parts.forEach(walk);
  };
  walk(document.querySelector('main'));
  return wrong;
}"""

# Every date ("prije 3 dana · 5. 12. u 21:57", with a message's author or a
# count before it) breaks only between its parts, never inside a part; no
# line starts or ends with a dot, and every dot that is not at a line's
# start shows. A dot is a "·" in the text or drawn before a part (::before)
# and hidden where an ancestor clips it.
DATE_BREAKS = """async () => {
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  const LABEL_CHARS = 60;
  // Tokens whose tops differ by this much stand on different lines.
  const NEW_LINE_PX = 6;
  await document.fonts.ready;
  const wrong = [];
  const blocks = [...new Set([...document.querySelectorAll('main time')]
    .map(t => t.closest('p, header, li, div')))].filter(b => b && b.checkVisibility());
  if (!blocks.length) return ['no date shown'];
  const clipLeft = el => {
    for (let a = el.parentElement; a; a = a.parentElement) {
      if (getComputedStyle(a).overflowX !== 'visible') return a.getBoundingClientRect().left;
    }
    return -Infinity;
  };
  for (const block of blocks) {
    const tokens = [];
    const what = NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT;
    const walker = document.createTreeWalker(block, what);
    for (let node = walker.currentNode; node; node = walker.nextNode()) {
      if (node.nodeType === 1) {
        const before = getComputedStyle(node, '::before').content;
        if (!before.includes('·') || !node.getClientRects().length) continue;
        const box = node.getBoundingClientRect();
        tokens.push({dot: true, top: box.top, shown: box.left >= clipLeft(node) - ROUNDING_PX,
          inTime: !!node.closest('time')});
        continue;
      }
      for (let i = 0; i < node.length; i++) {
        if (!node.data[i].trim()) continue;
        const range = document.createRange();
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const box = range.getBoundingClientRect();
        if (!box.width) continue;
        tokens.push({dot: node.data[i] === '·', top: box.top, shown: true,
          inTime: !!node.parentElement.closest('time')});
      }
    }
    const said = block.innerText.trim().replace(/\\s+/g, ' ').slice(0, LABEL_CHARS);
    let prev = -1;
    for (let i = 0; i < tokens.length; i++) {
      if (!tokens[i].shown) {
        // A hidden dot must stand at a line's start: the line breaks around it.
        const next = tokens.slice(i + 1).find(t => t.shown);
        if (prev >= 0 && next && next.top - tokens[prev].top < NEW_LINE_PX) {
          wrong.push(`a dot is missing in "${said}"`);
        }
        continue;
      }
      if (prev >= 0 && tokens[i].top - tokens[prev].top >= NEW_LINE_PX) {
        const a = tokens[prev], b = tokens[i];
        const between = tokens.slice(prev + 1, i).some(t => t.dot);
        if (a.dot) wrong.push(`a line ends with a dot in "${said}"`);
        else if (b.dot) wrong.push(`a line starts with a dot in "${said}"`);
        else if (a.inTime && b.inTime && !between) wrong.push(`"${said}" breaks inside a part`);
      }
      prev = i;
    }
  }
  return wrong;
}"""

# A help line under a button (or under the map's legend) stands 8px under it.
HELP_UNDER_BUTTONS = """async () => {
  const GAP_PX = 8;
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  const LABEL_CHARS = 40;
  await document.fonts.ready;
  const wrong = [];
  for (const help of document.querySelectorAll('main .help')) {
    if (!help.checkVisibility()) continue;
    let prev = help.previousElementSibling;
    while (prev && !prev.checkVisibility()) prev = prev.previousElementSibling;
    if (!prev) continue;
    const bottom = prev.getBoundingClientRect().bottom;
    const above = prev.matches('.button, .map-legend') ? prev
      : [...prev.querySelectorAll('.button')].find(
        b => b.checkVisibility() && Math.abs(b.getBoundingClientRect().bottom - bottom) < 1);
    if (!above) continue;
    const gap = help.getBoundingClientRect().top - above.getBoundingClientRect().bottom;
    if (Math.abs(gap - GAP_PX) > ROUNDING_PX) {
      const said = help.innerText.trim().slice(0, LABEL_CHARS);
      wrong.push(`"${said}" is ${gap.toFixed(1)} px under the button`);
    }
  }
  return wrong;
}"""

# "Kopiraj IBAN" stands on its own line, 8px under the number, at its left.
IBAN_BUTTON = """async () => {
  const GAP_PX = 8;
  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  await document.fonts.ready;
  const buttons = [...document.querySelectorAll('main .donation [data-copy]')]
    .filter(b => b.checkVisibility());
  if (!buttons.length) return ['no "Kopiraj IBAN"'];
  const wrong = [];
  for (const button of buttons) {
    const number = button.closest('dd').querySelector('.iban').getBoundingClientRect();
    const box = button.getBoundingClientRect();
    const gap = box.top - number.bottom, left = box.left - number.left;
    if (Math.abs(gap - GAP_PX) > ROUNDING_PX || Math.abs(left) > ROUNDING_PX) {
      wrong.push(`the button is ${gap.toFixed(1)} px under the number, `
        + `${left.toFixed(1)} px right`);
    }
  }
  return wrong;
}"""

# Every chip and badge in main is one height.
CHIP_HEIGHTS = """async () => {
  const SHOWN_LABELS = 4;
  await document.fonts.ready;
  const chips = [...document.querySelectorAll('main .chip, main .badge')]
    .filter(c => c.checkVisibility());
  if (!chips.length) return ['no chips'];
  const heights = {};
  for (const c of chips) {
    const h = c.getBoundingClientRect().height.toFixed(1);
    (heights[h] = heights[h] || []).push(c.innerText.trim());
  }
  const sizes = Object.keys(heights);
  if (sizes.length <= 1) return [];
  const shown = h => [...new Set(heights[h])].slice(0, SHOWN_LABELS).join(', ');
  return [sizes.map(h => `${h} px: ${shown(h)}`).join('; ')];
}"""

# Between the share block's last fold and what follows it (the video, the
# fundraiser, the manage page's actions) there is exactly one rule.
ONE_RULE_AFTER_SHARING = (
    "async () => {\n"
    + RULES
    + """  const ROUNDING_PX = 0.5;  // a box may be off by this much: rounding
  await document.fonts.ready;
  const block = [...document.querySelectorAll('main .spread')].find(b => b.checkVisibility());
  if (!block) return ['no share block'];
  let next = block.nextElementSibling;
  while (next && !next.checkVisibility()) next = next.nextElementSibling;
  if (!next) return [];
  const words = 'summary, p, a, button, h2, h3, li, label';
  const shown = el => el.checkVisibility() && el.getBoundingClientRect().height > 0;
  const start = Math.max(...[...block.querySelectorAll(words)].filter(shown)
    .map(el => el.getBoundingClientRect().bottom));
  const firsts = [...next.querySelectorAll(words)].filter(shown);
  const end = Math.min(...(next.matches(words) ? [next] : firsts)
    .map(el => el.getBoundingClientRect().top));
  const between = rules().filter(y => y > start - ROUNDING_PX && y < end + ROUNDING_PX);
  return between.length === 1 ? [] : [`${between.length} rules between the share block and `
    + `${next.tagName.toLowerCase()}.${[...next.classList].join('.')}`];
}"""
)

# Every ruled, bordered or tinted block of the page ends at the column's
# edge (the reading column's content box); buttons, chips, the app pills and
# the look-alike cards keep their own widths.
COLUMN_EDGES = """async () => {
  const MIN_WIDTH_PX = 100;
  await document.fonts.ready;
  const column = document.querySelector('main h1').closest('.wrap');
  const style = getComputedStyle(column);
  const edge = column.getBoundingClientRect().right - parseFloat(style.paddingRight);
  const painted = s => ['Top', 'Right', 'Bottom', 'Left'].some(side =>
      parseFloat(s[`border${side}Width`]) > 0 && s[`border${side}Style`] !== 'none'
      && !s[`border${side}Color`].endsWith(', 0)'))
    || !s.backgroundColor.endsWith(', 0)');
  const wrong = [];
  for (const el of column.querySelectorAll('*')) {
    if (!el.checkVisibility()) continue;
    if (el.closest('.button, .lookalikes, .badges, .spread-main')) continue;
    const s = getComputedStyle(el);
    if (s.display.startsWith('inline') || !painted(s)) continue;
    const box = el.getBoundingClientRect();
    if (box.width < MIN_WIDTH_PX) continue;
    if (Math.abs(box.right - edge) > 1) {
      const name = el.tagName.toLowerCase() + [...el.classList].map(c => '.' + c).join('');
      wrong.push(`${name} ends at ${box.right.toFixed(0)}, the column at ${edge.toFixed(0)}`);
    }
  }
  return [...new Set(wrong)];
}"""

# Every "e-mail" the server wrapped (core/no_break.py) stands on one line and
# keeps the space before it, in a flex link or button too.
EMAIL_WORDS = r"""async () => {
  // Characters whose tops differ by this much stand on different lines.
  const NEW_LINE_PX = 6;
  // A space is wider than this; two letters with no space between are closer.
  const SPACE_PX = 2;
  await document.fonts.ready;
  const box = (node, i) => { const range = document.createRange();
    range.setStart(node, i); range.setEnd(node, i + 1); return range.getBoundingClientRect(); };
  const words = [...document.querySelectorAll('body .no-break')]
    .filter(w => w.parentElement.checkVisibility() && w.firstChild);
  if (document.documentElement.lang === 'hr' && !words.length) return ['no e-mail shown'];
  const wrong = [];
  for (const word of words) {
    const text = word.firstChild;
    const first = box(text, 0), last = box(text, text.length - 1);
    const said = word.parentElement.textContent.trim().replace(/\s+/g, ' ');
    if (!first.width) continue;
    if (last.top - first.top >= NEW_LINE_PX) wrong.push(`"${said}" breaks inside "e-mail"`);
    const before = word.previousSibling;
    if (!before || before.nodeType !== Node.TEXT_NODE || !/\S\s+$/.test(before.data)) continue;
    const end = before.data.trimEnd().length - 1;
    const letter = box(before, end);
    if (Math.abs(letter.top - first.top) < NEW_LINE_PX && first.left - letter.right < SPACE_PX) {
      wrong.push(`"${said}" lost the space before "e-mail"`);
    }
  }
  return wrong;
}"""

CHECKS = {
    "no date breaks inside itself": (DATE_BREAKS, None),
    "no e-mail breaks at its hyphen or loses its space": (EMAIL_WORDS, None),
    "a help line stands 8 px under its button": (HELP_UNDER_BUTTONS, None),
    "Kopiraj IBAN stands 8 px under the number": (IBAN_BUTTON, None),
    "every chip is one height": (CHIP_HEIGHTS, None),
    "every ruled block ends at the column's edge": (COLUMN_EDGES, None),
    "one rule stands between the share block and what follows": (ONE_RULE_AFTER_SHARING, None),
    "the link under the title is an action on its own line": (LINK_UNDER_TITLE, None),
    "the language switch is reached 21 px from its middle": (
        TAP_TARGETS,
        {"the language switch": "header .language-switch"},
    ),
    "every summary is 16 px": (SUMMARIES, None),
    "the app pills are 16 px with 12 px beside each label": (APP_PILL_TYPE, None),
    "the format pills are choice chips": (FORMAT_CHIPS, None),
    "every copy row has its icon": (COPY_ICONS, None),
    "the share buttons and the actions end at one edge": (
        RIGHT_EDGES,
        {
            "Podijeli": "main .spread-sheet .button",
            "the app pills": "main .spread-main",
            "the actions": "main .actions .button",
        },
    ),
    "the filters and the buttons end at one edge": (
        RIGHT_EDGES,
        {
            "the kinds": "main .place-filters .choices-type label",
            "the other filters": "main .place-filters .choices:not(.choices-type) label",
            "the buttons": "main .place-actions .button",
        },
    ),
    "every form label is 500": (FORM_LABELS, None),
    "Ili objavi oglas has 24 px above it and 8 px below it": (NOT_FOUND_GAPS, None),
    "the video and the fundraiser are set apart alike": (VIDEO_AND_FUNDRAISER, None),
    "the group steps are a lead line and a list": (GROUP_STEPS, None),
    "every gap between the parts of the page is on the spacing scale": (SPACING, None),
}
