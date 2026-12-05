"""Measuring the public pages in a browser: what overflows the screen, which
pill wraps or spills, where things sit (layout.feature).

Phone widths are measured in a browser that behaves like a phone (a touch
screen, a mobile viewport, two device pixels per CSS pixel); 768 px and
wider in a desk browser. The header and the footer are left out: their own
sweep is in languages.feature, and another part of the site owns them.
"""

from contextlib import contextmanager

from .connections import SHARED_ADDRESS, header
from .scenario import report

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
def screen(browser, width: int, height: int, language: str, storage_state=None, script=None):
    """A page in a fresh browser of this size: a phone below 768 px.
    ``storage_state``: a person's cookies (their own pages); ``script``: run
    before the page's own (a phone's share sheet)."""
    small = phone(width)
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=small,
        has_touch=small,
        device_scale_factor=2 if small else 1,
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


def report_path(context) -> str:
    """The path of the scenario's report, without the site's address."""
    return report(context).url.removeprefix(context.base_url)


def address(base_url: str, page_name: str, language: str, report_path: str = "") -> str:
    manage_path = report_path + "vlasnik/"
    path = PAGES[page_name].replace("{report}", report_path).replace("{manage}", manage_path)
    return base_url + LANGUAGES[language][0] + path


def open_page(page, url: str) -> None:
    response = page.goto(url, wait_until="load")
    assert response is not None and response.status == 200, (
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
        "the vets page": "/veterinari/",
        "the emergency page": "/hitno/",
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
    if (Math.abs(after.width - before.width) > .5 || Math.abs(after.height - before.height) > .5
        || Math.abs(after.left - before.left) > .5) {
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
  await document.fonts.ready;
  const wrong = [];
  for (const el of document.querySelectorAll('main .status-band, main .notice, main .message')) {
    if (!el.checkVisibility()) continue;
    const s = getComputedStyle(el);
    const name = `${el.className} "${(el.innerText || '').trim().slice(0, 30)}"`;
    if (s.backgroundColor !== 'rgb(255, 255, 255)') {
      wrong.push(`${name} is filled ${s.backgroundColor}`);
    }
    const sides = [s.borderTopWidth, s.borderRightWidth, s.borderBottomWidth].map(parseFloat);
    if (sides.some(w => w !== 1) || parseFloat(s.borderLeftWidth) !== 4) {
      wrong.push(`${name} has borders ${sides.join('/')} and a ${s.borderLeftWidth} left rule`);
    }
  }
  for (const tile of document.querySelectorAll('main .next-step')) {
    if (!tile.checkVisibility()) continue;
    const head = tile.querySelector('.next-title');
    if (!head) {
      wrong.push(`a tile has no heading: "${tile.innerText.trim().slice(0, 30)}"`);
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
      const row = rows.find(row => Math.abs(row[0].top - t.top) < 4);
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
  await document.fonts.ready;
  const missed = [];
  for (const [name, selector] of Object.entries(selectors)) {
    const el = [...document.querySelectorAll(selector)].find(e => e.checkVisibility());
    if (!el) { missed.push(`${name} is not shown`); continue; }
    el.scrollIntoView({block: 'center'});
    const b = el.getBoundingClientRect();
    const x = b.left + b.width / 2, y = b.top + b.height / 2;
    for (const [dx, dy] of [[0, -21], [0, 21], [-21, 0], [21, 0]]) {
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
