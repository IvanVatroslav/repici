/* The nearest vets, on /hitno/ and in the first-aid tile (places/_nearest.html).

   Where the visitor's position lives: in the variable "here" of this script,
   for as long as the page is open. It is never put in an address, a request,
   a cookie, localStorage or sessionStorage, or the page itself; the request
   for the vets is the same for everyone (the map data, places:geojson), and
   the distances are worked out here. Closing or reloading the page forgets
   it. "Upute" is Google's directions to the place only, never from here.

   The browser asks for the position only when the button is pressed, or at
   once on /hitno/ (data-auto) if the visitor allowed it before. Refused, out
   of time or impossible: the counties, which work without a position. Without
   fetch or geolocation the script does nothing and the page is as without
   JavaScript. Distances are in a straight line, never by road.

   Order (docs/DECISIONS.md, "Hitno"): the nearest places that are open by our
   data and at most NEAR_OPEN_KM away first, at most three; then the nearest
   others, closed ones last among each group shown at once (the first few,
   then each "Show more"), so a closed place next door is never pushed behind
   one far away. With no open place that near the list is plain distance
   order, and on /hitno/ the nearest place known open anywhere is shown once,
   after the first five, under its own heading; the tile leaves it to
   "More vets".

   On /hitno/ the "open and closed as of" line stands right after this block
   (places/emergency.html), and the script puts the lavender tile after it,
   before the counties; without the script the counties come first, as the
   block is empty.

   In the first-aid tile a place is compact: its name, the distance and
   "Call"; a line that is the same for every place shown (how it is known,
   "hours not confirmed") is said once under the list. The full rows are
   on /hitno/. The register's credit ends the page wherever it stands. */
