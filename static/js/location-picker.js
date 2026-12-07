/* Map pin picker for the report and alert forms. Writes into the lat/lng
   inputs, which stay usable by hand when JavaScript or the map is
   unavailable. With data-radius-input on the map element (the alert form) it
   also draws the chosen distance as a circle around the pin. */
(function () {
  "use strict";
  var el = document.getElementById("picker-map");
  if (!el || !window.siteMap) return;
  var made = siteMap(el, { scrollWheelZoom: false });
  var cfg = made.config;
  var latInput = document.getElementById("id_lat");
  var lngInput = document.getElementById("id_lng");
  var note = document.getElementById("exif-note");
  var map = made.map.setView(cfg.center, cfg.zoom);
  var pinIcon = siteMap.pinIcon();
  // A tap at city zoom lands somewhere within a few hundred metres, while the
  // site promises about 150 m: the first tap zooms in to street level so the
  // person can check the pin and move it.
  var STREET_ZOOM = 16;
  // A position from the phone or a photo is closer than a tap: one step in.
  var POSITION_ZOOM = STREET_ZOOM + 1;
  // The lat/lng fields keep six decimals of a degree, about 10 cm.
  var COORDINATE_DECIMALS = 6;
  // The alert's distance circle: a light fill, so the streets show through it.
  var DISTANCE_FILL = 0.15;
  // Room between the circle and the map's edge, in pixels.
  var CIRCLE_MARGIN = 16;
  // Asking for the position gives up after this long and says so.
  var POSITION_TIMEOUT_MS = 10000;
  var hint = document.getElementById("picker-hint");
  var marker = null;
  var pinnedByHand = false;
  var radiusInput = el.dataset.radiusInput ? document.getElementById(el.dataset.radiusInput) : null;
  var circle = null;

  function drawCircle() {
    if (!radiusInput || !marker) return;
    var metres = Number(radiusInput.value);
    if (!isFinite(metres)) return;
    if (!circle) {
      circle = L.circle(marker.getLatLng(), Object.assign(
        { radius: metres, interactive: false }, siteMap.areaStyle(DISTANCE_FILL)
      )).addTo(map);
    } else {
      circle.setLatLng(marker.getLatLng());
      circle.setRadius(metres);
    }
    map.fitBounds(circle.getBounds(), { padding: [CIRCLE_MARGIN, CIRCLE_MARGIN] });
  }
  if (radiusInput) radiusInput.addEventListener("change", drawCircle);

  function setPin(lat, lng, zoom) {
    lat = Number(lat.toFixed(COORDINATE_DECIMALS));
    lng = Number(lng.toFixed(COORDINATE_DECIMALS));
    latInput.value = lat;
    lngInput.value = lng;
    if (!marker) {
      marker = L.marker([lat, lng], { draggable: true, keyboard: true, icon: pinIcon, title: el.dataset.pinLabel || "" }).addTo(map);
      marker.on("dragend", function () {
        var p = marker.getLatLng();
        pinnedByHand = true;
        setPin(p.lat, p.lng);
      });
    } else {
      marker.setLatLng([lat, lng]);
    }
    if (radiusInput) drawCircle();
    else if (zoom) map.setView([lat, lng], zoom);
  }

  var initialLat = parseFloat(latInput.value), initialLng = parseFloat(lngInput.value);
  if (isFinite(initialLat) && isFinite(initialLng)) {
    setPin(initialLat, initialLng, STREET_ZOOM);
    pinnedByHand = true;
  }

  map.on("click", function (e) {
    pinnedByHand = true;
    setPin(e.latlng.lat, e.latlng.lng, map.getZoom() < STREET_ZOOM ? POSITION_ZOOM : null);
    if (hint) hint.hidden = false;
  });

  function fromInputs() {
    var lat = parseFloat(latInput.value), lng = parseFloat(lngInput.value);
    if (isFinite(lat) && isFinite(lng)) { pinnedByHand = true; setPin(lat, lng, STREET_ZOOM); }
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
        setPin(pos.coords.latitude, pos.coords.longitude, POSITION_ZOOM);
      }, function () {
        locate.disabled = false;
        if (note) { note.hidden = false; note.textContent = locate.dataset.errorText || ""; }
      }, { enableHighAccuracy: true, timeout: POSITION_TIMEOUT_MS });
    });
  }

  // Photos with GPS prefill the pin, unless the user already placed it.
  window.addEventListener("photos:gps", function (e) {
    if (pinnedByHand) return;
    setPin(e.detail.lat, e.detail.lng, POSITION_ZOOM);
    if (note) { note.hidden = false; note.textContent = note.dataset.text; }
  });
})();
