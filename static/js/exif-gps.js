/* Read GPS coordinates from a JPEG's EXIF block in the browser, so the map
   pin can be prefilled before upload. Returns a Promise of {lat, lng} or null.
   The server strips all EXIF from stored photos; this only reads. */
(function () {
  "use strict";

  // Sizes and codes from the JPEG and TIFF/EXIF specifications (EXIF 2.32,
  // section 4.6), in bytes unless named otherwise.
  var UINT16 = 2;
  var UINT32 = 4;
  var JPEG_START = 0xffd8;            // SOI: every JPEG begins with it
  var APP1 = 0xffe1;                  // the segment that holds EXIF
  var START_OF_SCAN = 0xffda;         // image data follows: no more headers
  var MARKER_PREFIX = 0xff00;
  var EXIF_SIGNATURE = 0x45786966;    // "Exif"
  var EXIF_HEADER = 6;                // "Exif" and two zero bytes
  var LITTLE_ENDIAN = 0x4949;         // "II"
  var BIG_ENDIAN = 0x4d4d;            // "MM"
  var TIFF_MAGIC = 0x2a;
  var IFD_ENTRY = 12;                 // tag, type, count, value or offset
  var ENTRY_TYPE = UINT16;
  var ENTRY_COUNT = UINT16 + UINT16;
  var ENTRY_VALUE = ENTRY_COUNT + UINT32;
  var GPS_IFD_POINTER = 0x8825;
  var GPS_LATITUDE_REF = 1;           // "N" or "S"
  var GPS_LATITUDE = 2;
  var GPS_LONGITUDE_REF = 3;          // "E" or "W"
  var GPS_LONGITUDE = 4;
  var RATIONAL = 5;                   // two UINT32: numerator, denominator
  var RATIONAL_SIZE = UINT32 + UINT32;
  var DEGREES_MINUTES_SECONDS = 3;
  var MINUTES_PER_DEGREE = 60;
  var SECONDS_PER_DEGREE = 3600;
  var MAX_LATITUDE = 90;
  var MAX_LONGITUDE = 180;
  // EXIF sits at the file's start; this much is enough for any camera's header.
  var HEADER_BYTES = 256 * 1024;

  function readGps(view, tiffStart, little) {
    function u16(o) { return view.getUint16(o, little); }
    function u32(o) { return view.getUint32(o, little); }
    if (u16(tiffStart + UINT16) !== TIFF_MAGIC) return null;
    var ifd0 = tiffStart + u32(tiffStart + UINT32);
    var count = u16(ifd0);
    var gpsOffset = null;
    for (var i = 0; i < count; i++) {
      var entry = ifd0 + UINT16 + i * IFD_ENTRY;
      if (u16(entry) === GPS_IFD_POINTER) { gpsOffset = tiffStart + u32(entry + ENTRY_VALUE); break; }
    }
    if (gpsOffset === null) return null;
    var tags = {};
    var n = u16(gpsOffset);
    for (var j = 0; j < n; j++) {
      var e = gpsOffset + UINT16 + j * IFD_ENTRY;
      var tag = u16(e), type = u16(e + ENTRY_TYPE), cnt = u32(e + ENTRY_COUNT);
      if (tag === GPS_LATITUDE_REF || tag === GPS_LONGITUDE_REF) {
        tags[tag] = String.fromCharCode(view.getUint8(e + ENTRY_VALUE));
      } else if ((tag === GPS_LATITUDE || tag === GPS_LONGITUDE) && type === RATIONAL && cnt === DEGREES_MINUTES_SECONDS) {
        var off = tiffStart + u32(e + ENTRY_VALUE), vals = [];
        for (var k = 0; k < DEGREES_MINUTES_SECONDS; k++) {
          var num = u32(off + k * RATIONAL_SIZE), den = u32(off + k * RATIONAL_SIZE + UINT32);
          vals.push(den ? num / den : 0);
        }
        tags[tag] = vals[0] + vals[1] / MINUTES_PER_DEGREE + vals[2] / SECONDS_PER_DEGREE;
      }
    }
    if (tags[GPS_LATITUDE] === undefined || tags[GPS_LONGITUDE] === undefined) return null;
    var lat = tags[GPS_LATITUDE_REF] === "S" ? -tags[GPS_LATITUDE] : tags[GPS_LATITUDE];
    var lng = tags[GPS_LONGITUDE_REF] === "W" ? -tags[GPS_LONGITUDE] : tags[GPS_LONGITUDE];
    if (!isFinite(lat) || !isFinite(lng) || (lat === 0 && lng === 0)) return null;
    if (Math.abs(lat) > MAX_LATITUDE || Math.abs(lng) > MAX_LONGITUDE) return null;
    return { lat: lat, lng: lng };
  }

  function parse(buffer) {
    var view = new DataView(buffer);
    if (view.byteLength < UINT16 || view.getUint16(0) !== JPEG_START) return null;
    var offset = UINT16;
    while (offset + UINT32 <= view.byteLength) {
      var marker = view.getUint16(offset);
      var size = view.getUint16(offset + UINT16);
      var body = offset + UINT32;
      if (marker === APP1 && body + EXIF_HEADER <= view.byteLength &&
          view.getUint32(body) === EXIF_SIGNATURE) {
        var tiff = body + EXIF_HEADER;
        var order = view.getUint16(tiff);
        if (order !== LITTLE_ENDIAN && order !== BIG_ENDIAN) return null;
        try { return readGps(view, tiff, order === LITTLE_ENDIAN); } catch (err) { return null; }
      }
      if ((marker & MARKER_PREFIX) !== MARKER_PREFIX || marker === START_OF_SCAN) break;
      offset += UINT16 + size;
    }
    return null;
  }

  window.readExifGps = function (file) {
    return new Promise(function (resolve) {
      if (!file || !/jpe?g$/i.test(file.type || file.name || "")) { resolve(null); return; }
      var reader = new FileReader();
      reader.onload = function () { try { resolve(parse(reader.result)); } catch (e) { resolve(null); } };
      reader.onerror = function () { resolve(null); };
      reader.readAsArrayBuffer(file.slice(0, HEADER_BYTES));
    });
  };
})();
