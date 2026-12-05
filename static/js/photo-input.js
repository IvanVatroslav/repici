/* Photo previews, a client-side count check and EXIF GPS prefill.
   The server validates everything again. */
(function () {
  "use strict";
  var input = document.querySelector('input[type="file"][name="photos"]');
  if (!input) return;
  var previews = document.getElementById("photo-previews");
  var count = document.getElementById("photo-count");
  var max = parseInt(input.dataset.max || "6", 10);
  // The edit page's "Učitaj fotografije": shown only once there is something to upload.
  var upload = input.form && input.form.querySelector("[data-shown-after-choice]");
  if (upload) upload.hidden = true;

  input.addEventListener("change", function () {
    var files = Array.prototype.slice.call(input.files || []);
    if (upload) upload.hidden = files.length === 0;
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
})();
