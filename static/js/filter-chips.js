/* The type chips above the list and the map: a tap shows the result at once.
   The "Apply" button, under the folded filters, is for browsers without
   JavaScript and for the other filters, which are often set together.
   With the keyboard the arrow keys only move between the chips (a page that
   reloaded on every arrow would lose the focus, WCAG 3.2.2); Space or Enter
   shows the result. The browser fires "click" for an arrow key too, so the
   arrow keys are told apart by their keydown. After a chip reloaded the
   page, the focus goes back to the chosen chip. The attribute
   data-submit-on-type names the chips' field ("type" when empty), so the
   food guide's animal chips work the same way. */
(function () {
  "use strict";
  var form = document.querySelector("form[data-submit-on-type]");
  if (!form || !form.requestSubmit) return;
  var field = form.getAttribute("data-submit-on-type") || "type";
  var ARROWS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"];
  var FOCUS_KEY = "filter-chip-focus";
  var arrowed = false;
  function show() {
    sessionStorage.setItem(FOCUS_KEY, "1");
    form.requestSubmit();
  }
  form.addEventListener("keydown", function (event) {
    if (event.target.name !== field) return;
    if (ARROWS.indexOf(event.key) !== -1) { arrowed = true; return; }
    if (event.key === "Enter" || (event.key === " " && event.target.checked)) {
      event.preventDefault();
      show();
    }
  });
  form.addEventListener("pointerdown", function () { arrowed = false; });
  form.addEventListener("change", function (event) {
    if (event.target.name !== field) return;
    if (arrowed) { arrowed = false; return; }
    show();
  });
  if (sessionStorage.getItem(FOCUS_KEY)) {
    sessionStorage.removeItem(FOCUS_KEY);
    var chosen = form.querySelector('input[name="' + field + '"]:checked');
    if (chosen) chosen.focus();
  }
})();
