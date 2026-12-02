/* Alert sign-up form: choosing dogs moves the distance to the dog default
   (2 km), choosing cats only moves it back (500 m), until the person picks a
   distance themselves. Without JavaScript the distance is simply chosen by
   hand. */
(function () {
  "use strict";
  var form = document.getElementById("alert-form");
  if (!form) return;
  var radius = document.getElementById("id_radius");
  if (!radius) return;
  var chosenByHand = form.dataset.bound === "1";
  var settingDefault = false;
  radius.addEventListener("change", function () {
    if (!settingDefault) chosenByHand = true;
  });
  form.querySelectorAll('input[name="species"]').forEach(function (input) {
    input.addEventListener("change", function () {
      if (chosenByHand || !input.checked) return;
      radius.value = input.value === "cats" ? form.dataset.radiusCats : form.dataset.radiusDogs;
      settingDefault = true;
      radius.dispatchEvent(new Event("change"));
      settingDefault = false;
    });
  });
})();
