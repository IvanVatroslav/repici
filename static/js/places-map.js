/* Map of vets and shelters from the GeoJSON endpoint. The places are squares,
   so they are never taken for the round places of the reports map: filled
   when open now, outlined when closed or not confirmed (css/site.css). */
(function () {
  "use strict";
  var block = document.getElementById("places-map-block");
  var el = document.getElementById("places-map");
  if (!block || !el || !window.siteMap) return;
  block.hidden = false;
  document.getElementById("places-map-missing").hidden = true;
  // A place's square, large enough to tap (site.css .place-pin).
  var PIN_SIZE = 32;
  // Fitting the places never zooms in past a few streets.
  var FIT_MAX_ZOOM = 15;
  // Room between the outer places and the map's edge, in pixels.
  var FIT_MARGIN = 30;
  // Open places drawn above the others, which often overlap them at the first zoom.
  var OPEN_ABOVE = 10000;
  var made = siteMap(el);
  var map = made.map.setView(made.config.center, made.config.zoom);
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function pin(isOpen) {
    return L.divIcon({
      className: "place-pin " + (isOpen ? "place-pin-open" : "place-pin-other"),
      iconSize: [PIN_SIZE, PIN_SIZE]
    });
  }
  function popup(p) {
    var html = "<strong>" + esc(p.name) + "</strong><br>" + esc(p.stateLine) + "<br>" + esc(p.address) + "<br>";
    if (p.phoneHref) html += '<a href="' + esc(p.phoneHref) + '">' + esc(el.dataset.callLabel) + " " + esc(p.phone) + "</a> · ";
    html += '<a href="' + esc(p.directions) + '" rel="noopener">' + esc(el.dataset.directionsLabel) + "</a>";
    return html;
  }
  fetch(el.dataset.geojson, { headers: { Accept: "application/json" } })
    .then(function (r) {
      if (!r.ok) throw new Error("map data answered " + r.status);
      return r.json();
    })
    .then(function (data) {
      if (!data.features.length) { document.getElementById("map-empty").hidden = false; return; }
      var layer = L.geoJSON(data, {
        pointToLayer: function (f, latlng) {
          var open = f.properties.state === "open";
          return L.marker(latlng, { icon: pin(open), title: f.properties.name, zIndexOffset: open ? OPEN_ABOVE : 0 });
        },
        onEachFeature: function (f, l) { l.bindPopup(popup(f.properties)); }
      }).addTo(map);
      map.fitBounds(layer.getBounds(), { maxZoom: FIT_MAX_ZOOM, padding: [FIT_MARGIN, FIT_MARGIN] });
    })
    .catch(function () { document.getElementById("map-empty").hidden = false; });
})();
