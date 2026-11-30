/* "Near" filter: fill the hidden lat/lng from geolocation or a map tap. */
(function () {
  "use strict";
  var form = document.getElementById("filters");
  if (!form) return;
  var lat = form.querySelector('input[name="lat"]');
  var lng = form.querySelector('input[name="lng"]');
  var km = form.querySelector('select[name="km"]');
  var status = document.getElementById("near-status");
  function choose(a, b) {
    lat.value = Math.round(a * 1e5) / 1e5;
    lng.value = Math.round(b * 1e5) / 1e5;
    if (km && !km.value) km.value = "2";
  }
  var btn = document.getElementById("near-me");
  if (btn) {
    if (!navigator.geolocation) btn.hidden = true;
    btn.addEventListener("click", function () {
      navigator.geolocation.getCurrentPosition(function (pos) {
        choose(pos.coords.latitude, pos.coords.longitude);
        form.submit();
      }, function () {
        if (status && status.dataset.errorText) status.textContent = status.dataset.errorText;
      }, { timeout: 10000 });
    });
  }
  var el = document.getElementById("near-map");
  if (!el || !window.L) return;
  var cfg = JSON.parse(document.getElementById("map-config").textContent);
  var map = null, marker = null;
  function init() {
    if (map) return;
    var start = lat.value ? [parseFloat(lat.value), parseFloat(lng.value)] : cfg.center;
    map = L.map(el, { scrollWheelZoom: false }).setView(start, lat.value ? 14 : cfg.zoom);
    L.tileLayer(cfg.tileUrl, { maxZoom: cfg.maxZoom, attribution: cfg.attribution }).addTo(map);
    if (lat.value) marker = L.marker(start).addTo(map);
    map.on("click", function (e) {
      choose(e.latlng.lat, e.latlng.lng);
      if (marker) marker.setLatLng(e.latlng); else marker = L.marker(e.latlng).addTo(map);
    });
  }
  var details = el.closest("details");
  if (details) {
    if (details.open) init();
    details.addEventListener("toggle", function () { if (details.open) { init(); map.invalidateSize(); } });
  } else { init(); }
})();
