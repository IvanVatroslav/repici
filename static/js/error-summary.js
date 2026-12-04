/* After a failed submit, move focus to the list of errors at the top of the
   form, so a screen reader reads it and a phone shows it first. */
(function () {
  "use strict";
  var box = document.querySelector("[data-error-summary]");
  if (box) box.focus();
})();
