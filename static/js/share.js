/* Sharing a report (reports/_share.html and the image page), in layers.
   Without this script the page still offers the app links, the image pages
   and the ready texts as selectable fields. This script adds only what the
   browser can do, tested on the feature, never on the browser's name:

   1. the share sheet with the picture, text and link (canShare with files);
   2. the share sheet with the text and link (share without files);
   4. copy buttons (clipboard.writeText) that say what they did;
   5. when copying is refused, the text's field is shown, focused and selected.

   The picture is fetched from the site before the tap (the tap's permission
   to open the share sheet runs out while waiting for a download). A
   cancelled share sheet (AbortError) changes nothing; any other failure
   switches the picture off and the next press shares the text and link. */
(function () {
  "use strict";
  var hasShare = typeof navigator.share === "function";
  var hasClipboard = !!(navigator.clipboard && navigator.clipboard.writeText);
  var COPIED_FOR = 2000;
  var VIBER_WAIT = 1500;

  var live = document.createElement("p");
  live.className = "visually-hidden";
  live.setAttribute("aria-live", "polite");
  document.body.appendChild(live);

  function canShareFiles(file) {
    if (!hasShare || typeof navigator.canShare !== "function" || file === null) return false;
    try { return navigator.canShare({ files: [file] }); } catch (error) { return false; }
  }

  function canShareText(text, url) {
    if (!hasShare) return false;
    if (typeof navigator.canShare !== "function") return true;
    try { return navigator.canShare({ text: text, url: url }); } catch (error) { return false; }
  }

  function isCancel(error) {
    return !!error && error.name === "AbortError";
  }

  /* A picture of this site fetched once into a File; null until it is ready
     or when it could not be fetched. */
  function Picture(url, name) {
    this.url = url;
    this.name = name;
    this.file = null;
    this.started = false;
    this.waiting = [];
  }
  Picture.prototype.load = function (then) {
    var picture = this;
    if (then) picture.waiting.push(then);
    if (picture.started) {
      if (picture.done) picture.flush();
      return;
    }
    picture.started = true;
    fetch(picture.url, { credentials: "same-origin" }).then(function (response) {
      if (!response.ok) throw new Error("The picture answered " + response.status);
      return response.blob();
    }).then(function (blob) {
      picture.file = new File([blob], picture.name, { type: "image/jpeg" });
    }).catch(function (error) {
      // Layer 2 (text and link) takes over; say why for whoever debugs it.
      console.warn("Share picture not loaded: " + error);
    }).then(function () {
      picture.done = true;
      picture.flush();
    });
  };
  // Run ``then`` once the picture is fetched (or failed), without starting the fetch.
  Picture.prototype.whenLoaded = function (then) {
    this.waiting.push(then);
    if (this.done) this.flush();
  };
  Picture.prototype.flush = function () {
    var waiting = this.waiting;
    this.waiting = [];
    for (var i = 0; i < waiting.length; i++) waiting[i](this.file);
  };

  function loadWhenSeen(element, picture) {
    if (!("IntersectionObserver" in window)) { picture.load(); return; }
    var observer = new IntersectionObserver(function (entries) {
      for (var i = 0; i < entries.length; i++) {
        if (entries[i].isIntersecting) { observer.disconnect(); picture.load(); return; }
      }
    });
    observer.observe(element);
  }

  // --- Layers 4 and 5: copy, or a selected field to copy by hand --------------

  function selectAll(field) {
    field.select();
    field.setSelectionRange(0, field.value.length);
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-share-select]"), function (field) {
    field.addEventListener("focus", function () { selectAll(field); });
    field.addEventListener("click", function () { selectAll(field); });
  });

  function showField(field) {
    var box = field.closest("[data-share-field]");
    var details = field.closest("details");
    if (details) details.open = true;
    box.classList.add("is-shown");
    box.querySelector("[data-share-failed-note]").hidden = false;
    field.focus();
    selectAll(field);
    field.scrollIntoView({ block: "center" });
  }

  function say(button, text) {
    var words = button.querySelector("span") || button;
    var label = words.textContent;
    words.textContent = text;
    live.textContent = text;
    setTimeout(function () { words.textContent = label; live.textContent = ""; }, COPIED_FOR);
  }

  if (hasClipboard) {
    Array.prototype.forEach.call(document.querySelectorAll("[data-share-copy]"), function (button) {
      var field = document.getElementById(button.getAttribute("data-share-copy"));
      var block = button.closest("[data-share]");
      button.hidden = false;
      if (block) block.classList.add("can-copy");
      button.addEventListener("click", function () {
        navigator.clipboard.writeText(field.value).then(
          function () { say(button, button.getAttribute("data-copied")); },
          function () { showField(field); }
        );
      });
    });
  }

  // --- Layers 1 and 2: the phone's share sheet ---------------------------------

  function shareStory(block, instagram) {
    var storyItem = block.querySelector("[data-share-story-item]");
    var storyButton = block.querySelector("[data-share-story]");
    var storyFailed = block.querySelector("[data-share-story-failed]");
    var story = new Picture(block.getAttribute("data-story"), block.getAttribute("data-story-name"));
    if (hasShare && typeof navigator.canShare === "function") {
      instagram.addEventListener("toggle", function () {
        if (!instagram.open) return;
        story.load(function (file) { storyItem.hidden = !canShareFiles(file); });
      });
    }
    storyButton.addEventListener("click", function () {
      navigator.share({ files: [story.file] }).then(null, function (error) {
        if (isCancel(error)) return;
        storyItem.hidden = true;
        storyFailed.hidden = false;
      });
    });
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-share]"), function (block) {
    var sheet = block.querySelector("[data-share-sheet]");
    var button = block.querySelector("[data-share-button]");
    var after = block.querySelector("[data-share-after]");
    var failed = block.querySelector("[data-share-failed]");
    var url = block.getAttribute("data-url");
    var title = block.getAttribute("data-title");
    var textWithoutLink = block.getAttribute("data-text-without-link");
    // The share block's text, or the update block's (data-message-field).
    var message = document.getElementById(block.getAttribute("data-message-field") || "share-message").value;
    var image = new Picture(block.getAttribute("data-image"), block.getAttribute("data-image-name"));
    var pictureBroken = false;

    if (canShareText(textWithoutLink, url)) {
      sheet.hidden = false;
      // Said on the block, so a test (or a curious person) can see the state.
      image.whenLoaded(function (file) {
        block.setAttribute("data-picture", file ? "ready" : "missing");
      });
      loadWhenSeen(block, image);
      block.addEventListener("pointerdown", function () { image.load(); });
    }

    button.addEventListener("click", function () {
      if (!pictureBroken && canShareFiles(image.file)) {
        // The text ends with the link; the link is not passed on its own,
        // because some apps keep only one of the two.
        navigator.share({ files: [image.file], text: message }).then(function () {
          failed.hidden = true;
          after.hidden = false;
        }, function (error) {
          if (isCancel(error)) return;
          pictureBroken = true;
          failed.hidden = false;
        });
        return;
      }
      navigator.share({ title: title, text: textWithoutLink, url: url }).then(function () {
        failed.hidden = true;
      }, function (error) {
        if (isCancel(error)) return;
        // Every other way to share is already on the page.
        sheet.hidden = true;
      });
    });

    // Instagram: the tall picture through the share sheet, where it takes
    // files. The update block of an ended report has no Instagram part.
    var instagram = block.querySelector("[data-share-instagram]");
    if (instagram) shareStory(block, instagram);

    // Viber: when the app is not there nothing happens, so after a moment
    // with the page still in front the text is offered to copy.
    var viber = block.querySelector("[data-share-viber]");
    var viberHelp = block.querySelector("[data-share-viber-help]");
    viber.addEventListener("click", function () {
      var left = false;
      function leave() { if (document.visibilityState === "hidden") left = true; }
      document.addEventListener("visibilitychange", leave);
      setTimeout(function () {
        document.removeEventListener("visibilitychange", leave);
        if (!left && document.visibilityState === "visible") viberHelp.hidden = false;
      }, VIBER_WAIT);
    });
  });

  // --- The image page: share the shown picture ---------------------------------

  Array.prototype.forEach.call(document.querySelectorAll("[data-share-image-page]"), function (page) {
    var button = page.querySelector("[data-share-image]");
    var picture = new Picture(page.getAttribute("data-image"), page.getAttribute("data-image-name"));
    if (!hasShare || typeof navigator.canShare !== "function") return;
    picture.load(function (file) { button.hidden = !canShareFiles(file); });
    button.addEventListener("click", function () {
      navigator.share({ files: [picture.file] }).then(null, function (error) {
        if (isCancel(error)) return;
        button.hidden = true;
      });
    });
  });
})();
