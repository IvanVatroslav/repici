/* The type chips above the list and the map: a tap shows the result at once.
   The "Show" button stays for browsers without JavaScript and for the other
   filters, which are often set together. */
(function () {
  "use strict";
  var form = document.getElementById("filters");
  if (!form || !form.requestSubmit) return;
  form.addEventListener("change", function (event) {
    if (event.target.name === "type") form.requestSubmit();
  });
})();
