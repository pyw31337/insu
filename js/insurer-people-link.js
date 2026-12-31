/* 보험사 → 렛츠피플 기관 링크.
   렛츠피플 ID는 data/insurer_entity_map.json에 저장된 값만 사용한다(렛츠피플 이름 검색 금지). */
(function (root, factory) {
  var api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.InsuPeopleLink = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  var BASE = "https://pyw31337.github.io/people/org.html?id=";
  var promise = null;

  function validId(id) {
    return typeof id === "string" && /^org-[0-9a-f]{12}$/.test(id);
  }
  function url(row) {
    return row && validId(row.people_org_id) ? BASE + encodeURIComponent(row.people_org_id) : null;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function html(row) {
    var href = url(row);
    if (!href) return "";
    return '<a class="lds-entity insurer-people-link" data-kind="org" href="' + esc(href) +
      '" rel="noopener" aria-label="' + esc("렛츠피플 기관 정보: " + row.name) + '">렛츠피플 기관 정보</a>';
  }
  function createIndex(data) {
    var byId = Object.create(null), byName = Object.create(null);
    ((data && data.insurers) || []).forEach(function (row) {
      if (!row) return;
      byId[row.insurer_id] = row;
      [row.name, row.dart_corp_name].concat(row.aliases || []).forEach(function (n) {
        if (typeof n !== "string" || !n) return;
        if (byName[n] && byName[n] !== row) byName[n] = null;
        else if (!(n in byName)) byName[n] = row;
      });
    });
    return {
      find: function (id, name) {
        if (id) {
          var key = /^\d{3}$/.test(String(id)) ? "insurer-" + id : String(id);
          if (byId[key]) return byId[key];
        }
        return name && byName[String(name)] ? byName[String(name)] : null;
      }
    };
  }
  var current = null;
  function load() {
    if (!promise) {
      if (typeof fetch !== "function") return Promise.resolve(null);
      promise = fetch("data/insurer_entity_map.json").then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      }).then(function (data) {
        current = createIndex(data);
        return current;
      }).catch(function () {
        promise = null;
        return null;
      });
    }
    return promise;
  }

  /* host 안의 기존 링크를 갱신한다. id가 없으면 링크를 만들지 않는다. */
  function render(host, id, name, opts) {
    if (!host) return Promise.resolve();
    var seq = (host.__insuPeopleSeq || 0) + 1;
    host.__insuPeopleSeq = seq;
    function apply(index) {
      if (host.__insuPeopleSeq !== seq) return;
      var row = index && (id || name) ? index.find(id, name) : null;
      var href = url(row);
      var old = host.querySelector(":scope > a.insurer-people-link, :scope > .insurer-people-wrap");
      if (!href) {
        if (old) old.remove();
        return;
      }
      var a = document.createElement("a");
      a.className = "lds-entity insurer-people-link";
      a.setAttribute("data-kind", "org");
      a.setAttribute("href", href);
      a.setAttribute("rel", "noopener");
      a.setAttribute("aria-label", "렛츠피플 기관 정보: " + row.name);
      a.textContent = "렛츠피플 기관 정보";
      var node = a;
      if (opts && opts.block) {
        node = document.createElement("p");
        node.className = "insurer-people-wrap";
        node.style.cssText = "margin:8px 0 0;overflow-wrap:anywhere;font-size:13px";
        if (opts.prefix) node.appendChild(document.createTextNode(opts.prefix));
        node.appendChild(a);
      }
      if (old) old.replaceWith(node);
      else if (opts && opts.prepend) host.insertBefore(node, host.firstChild);
      else host.appendChild(node);
    }
    if (current) { apply(current); return Promise.resolve(); }
    return load().then(apply);
  }

  return { url: url, html: html, createIndex: createIndex, load: load, render: render };
});
