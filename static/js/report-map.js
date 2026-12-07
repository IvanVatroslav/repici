/* Small map on the report page: a circle around the approximate place. */
(function () {
  "use strict";
  var el = document.getElementById("detail-map");
  if (!el || !window.siteMap) return;
  // The circle and the streets around it fit the small map.
  var AREA_ZOOM = 15;
  var AREA_FILL = 0.2;
  var lat = parseFloat(el.dataset.lat), lng = parseFloat(el.dataset.lng);
  // The public pin's grid size in metres (reports/public.py), from the template.
  var radius = parseFloat(el.dataset.radius);
  if (!isFinite(radius)) throw new Error("#detail-map has no data-radius");
  var map = siteMap(el, { scrollWheelZoom: false }).map.setView([lat, lng], AREA_ZOOM);
  L.circle([lat, lng], Object.assign({ radius: radius }, siteMap.areaStyle(AREA_FILL))).addTo(map);
})();
