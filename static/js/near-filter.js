/* "Near" filter: fill the hidden lat/lng from geolocation or a map tap. */
(function () {
  "use strict";
  var form = document.getElementById("filters");
  if (!form) return;
  var lat = form.querySelector('input[name="lat"]');
  var lng = form.querySelector('input[name="lng"]');
  var km = form.querySelector('select[name="km"]');
  var status = document.getElementById("near-status");
  // The address keeps five decimals of a degree, about a metre: enough for
  // a "near" search, and the address stays short.
  var COORDINATE_DECIMALS = 5;
  // The distance a "near me" search starts with, in km (one of the select's options).
  var START_KM = "2";
  // A chosen place opens a few streets around it.
  var CHOSEN_ZOOM = 14;
  // Asking for the position gives up after this long and says so. The
  // button works without the map, so this is not siteMap's.
  var POSITION_TIMEOUT_MS = 10000;
  function choose(a, b) {
    lat.value = Number(a.toFixed(COORDINATE_DECIMALS));
    lng.value = Number(b.toFixed(COORDINATE_DECIMALS));
    if (km && !km.value) km.value = START_KM;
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
      }, { timeout: POSITION_TIMEOUT_MS });
    });
  }
  var el = document.getElementById("near-map");
  if (!el || !window.siteMap) return;
  var map = null, marker = null;
  // The posting form's pin (site.css .picker-pin), not Leaflet's blue one. It
  // only shows the chosen place: the map itself is what takes taps.
  var pinIcon = siteMap.pinIcon();
  function pin(at) {
    if (marker) marker.setLatLng(at);
    else marker = L.marker(at, { icon: pinIcon, interactive: false, keyboard: false }).addTo(map);
  }
  function init() {
    if (map) return;
    var made = siteMap(el, { scrollWheelZoom: false });
    var start = lat.value ? [parseFloat(lat.value), parseFloat(lng.value)] : made.config.center;
    map = made.map.setView(start, lat.value ? CHOSEN_ZOOM : made.config.zoom);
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
