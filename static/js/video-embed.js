/* The video on the report page: click to load.

   The page itself never contacts the video's site: the button is an ordinary
   link to the video there. Only when the visitor presses it does this script
   put the provider's player in the page (these players set trackers, so they
   wait for a choice). Without JavaScript the link simply opens the video on
   the provider's site. */
(function () {
  "use strict";
  var links = document.querySelectorAll("a[data-video-embed]");
  Array.prototype.forEach.call(links, function (link) {
    link.addEventListener("click", function (event) {
      var src = link.getAttribute("data-video-embed");
      if (!src || src.indexOf("https://") !== 0) return;
      event.preventDefault();
      var frame = document.createElement("iframe");
      frame.src = src;
      frame.title = link.textContent;
      // The site's own policy sends no referrer to other sites; YouTube's
      // player refuses to play without one (error 153), so the player gets
      // this site's origin, never the report's address.
      frame.referrerPolicy = "strict-origin-when-cross-origin";
      frame.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      frame.allowFullscreen = true;
      frame.setAttribute("loading", "eager");
      link.parentNode.replaceChild(frame, link);
    });
  });
})();
