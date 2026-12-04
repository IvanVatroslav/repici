/* Map pin picker for the report and alert forms. Writes into the lat/lng
   inputs, which stay usable by hand when JavaScript or the map is
   unavailable. With data-radius-input on the map element (the alert form) it
   also draws the chosen distance as a circle around the pin. */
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
  // Our own pin (static/img/pin.svg through the .picker-pin class), its tip
  // on the place. Leaflet's default icon guesses its image path from its
  // stylesheet, which fails with hashed static file names.
  var pinIcon = L.divIcon({ className: "picker-pin", iconSize: [32, 40], iconAnchor: [16, 40] });
  // A tap at city zoom lands somewhere within a few hundred metres, while the
  // site promises about 150 m: the first tap zooms in to street level so the
  // person can check the pin and move it.
  var STREET_ZOOM = 16;
  var hint = document.getElementById("picker-hint");
  var marker = null;
  var pinnedByHand = false;
  var radiusInput = el.dataset.radiusInput ? document.getElementById(el.dataset.radiusInput) : null;
  var circle = null;

  function drawCircle() {
    if (!radiusInput || !marker) return;
    var metres = parseInt(radiusInput.value, 10);
    if (!isFinite(metres)) return;
    if (!circle) {
      circle = L.circle(marker.getLatLng(), {
        radius: metres, color: "#5b2aa5", weight: 2, fillColor: "#5b2aa5", fillOpacity: 0.15, interactive: false
      }).addTo(map);
    } else {
      circle.setLatLng(marker.getLatLng());
      circle.setRadius(metres);
    }
    map.fitBounds(circle.getBounds(), { padding: [16, 16] });
  }
  if (radiusInput) radiusInput.addEventListener("change", drawCircle);

  function setPin(lat, lng, zoom) {
    lat = Math.round(lat * 1e6) / 1e6;
    lng = Math.round(lng * 1e6) / 1e6;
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
    setPin(initialLat, initialLng, 16);
    pinnedByHand = true;
  }

  map.on("click", function (e) {
    pinnedByHand = true;
    setPin(e.latlng.lat, e.latlng.lng, map.getZoom() < STREET_ZOOM ? STREET_ZOOM + 1 : null);
    if (hint) hint.hidden = false;
  });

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
