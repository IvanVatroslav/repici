/* The poster's "Print" button, wired here rather than in an inline handler
   so the page works under a strict Content-Security-Policy. Hidden in the
   markup and shown only when this script runs. */
(function () {
  "use strict";
  var button = document.querySelector("button[data-print]");
  if (!button) return;
  button.hidden = false;
  button.addEventListener("click", function () { window.print(); });
})();
