/* Map pin picker for the report forms. Writes into the lat/lng inputs,
   which stay usable by hand when JavaScript or the map is unavailable. */
(function () {
  "use strict";
  var el = document.getElementById("picker-map");
  if (!el || !window.L) return;
  var cfg = JSON.parse(document.getElementById("map-config").textContent);
  var latInput = document.getElementById("id_lat");
  var lngInput = document.getElementById("id_lng");
  var note = document.getElementById("exif-note");
  var map = L.map(el, { scrollWheelZoom: false }).setView(cfg.center, cfg.zoom);
  L.tileLayer(cfg.tileUrl, { maxZoom: cfg.maxZoom, attribution: cfg.attribution }).addTo(map);
  var marker = null;
  var pinnedByHand = false;

  function setPin(lat, lng, zoom) {
    lat = Math.round(lat * 1e6) / 1e6;
    lng = Math.round(lng * 1e6) / 1e6;
    latInput.value = lat;
    lngInput.value = lng;
    if (!marker) {
      marker = L.marker([lat, lng], { draggable: true, keyboard: true }).addTo(map);
      marker.on("dragend", function () {
        var p = marker.getLatLng();
        pinnedByHand = true;
        setPin(p.lat, p.lng);
      });
    } else {
      marker.setLatLng([lat, lng]);
    }
    if (zoom) map.setView([lat, lng], zoom);
  }

  var initialLat = parseFloat(latInput.value), initialLng = parseFloat(lngInput.value);
  if (isFinite(initialLat) && isFinite(initialLng)) {
    setPin(initialLat, initialLng, 16);
    pinnedByHand = true;
  }

  map.on("click", function (e) { pinnedByHand = true; setPin(e.latlng.lat, e.latlng.lng); });

  function fromInputs() {
    var lat = parseFloat(latInput.value), lng = parseFloat(lngInput.value);
    if (isFinite(lat) && isFinite(lng)) { pinnedByHand = true; setPin(lat, lng, 16); }
  }
  latInput.addEventListener("change", fromInputs);
  lngInput.addEventListener("change", fromInputs);

  var locate = document.getElementById("use-my-location");
  if (locate) {
    if (!navigator.geolocation) { locate.hidden = true; }
    locate.addEventListener("click", function () {
      locate.disabled = true;
      navigator.geolocation.getCurrentPosition(function (pos) {
        locate.disabled = false;
        pinnedByHand = true;
        setPin(pos.coords.latitude, pos.coords.longitude, 17);
      }, function () {
        locate.disabled = false;
        if (note) { note.hidden = false; note.textContent = locate.dataset.errorText || ""; }
      }, { enableHighAccuracy: true, timeout: 10000 });
    });
  }

  // Photos with GPS prefill the pin, unless the user already placed it.
  window.addEventListener("photos:gps", function (e) {
    if (pinnedByHand) return;
    setPin(e.detail.lat, e.detail.lng, 17);
    if (note) { note.hidden = false; note.textContent = note.dataset.text; }
  });
})();
