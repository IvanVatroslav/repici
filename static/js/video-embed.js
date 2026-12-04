/* The video on the report page: click to load.

   The page itself never contacts the video's site: the button is an ordinary
   link to the video there. Only when the visitor presses it does this script
   put the provider's player in the page (these players set trackers, so they
   wait for a choice). Without JavaScript, or with a modifier key or another
   mouse button, the link simply opens the video on the provider's site. */
(function () {
  "use strict";
  var INSTAGRAM = "https://www.instagram.com";
  // Instagram's embed page says how tall it wants to be; trust only sane values.
  var MIN_HEIGHT = 200;
  var MAX_HEIGHT = 1400;

  // Instagram's embed page posts JSON strings such as
  // {"type":"MEASURE","details":{"height":628}} to its parent. Only messages
  // from that origin AND from this very frame may change its height.
  function followInstagramHeight(frame) {
    window.addEventListener("message", function (event) {
      if (event.origin !== INSTAGRAM || event.source !== frame.contentWindow) return;
      var data = event.data;
      if (typeof data === "string") {
        try { data = JSON.parse(data); } catch (e) { return; }
      }
      if (!data || typeof data !== "object" || data.type !== "MEASURE") return;
      var height = Number(data.details && data.details.height);
      if (!isFinite(height) || height <= 0) return;
      height = Math.round(Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, height)));
      frame.style.aspectRatio = "auto";
      frame.style.height = height + "px";
    });
  }

  var links = document.querySelectorAll("a[data-video-embed]");
  Array.prototype.forEach.call(links, function (link) {
    link.addEventListener("click", function (event) {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) {
        return;
      }
      var src = link.getAttribute("data-video-embed");
      if (!src || src.indexOf("https://") !== 0) return;
      event.preventDefault();
      var frame = document.createElement("iframe");
      // Names the content ("Video: Instagram"), not the button's words.
      frame.title = link.getAttribute("data-video-title") || link.textContent;
      // The site's own policy sends no referrer to other sites; YouTube's
      // player refuses to play without one (error 153), so the player gets
      // this site's origin, never the report's address.
      frame.referrerPolicy = "strict-origin-when-cross-origin";
      frame.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      frame.allowFullscreen = true;
      // No allow-top-navigation: the player can never move this page away.
      var sandbox = link.getAttribute("data-video-sandbox");
      if (sandbox) frame.setAttribute("sandbox", sandbox);
      frame.setAttribute("loading", "eager");
      if (src.indexOf(INSTAGRAM + "/") === 0) followInstagramHeight(frame);
      frame.src = src;
      link.parentNode.replaceChild(frame, link);
      // The focused link is gone: keep the keyboard where the video is.
      frame.focus();
    });
  });
})();
