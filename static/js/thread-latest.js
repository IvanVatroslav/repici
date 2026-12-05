/* The conversation page opens at the newest message (#latest), the one the
   reader came for, unless the address asks to go elsewhere or the page
   first asks to confirm the address (no data-open-at-latest then). */
(function () {
  "use strict";
  if (window.location.hash) return;
  var thread = document.querySelector("[data-open-at-latest]");
  var latest = thread && document.getElementById("latest");
  if (latest) latest.scrollIntoView({ block: "start" });
})();
