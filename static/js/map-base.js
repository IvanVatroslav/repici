/* What every map on the site shares (adapters/maps.py gives the settings in
   #map-config): the tiles with their required OpenStreetMap credit but
   without Leaflet's own link and flag in front of it, and Leaflet's zoom and
   close buttons in the visitor's language instead of English. Each page's
   own script calls siteMap() instead of L.map(). */
(function () {
  "use strict";
  if (!window.L) return;
  window.siteMap = function (el, options) {
    var cfg = JSON.parse(document.getElementById("map-config").textContent);
    var map = L.map(el, Object.assign({}, options, { zoomControl: false }));
    L.control.zoom({ zoomInTitle: cfg.labels.zoomIn, zoomOutTitle: cfg.labels.zoomOut }).addTo(map);
    map.attributionControl.setPrefix(false);
    // The site's own policy sends no referrer to other sites; OpenStreetMap's
    // tile policy requires one and may block traffic without it. Only the
    // site's origin goes, never the page's path (it can hold a report's id).
    L.tileLayer(cfg.tileUrl, {
      maxZoom: cfg.maxZoom,
      attribution: cfg.attribution,
      referrerPolicy: "strict-origin-when-cross-origin",
    }).addTo(map);
    map.on("popupopen", function (event) {
      var close = event.popup.getElement().querySelector(".leaflet-popup-close-button");
      if (!close) return;
      close.setAttribute("aria-label", cfg.labels.close);
      close.title = cfg.labels.close;
    });
    return { map: map, config: cfg };
  };
  // Our own pin (static/img/pin.svg through site.css .picker-pin), its tip on
  // the place. Leaflet's default icon guesses its image path from its
  // stylesheet, which fails with hashed static file names.
  var PIN_WIDTH = 32;
  var PIN_HEIGHT = 40;
  window.siteMap.pinIcon = function () {
    return L.divIcon({ className: "picker-pin", iconSize: [PIN_WIDTH, PIN_HEIGHT], iconAnchor: [PIN_WIDTH / 2, PIN_HEIGHT] });
  };
  // An area drawn on a map (a report's approximate place, an alert's
  // distance): Leaflet takes a colour, not a class, so the line and the fill
  // read the site's violet (site.css --accent) from the stylesheet.
  var AREA_LINE_WIDTH = 2;
  window.siteMap.areaStyle = function (fillOpacity) {
    var accent = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();
    if (!accent) throw new Error("site.css --accent is not set");
    return { color: accent, weight: AREA_LINE_WIDTH, fillColor: accent, fillOpacity: fillOpacity };
  };
})();
