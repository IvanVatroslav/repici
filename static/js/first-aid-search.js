/* The first-aid search refreshes its results as you type. It asks for the
   same address the form would open (/prva-pomoc/?q=...), takes that page's
   #aid-results and puts it in place of this page's, updates the address and
   says the count in the polite #aid-status. Without JavaScript, or if a
   request fails, the form's button does the same by opening the page. */
(function () {
  "use strict";
  var form = document.getElementById("aid-search");
  var input = document.getElementById("aid-q");
  var results = document.getElementById("aid-results");
  var status = document.getElementById("aid-status");
  if (!form || !input || !results || !status || !window.fetch) return;
  var WAIT_MS = 250;
  var timer = null;
  var pending = null;

  function addressFor(text) {
    var trimmed = text.trim();
    return form.action + (trimmed ? "?q=" + encodeURIComponent(trimmed) : "");
  }

  function refresh() {
    var address = addressFor(input.value);
    if (pending) pending.abort();
    pending = new AbortController();
    fetch(address, { signal: pending.signal, headers: { Accept: "text/html" } })
      .then(function (response) {
        if (!response.ok) throw new Error("first-aid search answered " + response.status);
        return response.text();
      })
      .then(function (html) {
        var page = new DOMParser().parseFromString(html, "text/html");
        var fresh = page.getElementById("aid-results");
        if (!fresh) throw new Error("first-aid search page without #aid-results");
        results.innerHTML = fresh.innerHTML;
        history.replaceState(null, "", address);
        var found = results.querySelector("[data-status]");
        status.textContent = found ? found.getAttribute("data-status") : "";
      })
      .catch(function (error) {
        // An aborted request was replaced by a newer one; anything else
        // leaves the page as it was, and the button still works.
        if (error.name !== "AbortError") console.error(error);
      });
  }

  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(refresh, WAIT_MS);
  });
})();
