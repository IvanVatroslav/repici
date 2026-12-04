/* Map of vets and shelters from the GeoJSON endpoint. The places are squares,
   so they are never taken for the round places of the reports map: filled
   when open now, outlined when closed or not confirmed (css/site.css). */
(function () {
  "use strict";
  var block = document.getElementById("places-map-block");
  var el = document.getElementById("places-map");
  if (!block || !el || !window.L) return;
  block.hidden = false;
  document.getElementById("places-map-missing").hidden = true;
  var cfg = JSON.parse(document.getElementById("map-config").textContent);
  var map = L.map(el).setView(cfg.center, cfg.zoom);
  L.tileLayer(cfg.tileUrl, { maxZoom: cfg.maxZoom, attribution: cfg.attribution }).addTo(map);
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function pin(isOpen) {
    return L.divIcon({
      className: "place-pin " + (isOpen ? "place-pin-open" : "place-pin-other"),
      iconSize: [22, 22]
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
          return L.marker(latlng, { icon: pin(f.properties.state === "open"), title: f.properties.name });
        },
        onEachFeature: function (f, l) { l.bindPopup(popup(f.properties)); }
      }).addTo(map);
      map.fitBounds(layer.getBounds(), { maxZoom: 15, padding: [30, 30] });
    })
    .catch(function () { document.getElementById("map-empty").hidden = false; });
})();
