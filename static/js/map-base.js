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
})();
