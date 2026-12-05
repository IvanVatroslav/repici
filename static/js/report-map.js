/* Small map on the report page: a circle around the approximate place. */
(function () {
  "use strict";
  var el = document.getElementById("detail-map");
  if (!el || !window.siteMap) return;
  var lat = parseFloat(el.dataset.lat), lng = parseFloat(el.dataset.lng);
  var radius = parseFloat(el.dataset.radius) || 150;
  var map = siteMap(el, { scrollWheelZoom: false }).map.setView([lat, lng], 15);
  L.circle([lat, lng], { radius: radius, color: "#5b2aa5", weight: 2, fillColor: "#5b2aa5", fillOpacity: 0.2 }).addTo(map);
})();
