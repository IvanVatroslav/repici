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
  if (!el || !window.siteMap) return;
  var map = null, marker = null;
  // The posting form's pin (site.css .picker-pin), not Leaflet's blue one. It
  // only shows the chosen place: the map itself is what takes taps.
  var pinIcon = L.divIcon({ className: "picker-pin", iconSize: [32, 40], iconAnchor: [16, 40] });
  function pin(at) {
    if (marker) marker.setLatLng(at);
    else marker = L.marker(at, { icon: pinIcon, interactive: false, keyboard: false }).addTo(map);
  }
  function init() {
    if (map) return;
    var made = siteMap(el, { scrollWheelZoom: false });
    var start = lat.value ? [parseFloat(lat.value), parseFloat(lng.value)] : made.config.center;
    map = made.map.setView(start, lat.value ? 14 : made.config.zoom);
    if (lat.value) pin(start);
    map.on("click", function (e) {
      choose(e.latlng.lat, e.latlng.lng);
      pin(e.latlng);
    });
  }
  var details = el.closest("details");
  if (details) {
    if (details.open) init();
    details.addEventListener("toggle", function () { if (details.open) { init(); map.invalidateSize(); } });
  } else { init(); }
})();
