/* Forms marked data-submit-once: once sent, the button that sent them is
   disabled and says "Šaljem..." (data-sending), so nobody taps it again
   while photos upload. Coming back with the Back button gives the button
   back as it was. Without JavaScript the form simply works as before. */
(function () {
  "use strict";
  var forms = document.querySelectorAll("form[data-submit-once]");
  if (!forms.length) return;
  var sent = [];
  forms.forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var button = event.submitter || form.querySelector("button[type=submit]");
      if (!button) return;
      sent.push({ button: button, text: button.textContent });
      // Disabled after this event: the form data is already being sent.
      setTimeout(function () {
        button.disabled = true;
        button.textContent = form.dataset.sending;
      }, 0);
    });
  });
  window.addEventListener("pageshow", function (event) {
    if (!event.persisted) return;
    sent.forEach(function (item) {
      item.button.disabled = false;
      item.button.textContent = item.text;
    });
    sent = [];
  });
})();
