/* "Copy" buttons: the IBAN, the report's link and the text for Facebook
   groups. Hidden in the markup (the button, or its list item marked
   data-copy-item) and shown only where the browser can copy; without
   JavaScript the text next to them is ordinary selectable text. The result
   is said in the button and, for screen readers, in one polite live region. */
(function () {
  "use strict";
  // The link and the text select themselves when focused, ready to copy by hand.
  Array.prototype.forEach.call(document.querySelectorAll("[data-select-on-focus]"), function (field) {
    field.addEventListener("focus", function () { field.select(); });
  });
  if (!navigator.clipboard || !navigator.clipboard.writeText) return;
  var live = document.createElement("p");
  live.className = "visually-hidden";
  live.setAttribute("aria-live", "polite");
  document.body.appendChild(live);
  var buttons = document.querySelectorAll("button[data-copy]");
  Array.prototype.forEach.call(buttons, function (button) {
    var label = button.textContent;
    var item = button.closest("[data-copy-item]");
    button.hidden = false;
    if (item) item.hidden = false;
    function say(text, keep) {
      button.textContent = text;
      live.textContent = text;
      setTimeout(function () { button.textContent = label; live.textContent = ""; }, keep);
    }
    button.addEventListener("click", function () {
      navigator.clipboard.writeText(button.getAttribute("data-copy")).then(
        function () { say(button.getAttribute("data-copied") || label, 2000); },
        function () { say(button.getAttribute("data-failed") || label, 6000); }
      );
    });
  });
})();
