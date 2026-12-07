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
  // How long the button says what happened: a failure stays longer, as the
  // person has to copy by hand.
  var COPIED_FOR_MS = 2000;
  var FAILED_FOR_MS = 6000;
  var live = document.createElement("p");
  live.className = "visually-hidden";
  live.setAttribute("aria-live", "polite");
  document.body.appendChild(live);
  var buttons = document.querySelectorAll("button[data-copy]");
  Array.prototype.forEach.call(buttons, function (button) {
    // The visible words: the button itself, or its <span> when it has an icon.
    var words = button.querySelector("span") || button;
    var label = words.textContent;
    var item = button.closest("[data-copy-item]");
    // A block marked data-copy-block hides its read-only copies of the same
    // text while the buttons work (site.css), and shows them again if one fails.
    var block = button.closest("[data-copy-block]");
    button.hidden = false;
    if (item) item.hidden = false;
    if (block) block.classList.add("can-copy");
    function say(text, keep) {
      words.textContent = text;
      live.textContent = text;
      setTimeout(function () { words.textContent = label; live.textContent = ""; }, keep);
    }
    button.addEventListener("click", function () {
      navigator.clipboard.writeText(button.getAttribute("data-copy")).then(
        function () { say(button.getAttribute("data-copied") || label, COPIED_FOR_MS); },
        function () {
          if (block) block.classList.remove("can-copy");
          say(button.getAttribute("data-failed") || label, FAILED_FOR_MS);
        }
      );
    });
  });
})();
