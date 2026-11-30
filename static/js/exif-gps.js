/* Read GPS coordinates from a JPEG's EXIF block in the browser, so the map
   pin can be prefilled before upload. Returns a Promise of {lat, lng} or null.
   The server strips all EXIF from stored photos; this only reads. */
(function () {
  "use strict";

  function readGps(view, tiffStart, little) {
    function u16(o) { return view.getUint16(o, little); }
    function u32(o) { return view.getUint32(o, little); }
    if (u16(tiffStart + 2) !== 0x2a) return null;
    var ifd0 = tiffStart + u32(tiffStart + 4);
    var count = u16(ifd0);
    var gpsOffset = null;
    for (var i = 0; i < count; i++) {
      var entry = ifd0 + 2 + i * 12;
      if (u16(entry) === 0x8825) { gpsOffset = tiffStart + u32(entry + 8); break; }
    }
    if (gpsOffset === null) return null;
    var tags = {};
    var n = u16(gpsOffset);
    for (var j = 0; j < n; j++) {
      var e = gpsOffset + 2 + j * 12;
      var tag = u16(e), type = u16(e + 2), cnt = u32(e + 4);
      if (tag === 1 || tag === 3) {
        tags[tag] = String.fromCharCode(view.getUint8(e + 8));
      } else if ((tag === 2 || tag === 4) && type === 5 && cnt === 3) {
        var off = tiffStart + u32(e + 8), vals = [];
        for (var k = 0; k < 3; k++) {
          var num = u32(off + k * 8), den = u32(off + k * 8 + 4);
          vals.push(den ? num / den : 0);
        }
        tags[tag] = vals[0] + vals[1] / 60 + vals[2] / 3600;
      }
    }
    if (tags[2] === undefined || tags[4] === undefined) return null;
    var lat = tags[1] === "S" ? -tags[2] : tags[2];
    var lng = tags[3] === "W" ? -tags[4] : tags[4];
    if (!isFinite(lat) || !isFinite(lng) || (lat === 0 && lng === 0)) return null;
    if (Math.abs(lat) > 90 || Math.abs(lng) > 180) return null;
    return { lat: lat, lng: lng };
  }

  function parse(buffer) {
    var view = new DataView(buffer);
    if (view.byteLength < 4 || view.getUint16(0) !== 0xffd8) return null;
    var offset = 2;
    while (offset + 4 <= view.byteLength) {
      var marker = view.getUint16(offset);
      var size = view.getUint16(offset + 2);
      if (marker === 0xffe1 && offset + 10 <= view.byteLength &&
          view.getUint32(offset + 4) === 0x45786966) { // "Exif"
        var tiff = offset + 10;
        var order = view.getUint16(tiff);
        if (order !== 0x4949 && order !== 0x4d4d) return null;
        try { return readGps(view, tiff, order === 0x4949); } catch (err) { return null; }
      }
      if ((marker & 0xff00) !== 0xff00 || marker === 0xffda) break;
      offset += 2 + size;
    }
    return null;
  }

  window.readExifGps = function (file) {
    return new Promise(function (resolve) {
      if (!file || !/jpe?g$/i.test(file.type || file.name || "")) { resolve(null); return; }
      var reader = new FileReader();
      reader.onload = function () { try { resolve(parse(reader.result)); } catch (e) { resolve(null); } };
      reader.onerror = function () { resolve(null); };
      reader.readAsArrayBuffer(file.slice(0, 256 * 1024));
    });
  };
})();
