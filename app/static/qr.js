/* Compact zero-dependency QR Code SVG generator (ISO/IEC 18004, Byte Mode, EC Level L, Versions 1-10) */
(function (global) {
  "use strict";

  // Version specs for EC Level L: [totalCodewords, ecCodewordsPerBlock, numBlocks, alignCenters]
  var SPECS = [
    null,
    [26, 7, 1, []],
    [44, 10, 1, [6, 18]],
    [70, 15, 1, [6, 22]],
    [100, 20, 1, [6, 26]],
    [134, 26, 1, [6, 30]],
    [172, 18, 2, [6, 34]],
    [196, 20, 2, [6, 22, 38]],
    [242, 24, 2, [6, 24, 42]],
    [292, 30, 2, [6, 26, 46]],
    [346, 18, 4, [6, 28, 50]],
  ];

  // GF(256) exp/log tables with primitive polynomial 0x11d
  var GF_EXP = new Uint8Array(512);
  var GF_LOG = new Uint8Array(256);
  (function () {
    var x = 1;
    for (var i = 0; i < 255; i++) {
      GF_EXP[i] = x;
      GF_LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (var j = 255; j < 512; j++) GF_EXP[j] = GF_EXP[j - 255];
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  function rsGeneratorPoly(degree) {
    var poly = [1];
    for (var i = 0; i < degree; i++) {
      var next = new Array(poly.length + 1).fill(0);
      var factor = GF_EXP[i];
      for (var j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecLen) {
    var gen = rsGeneratorPoly(ecLen);
    var res = new Array(ecLen).fill(0);
    for (var i = 0; i < data.length; i++) {
      var factor = data[i] ^ res.shift();
      res.push(0);
      if (factor !== 0) {
        for (var j = 0; j < ecLen; j++) {
          res[j] ^= gfMul(gen[j + 1], factor);
        }
      }
    }
    return res;
  }

  function toUtf8Bytes(str) {
    if (typeof TextEncoder !== "undefined") {
      return Array.from(new TextEncoder().encode(str));
    }
    var out = [];
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c < 0x80) out.push(c);
      else if (c < 0x800) out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      else out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
    }
    return out;
  }

  function encodeData(bytes) {
    var version = 0;
    for (var v = 1; v < SPECS.length; v++) {
      var spec = SPECS[v];
      var dataCap = spec[0] - spec[1] * spec[2];
      var countBits = v < 10 ? 8 : 16;
      var neededBits = 4 + countBits + bytes.length * 8;
      if (Math.ceil(neededBits / 8) <= dataCap) {
        version = v;
        break;
      }
    }
    if (!version) throw new Error("Data too long for QR");

    var spec = SPECS[version];
    var totalCW = spec[0];
    var ecPerBlock = spec[1];
    var numBlocks = spec[2];
    var dataCap = totalCW - ecPerBlock * numBlocks;

    var bits = [];
    function pushBits(val, len) {
      for (var i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1);
    }

    pushBits(0x4, 4); // Byte mode
    pushBits(bytes.length, version < 10 ? 8 : 16);
    for (var i = 0; i < bytes.length; i++) pushBits(bytes[i], 8);

    // Terminator (up to 4 zero bits)
    var maxBits = dataCap * 8;
    for (var t = 0; t < 4 && bits.length < maxBits; t++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    var codewords = [];
    for (var b = 0; b < bits.length; b += 8) {
      var byte = 0;
      for (var k = 0; k < 8; k++) byte = (byte << 1) | bits[b + k];
      codewords.push(byte);
    }
    var pad = [0xec, 0x11];
    var pi = 0;
    while (codewords.length < dataCap) {
      codewords.push(pad[pi % 2]);
      pi++;
    }

    // Split into blocks (short blocks first, long blocks after)
    var shortLen = Math.floor(dataCap / numBlocks);
    var numLong = dataCap % numBlocks;
    var numShort = numBlocks - numLong;
    var dataBlocks = [];
    var ecBlocks = [];
    var offset = 0;
    for (var blk = 0; blk < numBlocks; blk++) {
      var len = blk < numShort ? shortLen : shortLen + 1;
      var slice = codewords.slice(offset, offset + len);
      offset += len;
      dataBlocks.push(slice);
      ecBlocks.push(rsEncode(slice, ecPerBlock));
    }

    // Interleave data and EC codewords
    var finalCW = [];
    var maxDataLen = shortLen + (numLong > 0 ? 1 : 0);
    for (var d = 0; d < maxDataLen; d++) {
      for (var bk = 0; bk < numBlocks; bk++) {
        if (d < dataBlocks[bk].length) finalCW.push(dataBlocks[bk][d]);
      }
    }
    for (var e = 0; e < ecPerBlock; e++) {
      for (var eb = 0; eb < numBlocks; eb++) {
        finalCW.push(ecBlocks[eb][e]);
      }
    }

    return { version: version, codewords: finalCW };
  }

  function formatBits(ecFormatId, mask) {
    var data = (ecFormatId << 3) | mask;
    var rem = data;
    for (var i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
    return ((data << 10) | rem) ^ 0x5412;
  }

  function versionBits(version) {
    var rem = version;
    for (var i = 0; i < 12; i++) rem = (rem << 1) ^ ((rem >>> 11) * 0x1f25);
    return (version << 12) | rem;
  }

  function buildMatrix(version, codewords) {
    var size = version * 4 + 17;
    var modules = Array.from({ length: size }, function () { return new Int8Array(size); });
    var isFunc = Array.from({ length: size }, function () { return new Uint8Array(size); });

    function setFunc(r, c, dark) {
      if (r >= 0 && r < size && c >= 0 && c < size) {
        modules[r][c] = dark ? 1 : 0;
        isFunc[r][c] = 1;
      }
    }

    // Finder patterns + separators
    function drawFinder(tr, tc) {
      for (var dr = -1; dr <= 7; dr++) {
        for (var dc = -1; dc <= 7; dc++) {
          var r = tr + dr, c = tc + dc;
          if (r < 0 || r >= size || c < 0 || c >= size) continue;
          var dist = Math.max(Math.abs(dr - 3), Math.abs(dc - 3));
          setFunc(r, c, dist !== 2 && dist !== 4);
        }
      }
    }
    drawFinder(0, 0);
    drawFinder(0, size - 7);
    drawFinder(size - 7, 0);

    // Alignment patterns
    var centers = SPECS[version][3];
    for (var i = 0; i < centers.length; i++) {
      for (var j = 0; j < centers.length; j++) {
        if ((i === 0 && j === 0) || (i === 0 && j === centers.length - 1) || (i === centers.length - 1 && j === 0)) {
          continue;
        }
        var cr = centers[i], cc = centers[j];
        for (var dr = -2; dr <= 2; dr++) {
          for (var dc = -2; dc <= 2; dc++) {
            setFunc(cr + dr, cc + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1);
          }
        }
      }
    }

    // Timing patterns
    for (var k = 8; k < size - 8; k++) {
      setFunc(6, k, k % 2 === 0);
      setFunc(k, 6, k % 2 === 0);
    }

    // Reserve format info areas + dark module
    for (var f = 0; f <= 8; f++) {
      if (f !== 6) {
        setFunc(8, f, false);
        setFunc(f, 8, false);
      }
      if (f < 8) {
        setFunc(8, size - 1 - f, false);
        setFunc(size - 1 - f, 8, false);
      }
    }
    setFunc(size - 8, 8, true);

    // Version info for version >= 7
    if (version >= 7) {
      var vbits = versionBits(version);
      for (var vb = 0; vb < 18; vb++) {
        var dark = ((vbits >>> vb) & 1) !== 0;
        var a = size - 11 + (vb % 3);
        var b = Math.floor(vb / 3);
        setFunc(b, a, dark);
        setFunc(a, b, dark);
      }
    }

    // Place data bits in zigzag columns
    var bitIdx = 0;
    var totalBits = codewords.length * 8;
    for (var right = size - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (var vert = 0; vert < size; vert++) {
        var upward = ((right + 1) & 2) === 0;
        var row = upward ? size - 1 - vert : vert;
        for (var dx = 0; dx < 2; dx++) {
          var col = right - dx;
          if (!isFunc[row][col]) {
            var bit = 0;
            if (bitIdx < totalBits) {
              bit = (codewords[bitIdx >>> 3] >>> (7 - (bitIdx & 7))) & 1;
              bitIdx++;
            }
            modules[row][col] = bit;
          }
        }
      }
    }

    // Evaluate masks and pick lowest penalty
    var bestMask = 0;
    var bestPenalty = Infinity;
    var bestModules = null;

    function maskCond(mask, r, c) {
      switch (mask) {
        case 0: return (r + c) % 2 === 0;
        case 1: return r % 2 === 0;
        case 2: return c % 3 === 0;
        case 3: return (r + c) % 3 === 0;
        case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
        case 5: return ((r * c) % 2) + ((r * c) % 3) === 0;
        case 6: return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
        default: return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
      }
    }

    function applyFormat(grid, mask) {
      var fb = formatBits(1, mask); // EC Level L = 01 (1)
      for (var i = 0; i <= 5; i++) grid[8][i] = (fb >>> (14 - i)) & 1;
      grid[8][7] = (fb >>> 8) & 1;
      grid[8][8] = (fb >>> 7) & 1;
      grid[7][8] = (fb >>> 6) & 1;
      for (var j = 0; j <= 5; j++) grid[5 - j][8] = (fb >>> (5 - j)) & 1;

      for (var m = 0; m < 8; m++) grid[8][size - 1 - m] = (fb >>> m) & 1;
      for (var n = 0; n < 7; n++) grid[size - 1 - n][8] = (fb >>> (14 - n)) & 1;
      grid[size - 8][8] = 1;
    }

    function calcPenalty(grid) {
      var pen = 0;
      for (var r = 0; r < size; r++) {
        var runVal = grid[r][0], runLen = 1;
        for (var c = 1; c < size; c++) {
          if (grid[r][c] === runVal) runLen++;
          else {
            if (runLen >= 5) pen += 3 + (runLen - 5);
            runVal = grid[r][c];
            runLen = 1;
          }
        }
        if (runLen >= 5) pen += 3 + (runLen - 5);
      }
      for (var c2 = 0; c2 < size; c2++) {
        var rv = grid[0][c2], rl = 1;
        for (var r2 = 1; r2 < size; r2++) {
          if (grid[r2][c2] === rv) rl++;
          else {
            if (rl >= 5) pen += 3 + (rl - 5);
            rv = grid[r2][c2];
            rl = 1;
          }
        }
        if (rl >= 5) pen += 3 + (rl - 5);
      }
      for (var r3 = 0; r3 < size - 1; r3++) {
        for (var c3 = 0; c3 < size - 1; c3++) {
          var s = grid[r3][c3] + grid[r3][c3 + 1] + grid[r3 + 1][c3] + grid[r3 + 1][c3 + 1];
          if (s === 0 || s === 4) pen += 3;
        }
      }
      return pen;
    }

    for (var mask = 0; mask < 8; mask++) {
      var candidate = modules.map(function (row) { return new Int8Array(row); });
      for (var r = 0; r < size; r++) {
        for (var c = 0; c < size; c++) {
          if (!isFunc[r][c] && maskCond(mask, r, c)) {
            candidate[r][c] ^= 1;
          }
        }
      }
      applyFormat(candidate, mask);
      var pen = calcPenalty(candidate);
      if (pen < bestPenalty) {
        bestPenalty = pen;
        bestMask = mask;
        bestModules = candidate;
      }
    }

    return { size: size, modules: bestModules, mask: bestMask };
  }

  function renderQRCodeSVG(text, pixelSize) {
    var bytes = toUtf8Bytes(String(text || ""));
    var enc = encodeData(bytes);
    var mat = buildMatrix(enc.version, enc.codewords);
    var quiet = 4;
    var dim = mat.size + quiet * 2;
    var px = pixelSize || 220;
    var paths = [];
    for (var r = 0; r < mat.size; r++) {
      for (var c = 0; c < mat.size; c++) {
        if (mat.modules[r][c]) {
          paths.push("M" + (c + quiet) + "," + (r + quiet) + "h1v1h-1z");
        }
      }
    }
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + dim + " " + dim + '" width="' + px + '" height="' + px + '" shape-rendering="crispEdges">' +
      '<rect width="100%" height="100%" fill="#ffffff"/>' +
      '<path d="' + paths.join("") + '" fill="#0f172a"/>' +
      "</svg>"
    );
  }

  global.FastDropQR = { renderSVG: renderQRCodeSVG };
})(window);
