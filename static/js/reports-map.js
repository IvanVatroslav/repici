/* Map of reports from the GeoJSON endpoint (public, snapped locations only). */
(function () {
  "use strict";
  var el = document.getElementById("reports-map");
  if (!el || !window.L) return;
  var cfg = JSON.parse(document.getElementById("map-config").textContent);
  var map = L.map(el).setView(cfg.center, cfg.zoom);
  L.tileLayer(cfg.tileUrl, { maxZoom: cfg.maxZoom, attribution: cfg.attribution }).addTo(map);
  var colours = { lost: "#b3321f", found: "#1f6b45", spotted: "#7a5200" };
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  fetch(el.dataset.geojson, { headers: { Accept: "application/json" } })
    .then(function (r) { return r.json(); })
    .then(function (data) {
      if (!data.features.length) { document.getElementById("map-empty").hidden = false; return; }
      var layer = L.geoJSON(data, {
        pointToLayer: function (f, latlng) {
          return L.circleMarker(latlng, {
            radius: 9, weight: 2, color: "#fff",
            fillColor: colours[f.properties.type] || "#5b2aa5", fillOpacity: 0.9
          });
        },
        onEachFeature: function (f, l) {
          var p = f.properties;
          var html = '<a href="' + esc(p.url) + '">';
          if (p.thumb) html += '<img src="' + esc(p.thumb) + '" alt="" width="160">';
          html += "<br><strong>" + esc(p.typeLabel) + " · " + esc(p.speciesLabel) + "</strong>";
          if (p.name) html += "<br>" + esc(p.name);
          if (p.area) html += "<br>" + esc(p.area);
          html += "</a>";
          l.bindPopup(html);
        }
      }).addTo(map);
      map.fitBounds(layer.getBounds(), { maxZoom: 15, padding: [20, 20] });
    })
    .catch(function () { document.getElementById("map-empty").hidden = false; });
})();