(function () {
  "use strict";
  var blocks = document.querySelectorAll("[data-nearest]");
  if (!blocks.length || !window.fetch || !navigator.geolocation) return;

  var EARTH_KM = 6371;
  var RADIANS_PER_DEGREE = Math.PI / 180;
  // GeoJSON gives a point as [longitude, latitude].
  var GEOJSON_LNG = 0;
  var GEOJSON_LAT = 1;
  // Distances under this many km show one decimal, longer ones none.
  var DECIMAL_BELOW_KM = 10;
  var MOST_OPEN = 3;
  // An open place farther than this is never first. 30 km is a guess, not a
  // measure of how far someone in a hurry can go (docs/DECISIONS.md, "Hitno").
  var NEAR_OPEN_KM = 30;
  // A list older than this is fetched again when the page is looked at again.
  var STALE_MS = 15 * 60 * 1000;
  // Asking for the position gives up after this long and says so; a
  // position up to a minute old is still good for the nearest vet.
  var POSITION_TIMEOUT_MS = 8000;
  var POSITION_MAX_AGE_MS = 60 * 1000;
  var POSITION = { enableHighAccuracy: false, timeout: POSITION_TIMEOUT_MS, maximumAge: POSITION_MAX_AGE_MS };
  var language = document.documentElement.lang || "hr";

  function km(a, b) {
    var rad = RADIANS_PER_DEGREE;
    var dLat = (b.lat - a.lat) * rad;
    var dLng = (b.lng - a.lng) * rad;
    var h = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLng / 2) * Math.sin(dLng / 2);
    return 2 * EARTH_KM * Math.asin(Math.sqrt(h));
  }

  function distanceText(template, value) {
    var digits = value < DECIMAL_BELOW_KM ? 1 : 0;
    var shown = value.toLocaleString(language, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    return template.replace("%(km)s", shown);
  }

  function element(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function closedLast(a, b) {
    return (a.state === "closed") - (b.state === "closed") || a.km - b.km;
  }

  function isNearOpen(p) {
    return p.state === "open" && p.km <= NEAR_OPEN_KM;
  }

  // The nearest open places within NEAR_OPEN_KM first (at most MOST_OPEN),
  // then the rest by distance, cut into the groups shown at once (sizes: the
  // first, then "step" each), closed places last inside each group. With no
  // open place that near: plain distance order, and "far" is the nearest
  // place known open anywhere, kept out of the rest so it is shown once.
  function ordered(places, first, step) {
    var byDistance = places.slice().sort(function (a, b) { return a.km - b.km; });
    var open = byDistance.filter(isNearOpen).slice(0, MOST_OPEN);
    if (!open.length) {
      var far = byDistance.filter(function (p) { return p.state === "open"; })[0] || null;
      return { open: [], far: far, rest: byDistance.filter(function (p) { return p !== far; }) };
    }
    var others = byDistance.filter(function (p) { return open.indexOf(p) < 0; });
    var rest = [];
    for (var at = 0, size = first; at < others.length; at += size, size = step) {
      rest = rest.concat(others.slice(at, at + size).sort(closedLast));
    }
    return { open: open, far: null, rest: rest };
  }

  function Nearest(block) {
    this.block = block;
    this.data = block.dataset;
    this.find = block.querySelector(".nearest-find");
    this.results = block.querySelector(".nearest-results");
    this.credit = block.querySelector(".nearest-credit") || document.querySelector(".nearest-credit");
    this.tile = block.dataset.oneTitle === undefined;
    // On /hitno/ the "open and closed as of" line stands right after the block.
    this.snapshotLine = this.tile ? null : document.querySelector(".nearest-snapshot");
    // How many places the block shows first, from the server (data-limit).
    this.limit = Number(this.data.limit);
    if (!Number.isInteger(this.limit)) throw new Error("[data-nearest] has no data-limit");
    this.here = null;
    this.places = null;
    this.fetchedAt = 0;
    this.busy = false;
  }

  Nearest.prototype.start = function () {
    var self = this;
    if (!this.tile) reorderPage();
    this.block.querySelector(".nearest-start").hidden = false;
    var help = this.block.querySelector(".nearest-help");
    if (help) help.hidden = false;
    this.find.addEventListener("click", function (event) {
      event.preventDefault();
      self.locate(true);
    });
    if (this.data.auto !== undefined && navigator.permissions) {
      navigator.permissions.query({ name: "geolocation" }).then(function (status) {
        // Allowed before: located at once, and the focus stays where it is.
        if (status.state === "granted") self.locate(false);
        else if (status.state === "denied") self.show(".nearest-denied");
      }, function () { /* No answer: the button stays, as without the permissions API. */ });
    }
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible" && self.here && Date.now() - self.fetchedAt > STALE_MS) {
        self.load().then(function () { self.render(false); }, function () { /* The shown list stays. */ });
      }
    });
  };

  // With the script the nearest block is the page's first part: the tile
  // moves from after the counties to before them.
  function reorderPage() {
    var counties = document.getElementById("zupanije");
    var tile = document.querySelector(".call-first");
    if (counties && tile) counties.parentNode.insertBefore(tile, counties);
  }

  // One sentence instead of the button: refused, or the list did not load.
  // After a press the focus goes to it, so the reader goes on from there.
  Nearest.prototype.show = function (selector, moveFocus) {
    this.busy = false;
    this.block.querySelector(".nearest-start").hidden = true;
    var said = this.block.querySelector(selector);
    said.hidden = false;
    if (moveFocus) said.focus();
  };

  Nearest.prototype.load = function () {
    var self = this;
    return fetch(this.data.geojson, { headers: { Accept: "application/json" }, credentials: "omit" })
      .then(function (response) {
        if (!response.ok) throw new Error("the vets' data answered " + response.status);
        return response.json();
      })
      .then(function (data) {
        self.snapshot = data.snapshotLine;
        self.places = data.features.map(function (f) {
          var p = f.properties;
          p.lat = f.geometry.coordinates[GEOJSON_LAT];
          p.lng = f.geometry.coordinates[GEOJSON_LNG];
          return p;
        });
        self.fetchedAt = Date.now();
      });
  };

  Nearest.prototype.locate = function (moveFocus) {
    if (this.busy) return;
    var self = this;
    this.busy = true;
    this.label = this.find.textContent;
    this.find.textContent = this.data.waiting;
    this.find.setAttribute("aria-disabled", "true");
    if (this.find.tagName === "BUTTON") this.find.disabled = true;
    var loaded = this.load();
    // Refused before the list arrived: its failure needs no answer then.
    loaded.catch(function () {});
    navigator.geolocation.getCurrentPosition(function (position) {
      self.here = { lat: position.coords.latitude, lng: position.coords.longitude };
      loaded.then(function () { self.render(moveFocus); }, function () { self.show(".nearest-failed", moveFocus); });
    }, function () {
      self.show(".nearest-denied", moveFocus);
    }, POSITION);
  };

  function callButton(d, p, isFirst) {
    var call = element("a", "button" + (isFirst ? " button-primary" : ""), d.call.replace("%(number)s", p.phone));
    call.href = p.phoneHref;
    return call;
  }

  // The tile's place: the name, the distance, "Call", and the lines that are
  // not the same for every place shown ("shared").
  Nearest.prototype.compact = function (p, isFirst, shared) {
    var d = this.data;
    var li = element("li", "place place-compact place-" + p.state);
    li.appendChild(element("h3", "place-name", p.name));
    li.appendChild(element("p", "place-distance", distanceText(d.distance, p.km)));
    if (!shared.stateLine) li.appendChild(element("p", "place-state", p.stateLine));
    if (!shared.knownLine) li.appendChild(element("p", "place-checked", p.knownLine));
    if (p.phoneHref) {
      var actions = element("p", "place-actions place-actions-compact");
      actions.appendChild(callButton(d, p, isFirst));
      li.appendChild(actions);
    }
    return li;
  };

  Nearest.prototype.card = function (p, isFirst) {
    var d = this.data;
    var li = element("li", "place place-" + p.state);
    li.appendChild(element("h3", "place-name", p.name));
    li.appendChild(element("p", "place-distance", distanceText(d.distance, p.km)));
    // Vets only here: the kind chip would say nothing.
    if (p.roundTheClock) {
      var chips = element("p", "place-chips");
      chips.appendChild(element("span", "chip chip-round", d.round));
      li.appendChild(chips);
    }
    li.appendChild(element("p", "place-state", p.stateLine));
    li.appendChild(element("p", "place-address", p.address));
    if (p.hoursNote) li.appendChild(element("p", "place-note", p.hoursNote));
    if (p.note) li.appendChild(element("p", "place-note", p.note));
    var actions = element("p", "place-actions" + (p.phoneHref ? "" : " place-actions-no-call"));
    if (p.phoneHref) actions.appendChild(callButton(d, p, isFirst));
    var directions = element("a", "button", d.directions);
    directions.href = p.directions;
    directions.rel = "noopener";
    actions.appendChild(directions);
    li.appendChild(actions);
    var known = element("p", "place-checked", p.knownLine);
    if (p.website) {
      known.appendChild(document.createTextNode(" · "));
      var site = element("a", "", d.website);
      site.href = p.website;
      site.rel = "noopener nofollow";
      known.appendChild(site);
    }
    li.appendChild(known);
    return li;
  };

  // A titled list of places. "items" collects the rest's places in order,
  // for the focus after "Show more".
  Nearest.prototype.list = function (title, places, firstIsFilled, items) {
    var self = this;
    var part = element("div", "nearest-list");
    part.appendChild(element("h2", "nearest-title", title));
    var ul = element("ul", "places");
    places.forEach(function (p, i) {
      var li = self.card(p, firstIsFilled && i === 0);
      ul.appendChild(li);
      if (items) items.push(li);
    });
    part.appendChild(ul);
    return part;
  };

  // The value every place shares for this field, or "" when they differ.
  function sharedLine(places, field) {
    var first = places.length ? places[0][field] : "";
    return places.every(function (p) { return p[field] === first; }) ? first : "";
  }

  // The tile's list: compact places, then the lines they all share.
  Nearest.prototype.compactList = function (places) {
    var self = this;
    var shared = { stateLine: sharedLine(places, "stateLine"), knownLine: sharedLine(places, "knownLine") };
    var part = element("div", "nearest-list");
    var ul = element("ul", "places");
    places.forEach(function (p, i) { ul.appendChild(self.compact(p, i === 0, shared)); });
    part.appendChild(ul);
    if (shared.stateLine) part.appendChild(element("p", "place-state nearest-shared", shared.stateLine));
    if (shared.knownLine) part.appendChild(element("p", "place-checked nearest-shared", shared.knownLine));
    return part;
  };

  Nearest.prototype.render = function (moveFocus) {
    var self = this;
    var here = this.here;
    this.places.forEach(function (p) { p.km = km(here, p); });
    var near = this.places.filter(isNearOpen).length;
    var first = this.limit - Math.min(near, MOST_OPEN);
    var order = ordered(this.places, first, parseInt(this.data.moreStep || first, 10));
    this.results.textContent = "";
    // Said only when a place shown is known open or closed (as on the server).
    var snapshot = this.snapshotLine || element("p", "places-snapshot");
    snapshot.textContent = this.snapshot;
    if (!this.snapshotLine) this.results.appendChild(snapshot);
    var shown = [];
    var items = [];
    if (this.tile) {
      // No block for a far open place here: plain distance order, "More vets" leads to it.
      var all = order.far ? order.rest.concat([order.far]).sort(function (a, b) { return a.km - b.km; }) : order.open.concat(order.rest);
      shown = all.slice(0, this.limit);
      this.results.appendChild(this.compactList(shown));
    } else {
      var restCount = this.restShown || first;
      // "Show more" never hides a single place, as on the county lists.
      if (order.rest.length === restCount + 1) restCount += 1;
      var rest = order.rest.slice(0, restCount);
      if (order.open.length) {
        this.results.appendChild(this.list(this.data.openTitle, order.open, true));
        if (rest.length) this.results.appendChild(this.list(this.data.othersTitle, rest, false, items));
      } else if (order.far) {
        // The nearest open place, too far to be first: once, after the first five.
        this.results.appendChild(this.list(this.data.oneTitle, rest.slice(0, first), true, items));
        this.results.appendChild(this.list(this.data.openTitle, [order.far], false));
        if (rest.length > first) {
          this.results.appendChild(this.list(this.data.othersTitle, rest.slice(first), false, items));
        }
      } else {
        this.results.appendChild(this.list(this.data.oneTitle, rest, true, items));
      }
      shown = order.open.concat(rest, order.far ? [order.far] : []);
      if (order.rest.length > rest.length) {
        var more = element("button", "button nearest-more", this.data.more);
        more.type = "button";
        more.addEventListener("click", function () {
          self.firstNew = rest.length;
          self.restShown = rest.length + parseInt(self.data.moreStep, 10);
          self.render(true);
        });
        var line = element("p", "places-more");
        line.appendChild(more);
        this.results.appendChild(line);
      }
    }
    snapshot.hidden = !shown.some(function (p) { return p.state !== "unknown"; });
    if (this.credit) this.credit.hidden = !shown.some(function (p) { return p.usesRegister; });
    var all = this.block.querySelector(".nearest-all");
    if (all) all.hidden = false;
    this.busy = false;
    this.block.querySelector(".nearest-start").hidden = true;
    if (!moveFocus) return;
    // The focus goes to the results, or after "Show more" to the first new place.
    var newName = this.firstNew && items[this.firstNew];
    var target = newName ? newName.querySelector(".place-name") : this.results;
    if (newName) target.tabIndex = -1;
    target.focus();
    this.firstNew = 0;
  };

  Array.prototype.forEach.call(blocks, function (block) { new Nearest(block).start(); });
})();
