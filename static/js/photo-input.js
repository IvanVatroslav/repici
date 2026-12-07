/* Photo previews, a client-side count check and EXIF GPS prefill, for a
   report's photos and a message's photo (data-photo-input, which names its
   count and previews in data-count and data-previews). The server
   validates everything again. */
(function () {
  "use strict";

  function watch(input) {
    var previews = document.getElementById(input.dataset.previews || "photo-previews");
    var count = document.getElementById(input.dataset.count || "photo-count");
    // The server's limit, from the template (data-max); it validates again.
    var max = Number(input.dataset.max);
    if (!Number.isInteger(max)) throw new Error("photo input #" + input.id + " has no data-max");

    input.addEventListener("change", function () {
      var files = Array.prototype.slice.call(input.files || []);
      previews.innerHTML = "";
      if (files.length > max) {
        count.textContent = count.dataset.tooMany.replace("{n}", max);
        input.setCustomValidity(count.textContent);
      } else {
        count.textContent = files.length ? count.dataset.selected.replace("{n}", files.length) : "";
        input.setCustomValidity("");
      }
      files.slice(0, max).forEach(function (file) {
        if (!/^image\//.test(file.type)) return;
        var img = document.createElement("img");
        img.alt = "";
        img.src = URL.createObjectURL(file);
        img.onload = function () { URL.revokeObjectURL(img.src); };
        // Most browsers cannot show HEIC; drop the broken preview, the upload still works.
        img.onerror = function () { URL.revokeObjectURL(img.src); img.remove(); };
        previews.appendChild(img);
      });
      if (window.readExifGps) {
        (function next(i) {
          if (i >= files.length) return;
          window.readExifGps(files[i]).then(function (gps) {
            if (gps) {
              window.dispatchEvent(new CustomEvent("photos:gps", { detail: gps }));
            } else {
              next(i + 1);
            }
          });
        })(0);
      }
    });
  }

  var inputs = document.querySelectorAll('input[type="file"][name="photos"], input[type="file"][data-photo-input]');
  Array.prototype.forEach.call(inputs, watch);
})();
