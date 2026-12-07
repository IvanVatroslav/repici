/* Map of reports from the GeoJSON endpoint (public, snapped locations only).
   Each place is a round dot in its type's colour with the type's letter in it
   (from the template, as the legend), because the three colours are about
   equally dark and cannot be told apart by colour alone.
   With the keyboard: Enter on a dot opens its popup and moves the focus to
   the popup's link; Escape closes it and gives the focus back to the dot. */
(function () {
  "use strict";
  var el = document.getElementById("reports-map");
  if (!el || !window.siteMap) return;
  // A dot's tap target, with the drawn dot (site.css --map-dot) inside it.
  var DOT_TAP = 44;
  // The popup's tip stands this far above the dot's centre, on its ring.
  var POPUP_ABOVE = 12;
  var POPUP_MIN_WIDTH = 200;
  var POPUP_MAX_WIDTH = 240;
  // Fitting the dots never zooms in past a few streets.
  var FIT_MAX_ZOOM = 15;
  // The dots, not the city: room around them so none sits under a control.
  var FIT_MARGIN = 48;
  var made = siteMap(el);
  var map = made.map.setView(made.config.center, made.config.zoom);
  var letters = { lost: el.dataset.letterLost, found: el.dataset.letterFound, spotted: el.dataset.letterSpotted };
  var openFrom = null;
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function dot(type) {
    var known = letters[type] ? type : "spotted";
    return L.divIcon({
      className: "map-dot map-dot-" + known,
      html: "<span>" + esc(letters[known]) + "</span>",
      iconSize: [DOT_TAP, DOT_TAP],
      iconAnchor: [DOT_TAP / 2, DOT_TAP / 2],
      popupAnchor: [0, -POPUP_ABOVE]
    });
  }
  function popupOpened(event) {
    openFrom = event.target;
    var link = event.popup.getElement().querySelector("a.map-popup");
    if (link) link.focus({ preventScroll: true });
  }
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || !openFrom) return;
    var marker = openFrom;
    openFrom = null;
    marker.closePopup();
    marker.getElement().focus();
  });
  map.on("popupclose", function () { openFrom = null; });
  fetch(el.dataset.geojson, { headers: { Accept: "application/json" } })
    .then(function (r) {
      if (!r.ok) throw new Error("map data answered " + r.status);
      return r.json();
    })
    .then(function (data) {
      if (!data.features.length) { document.getElementById("map-empty").hidden = false; return; }
      var layer = L.geoJSON(data, {
        pointToLayer: function (f, latlng) {
          return L.marker(latlng, { icon: dot(f.properties.type), title: f.properties.headline, riseOnHover: true });
        },
        onEachFeature: function (f, l) {
          var p = f.properties;
          var html = '<a class="map-popup" href="' + esc(p.url) + '">';
          if (p.thumb) html += '<img src="' + esc(p.thumb) + '" alt="">';
          html += '<span class="map-popup-text"><strong>' + esc(p.headline) + "</strong>";
          if (p.name) html += "<br>" + esc(p.name);
          if (p.area) html += '<br><span class="map-popup-area">' + esc(p.area) + "</span>";
          html += "</span></a>";
          l.bindPopup(html, { maxWidth: POPUP_MAX_WIDTH, minWidth: POPUP_MIN_WIDTH });
          l.on("popupopen", popupOpened);
        }
      }).addTo(map);
      map.fitBounds(layer.getBounds(), { maxZoom: FIT_MAX_ZOOM, padding: [FIT_MARGIN, FIT_MARGIN] });
    })
    .catch(function () { document.getElementById("map-empty").hidden = false; });
})();
