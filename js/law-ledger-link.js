/* 렛츠인슈 → 렛츠로(law) 원장 판례·법령 링크 해석기 (ledger-link-contract v2)
   - 렛츠로 /law/ledger/index.json 및 256-버킷 이름 샤드를 런타임에 확인한다.
   - 샤드나 항목이 아직 없거나 후보가 2건 이상(모호)이면 깨진 링크 없이 평문(<span>)을 유지한다.
   - 후보가 정확히 1건일 때만 캐노니컬 URL로 <a class="lds-entity"> 링크를 승격한다.
*/
(function (root, factory) {
  var api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.InsuLawLink = api;
})(typeof globalThis !== "undefined" ? globalThis : (typeof window !== "undefined" ? window : this), function () {
  "use strict";

  var DEFAULT_LAW_BASE = "https://pyw31337.github.io/law/";
  var CACHE_PREFIX = "insu.law.ledger.v1.";

  var KNOWN_STATUTES = [
    "약관의 규제에 관한 법률",
    "자동차손해배상 보장법",
    "금융소비자 보호에 관한 법률",
    "국민건강보험법",
    "보험업법",
    "상법",
    "민법",
    "의료법",
    "소비자기본법"
  ];

  var CASE_NO_RE = /\b(\d{4}[가-힣]{1,3}\d+)\b/;

  function searchText(value) {
    var s = value == null ? "" : String(value);
    if (typeof s.normalize === "function") s = s.normalize("NFKC");
    s = s.toLowerCase();
    var t = s.replace(/^\s+|\s+$/g, "");
    return t === "" ? "" : t.replace(/\s+/g, " ");
  }

  function shardOf(value) {
    var s = searchText(value), h = 0;
    for (var i = 0; i < s.length;) {
      var cp = s.codePointAt(i);
      h = (h * 31 + cp) % 256;
      i += cp > 0xffff ? 2 : 1;
    }
    var hex = h.toString(16);
    return hex.length < 2 ? "0" + hex : hex;
  }

  function extractCaseNo(text) {
    var m = CASE_NO_RE.exec(String(text || ""));
    return m ? m[1] : "";
  }

  function extractStatutes(text) {
    var src = String(text || "");
    if (!src) return [];
    var out = [];
    for (var i = 0; i < KNOWN_STATUTES.length; i++) {
      var st = KNOWN_STATUTES[i];
      if (src.indexOf(st) >= 0 && out.indexOf(st) < 0) out.push(st);
    }
    return out;
  }

  function buildLawUrl(kind, entry, lawBase) {
    if (!entry || typeof entry !== "object") return null;
    var base = (lawBase || DEFAULT_LAW_BASE).replace(/\/+$/, "") + "/";
    if (kind === "statute") {
      var sid = String(entry.id == null ? "" : entry.id).trim();
      if (/^\d{1,6}$/.test(sid)) {
        while (sid.length < 6) sid = "0" + sid;
      }
      if (!/^\d{6}$/.test(sid)) return null;
      return base + "statutes.html?law=" + encodeURIComponent(sid);
    }
    if (kind === "precedent") {
      var pid = String(entry.id == null ? (entry.seq == null ? "" : entry.seq) : entry.id).trim();
      var y = String(entry.y == null ? (entry.year == null ? "" : entry.year) : entry.y).trim();
      var t = String(entry.t || "prec").trim();
      if (!/^\d+$/.test(pid) || !/^\d{4}$/.test(y) || !/^(prec|detc|expc|decc)$/.test(t)) return null;
      return base + "cases.html?t=" + encodeURIComponent(t) + "&id=" + encodeURIComponent(pid) + "&y=" + encodeURIComponent(y);
    }
    return null;
  }

  var memCache = Object.create(null);
  var pending = Object.create(null);
  var NEGATIVE_TTL_MS = 10 * 60 * 1000;

  function isData(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function isFailure(value) {
    return !isData(value) || value.__insuLawFetchFailure === true;
  }

  function sessionRemove(key) {
    try {
      if (typeof sessionStorage !== "undefined") sessionStorage.removeItem(CACHE_PREFIX + key);
    } catch (e) {}
  }

  function sessionGet(key) {
    try {
      if (typeof sessionStorage === "undefined") return undefined;
      var raw = sessionStorage.getItem(CACHE_PREFIX + key);
      if (raw === null) return undefined;
      try {
        return JSON.parse(raw);
      } catch (e) {
        sessionRemove(key);
        return undefined;
      }
    } catch (e) {
      return undefined;
    }
  }

  function sessionSet(key, val) {
    try {
      if (typeof sessionStorage !== "undefined") {
        sessionStorage.setItem(CACHE_PREFIX + key, JSON.stringify(val));
      }
    } catch (e) {}
  }

  function cacheValue(entry) {
    if (entry === undefined) return undefined;
    if (!isFailure(entry)) return entry;
    /* 이전 버전이 저장한 시각 없는 null은 만료로 처리한다. */
    if (!entry || typeof entry.failed_at !== "number" || !isFinite(entry.failed_at)) return undefined;
    var age = Date.now() - entry.failed_at;
    if (age < 0 || age >= NEGATIVE_TTL_MS) return undefined;
    return null;
  }

  function readCache(key) {
    if (key in memCache) {
      var mem = cacheValue(memCache[key]);
      if (mem !== undefined) return mem;
      delete memCache[key];
    }
    var stored = sessionGet(key);
    if (stored === undefined) return undefined;
    var value = cacheValue(stored);
    if (value === undefined) {
      sessionRemove(key);
      return undefined;
    }
    memCache[key] = stored;
    return value;
  }

  function fetchJsonSafe(url, fetcher) {
    var fn = fetcher || (typeof fetch === "function" ? function (u) { return fetch(u, { credentials: "omit" }); } : null);
    if (!fn) return Promise.resolve(null);
    return Promise.resolve().then(function () { return fn(url); }).then(function (resp) {
      if (!resp || !resp.ok) return null;
      return resp.json().catch(function () { return null; });
    }).then(function (data) {
      return isFailure(data) ? null : data;
    }).catch(function () {
      return null;
    });
  }

  function loadCached(key, url, opts) {
    if (!opts || !opts.noCache) {
      var cached = readCache(key);
      if (cached !== undefined) return Promise.resolve(cached);
    }
    if (!pending[key]) {
      pending[key] = fetchJsonSafe(url, opts && opts.fetch).then(function (data) {
        if (!opts || !opts.noCache) {
          var entry = data === null ? { __insuLawFetchFailure: true, failed_at: Date.now() } : data;
          memCache[key] = entry;
          sessionSet(key, entry);
        } else if (data !== null) {
          memCache[key] = data;
        } else if ((key in memCache) && isData(memCache[key]) && isFailure(memCache[key])) {
          delete memCache[key];
        }
        delete pending[key];
        return data;
      });
    }
    return pending[key];
  }

  function loadIndex(opts) {
    var base = ((opts && opts.lawBase) || DEFAULT_LAW_BASE).replace(/\/+$/, "") + "/";
    return loadCached("idx:" + base, base + "ledger/index.json", opts);
  }

  function loadShard(kind, shard, opts) {
    var base = ((opts && opts.lawBase) || DEFAULT_LAW_BASE).replace(/\/+$/, "") + "/";
    return loadIndex(opts).then(function (idx) {
      var kindMeta = idx && idx.kinds && idx.kinds[kind];
      var tpl = kindMeta && kindMeta.shard_template;
      if (!tpl) return null;
      var url = base + String(tpl).replace(/^\/+/, "").replace("{shard}", shard);
      return loadCached("sh:" + url, url, opts);
    });
  }

  function resolve(kind, name, opts) {
    var q = searchText(name);
    if (!q || (kind !== "precedent" && kind !== "statute")) {
      return Promise.resolve({ ok: false, url: null, candidates: [] });
    }
    var base = ((opts && opts.lawBase) || DEFAULT_LAW_BASE).replace(/\/+$/, "") + "/";
    var shard = shardOf(q);
    return loadShard(kind, shard, opts).then(function (table) {
      var rows = (table && Object.prototype.hasOwnProperty.call(table, q) && Array.isArray(table[q])) ? table[q] : [];
      if (rows.length === 1) {
        var url = buildLawUrl(kind, rows[0], base);
        if (url) return { ok: true, url: url, entry: rows[0], candidates: rows };
      }
      return { ok: false, url: null, candidates: rows };
    });
  }

  function enhanceRoot(rootEl, opts) {
    var scope = rootEl || (typeof document !== "undefined" ? document : null);
    if (!scope || typeof scope.querySelectorAll !== "function") return Promise.resolve(0);
    var nodes = Array.prototype.slice.call(scope.querySelectorAll("[data-law-ref][data-law-kind]"));
    if (!nodes.length) return Promise.resolve(0);

    var tasks = nodes.map(function (el) {
      if (el.tagName === "A") return Promise.resolve(0);
      var kind = el.getAttribute("data-law-kind") || "";
      var ref = el.getAttribute("data-law-ref") || "";
      return resolve(kind, ref, opts).then(function (res) {
        if (!res.ok || !res.url || !el.parentNode) return 0;
        var a = el.ownerDocument.createElement("a");
        a.className = "lds-entity law-ref";
        a.setAttribute("data-kind", kind);
        a.setAttribute("href", res.url);
        a.setAttribute("target", "_blank");
        a.setAttribute("rel", "noopener");
        a.textContent = el.textContent;
        el.parentNode.replaceChild(a, el);
        return 1;
      });
    });
    return Promise.all(tasks).then(function (counts) {
      var sum = 0;
      for (var i = 0; i < counts.length; i++) sum += counts[i];
      return sum;
    });
  }

  function clearCache() {
    memCache = Object.create(null);
    pending = Object.create(null);
  }

  return {
    DEFAULT_LAW_BASE: DEFAULT_LAW_BASE,
    KNOWN_STATUTES: KNOWN_STATUTES,
    searchText: searchText,
    shardOf: shardOf,
    extractCaseNo: extractCaseNo,
    extractStatutes: extractStatutes,
    buildLawUrl: buildLawUrl,
    resolve: resolve,
    enhanceRoot: enhanceRoot,
    clearCache: clearCache
  };
});
