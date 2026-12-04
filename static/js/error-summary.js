/* After a failed submit, move focus to the list of errors at the top of the
   form, so a screen reader reads it and a phone shows it first. Each error
   is a link to its field; following one puts the focus in the field (a bare
   "#id" link only scrolls), opening "add more details" first if the field
   is folded away. */
(function () {
  "use strict";
  var box = document.querySelector("[data-error-summary]");
  if (!box) return;
  box.focus();
  box.addEventListener("click", function (event) {
    var link = event.target.closest("a[href^='#']");
    if (!link) return;
    var target = document.getElementById(link.getAttribute("href").slice(1));
    if (!target) return;
    event.preventDefault();
    var folded = target.closest("details");
    if (folded) folded.open = true;
    target.scrollIntoView({ block: "center" });
    target.focus({ preventScroll: true });
  });
})();
