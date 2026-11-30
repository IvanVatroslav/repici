/* Small map on the report page: a circle around the approximate place. */
(function () {
  "use strict";
  var el = document.getElementById("detail-map");
  if (!el || !window.L) return;
  var cfg = JSON.parse(document.getElementById("map-config").textContent);
  var lat = parseFloat(el.dataset.lat), lng = parseFloat(el.dataset.lng);
  var radius = parseFloat(el.dataset.radius) || 150;
  var map = L.map(el, { scrollWheelZoom: false }).setView([lat, lng], 15);
  L.tileLayer(cfg.tileUrl, { maxZoom: cfg.maxZoom, attribution: cfg.attribution }).addTo(map);
  L.circle([lat, lng], { radius: radius, color: "#b4361f", fillOpacity: 0.15 }).addTo(map);
})();
