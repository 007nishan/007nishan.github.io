/*
 * kg-search.js — client-side "Ask my CV" semantic search over the CV knowledge
 * graph. Loads assets/kg/cv-embeddings.json (produced offline by
 * build/build_kg_nn.py), featurizes the visitor's query with the SAME
 * hashing-trick tokenizer + FNV-1a hash + IDF weighting as the trainer, and
 * cosine-ranks the graph nodes entirely in the browser. No backend, no CDN.
 *
 * The tokenizer/featurizer below is a byte-for-byte mirror of the Python
 * functions in build/build_kg_nn.py. build/test_kg_nn_parity.py proves the two
 * produce identical vectors — keep them in lockstep if either changes.
 */
(function () {
  "use strict";

  // ---- Parameters — MUST match build/build_kg_nn.py DIM / CHAR_N ----
  var DIM = 512;
  var CHAR_N = 3;
  // -------------------------------------------------------------------

  var MODEL = null; // loaded cv-embeddings.json

  // FNV-1a 32-bit over the UTF-8 bytes of a string. Mirror of Python fnv1a_32.
  function fnv1a(str) {
    var bytes = utf8Bytes(str);
    var h = 0x811c9dc5;
    for (var i = 0; i < bytes.length; i++) {
      h ^= bytes[i];
      // h = (h * 0x01000193) mod 2^32, done with 32-bit-safe multiply
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return h >>> 0;
  }

  // Encode a string to an array of UTF-8 byte values (matches Python .encode("utf-8")).
  function utf8Bytes(str) {
    if (typeof TextEncoder !== "undefined") {
      return new TextEncoder().encode(str);
    }
    // Fallback for very old browsers
    var out = [];
    for (var i = 0; i < str.length; i++) {
      var c = str.charCodeAt(i);
      if (c < 0x80) {
        out.push(c);
      } else if (c < 0x800) {
        out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      } else if (c >= 0xd800 && c <= 0xdbff) {
        var c2 = str.charCodeAt(++i);
        var cp = 0x10000 + ((c & 0x3ff) << 10) + (c2 & 0x3ff);
        out.push(0xf0 | (cp >> 18), 0x80 | ((cp >> 12) & 0x3f),
                 0x80 | ((cp >> 6) & 0x3f), 0x80 | (cp & 0x3f));
      } else {
        out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
      }
    }
    return out;
  }

  // Lowercase + split on any non-alphanumeric run. Mirror of Python tokenize.
  function tokenize(text) {
    text = (text || "").toLowerCase();
    var tokens = [];
    var cur = "";
    for (var i = 0; i < text.length; i++) {
      var ch = text[i];
      if ((ch >= "a" && ch <= "z") || (ch >= "0" && ch <= "9")) {
        cur += ch;
      } else if (cur.length) {
        tokens.push(cur);
        cur = "";
      }
    }
    if (cur.length) tokens.push(cur);
    return tokens;
  }

  // Hashed feature indices with repetition (term freq). Mirror of Python features.
  function features(text) {
    var idxs = [];
    var tokens = tokenize(text);
    for (var t = 0; t < tokens.length; t++) {
      var tok = tokens[t];
      idxs.push(fnv1a("w:" + tok) % DIM);
      var padded = "^" + tok + "$";
      if (padded.length >= CHAR_N) {
        for (var i = 0; i <= padded.length - CHAR_N; i++) {
          var gram = padded.substr(i, CHAR_N);
          idxs.push(fnv1a("c:" + gram) % DIM);
        }
      }
    }
    return idxs;
  }

  function rawTf(text) {
    var tf = {};
    var idxs = features(text);
    for (var i = 0; i < idxs.length; i++) {
      tf[idxs[i]] = (tf[idxs[i]] || 0) + 1;
    }
    return tf;
  }

  // Query -> sparse unit vector {index: value} using the shipped IDF table
  // (mirror of trainer). Node vectors ship sparse too.
  function queryVector(text, idf, n) {
    var tf = rawTf(text);
    var defaultIdf = Math.log((1 + n) / 1) + 1.0; // unseen bucket fallback
    var weighted = {};
    var norm = 0;
    var idx;
    for (idx in tf) {
      if (!tf.hasOwnProperty(idx)) continue;
      var w = tf[idx] * (idf[idx] !== undefined ? idf[idx] : defaultIdf);
      weighted[idx] = w;
      norm += w * w;
    }
    norm = Math.sqrt(norm);
    if (norm === 0) return {};
    var vec = {};
    for (idx in weighted) {
      if (!weighted.hasOwnProperty(idx)) continue;
      vec[idx] = weighted[idx] / norm;
    }
    return vec;
  }

  // Both vectors are sparse {index: value} and already L2-normalized -> cosine
  // is the dot product over shared buckets. Iterate the smaller one.
  function cosine(qv, nodeVec) {
    var a = qv, b = nodeVec;
    if (Object.keys(a).length > Object.keys(b).length) { a = nodeVec; b = qv; }
    var s = 0;
    for (var idx in a) {
      if (!a.hasOwnProperty(idx)) continue;
      var other = b[idx];
      if (other !== undefined) s += a[idx] * other;
    }
    return s;
  }

  function rank(query, k) {
    var qv = queryVector(query, MODEL.idf, MODEL.nodeCount);
    var scored = [];
    for (var i = 0; i < MODEL.nodes.length; i++) {
      var node = MODEL.nodes[i];
      scored.push({ score: cosine(qv, node.vec), node: node });
    }
    scored.sort(function (a, b) { return b.score - a.score; });
    return scored.slice(0, k || 5);
  }

  // ---- UI ----------------------------------------------------------------
  function render(results) {
    var box = document.getElementById("kg-results");
    if (!box) return;
    box.innerHTML = "";
    var hits = results.filter(function (r) { return r.score > 0.01; });
    if (!hits.length) {
      box.innerHTML = '<p class="muted">No close matches. Try terms like "RAG", "automation", "reinforcement learning", or "teaching".</p>';
      return;
    }
    hits.forEach(function (r) {
      var n = r.node;
      var el = document.createElement("div");
      el.className = "kg-hit";
      var pct = Math.round(r.score * 100);
      var title = n.url
        ? '<a href="' + n.url + '" target="_blank" rel="noopener">' + escapeHtml(n.label) + "</a>"
        : escapeHtml(n.label);
      el.innerHTML =
        '<div class="kg-hit-head"><strong>' + title + "</strong>" +
        '<span class="kg-type">' + escapeHtml(n.type || "") + "</span>" +
        '<span class="kg-score">' + pct + "% match</span></div>" +
        (n.summary ? '<p class="kg-summary">' + escapeHtml(n.summary) + "</p>" : "");
      box.appendChild(el);
    });
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function onQuery() {
    var input = document.getElementById("kg-query");
    if (!input || !MODEL) return;
    var q = input.value.trim();
    var box = document.getElementById("kg-results");
    if (!q) {
      if (box) box.innerHTML = "";
      return;
    }
    render(rank(q, 6));
  }

  function init() {
    var input = document.getElementById("kg-query");
    if (!input) return; // widget not on this page
    var url = input.getAttribute("data-embeddings") || "assets/kg/cv-embeddings.json";
    fetch(url)
      .then(function (r) { return r.json(); })
      .then(function (data) {
        MODEL = data;
        input.disabled = false;
        input.placeholder = "e.g. who built RAG systems? / automation / teaching";
        input.addEventListener("input", debounce(onQuery, 120));
        onQuery();
      })
      .catch(function (e) {
        var box = document.getElementById("kg-results");
        if (box) box.innerHTML = '<p class="muted">Search index failed to load.</p>';
        if (window.console) console.error("[kg-search] load failed", e);
      });
  }

  function debounce(fn, ms) {
    var t;
    return function () {
      clearTimeout(t);
      t = setTimeout(fn, ms);
    };
  }

  // Expose the featurizer for the parity test harness (Node).
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { fnv1a: fnv1a, tokenize: tokenize, features: features,
                       rawTf: rawTf, DIM: DIM, CHAR_N: CHAR_N };
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", init);
    } else {
      init();
    }
  }
})();
