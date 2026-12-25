/**
 * SlateBI Frontend SDK (slate-sdk.js)
 * Standardized runtime bridge for sandboxed board pages.
 * Boards call `slate.query()`, `slate.batchQuery()`, and `slate.exportExcel()`
 * without ever embedding SQL or database credentials.
 */
(function (global) {
  "use strict";

  var _subjectCode = "";
  var _token = "";
  var _apiBase = "";

  function _headers() {
    var h = { "Content-Type": "application/json" };
    if (_token) h["Authorization"] = "Bearer " + _token;
    return h;
  }

  async function _postJson(path, body) {
    var resp = await window.fetch(_apiBase + path, {
      method: "POST",
      headers: _headers(),
      credentials: "same-origin",
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      var detail = resp.statusText;
      try {
        var err = await resp.json();
        detail = err.detail || detail;
      } catch (_) {}
      throw new Error("SlateBI API Error (" + resp.status + "): " + detail);
    }
    return resp.json();
  }

  var slate = {
    configure: function (opts) {
      if (!opts) return;
      if (opts.subject) _subjectCode = opts.subject;
      if (opts.token) _token = opts.token;
      if (opts.apiBase !== undefined) _apiBase = opts.apiBase;
    },

    query: async function (datasetId, params, subjectCode) {
      var subject = subjectCode || _subjectCode;
      if (!subject) throw new Error("slate.query requires subject_code (call slate.configure)");
      return _postJson("/api/datasets/query", {
        subject_code: subject,
        dataset_id: datasetId,
        params: params || {},
      });
    },

    batchQuery: async function (queries, subjectCode) {
      var subject = subjectCode || _subjectCode;
      if (!subject) throw new Error("slate.batchQuery requires subject_code");
      var res = await _postJson("/api/datasets/batch-query", {
        subject_code: subject,
        queries: queries,
      });
      return res.results || {};
    },

    exportExcel: async function (datasetId, params, filename, subjectCode) {
      var subject = subjectCode || _subjectCode;
      if (!subject) throw new Error("slate.exportExcel requires subject_code");
      var resp = await window.fetch(_apiBase + "/api/datasets/export", {
        method: "POST",
        headers: _headers(),
        credentials: "same-origin",
        body: JSON.stringify({
          subject_code: subject,
          dataset_id: datasetId,
          params: params || {},
          filename: filename || datasetId + ".xlsx",
        }),
      });
      if (!resp.ok) {
        throw new Error("Export failed (" + resp.status + ")");
      }
      var blob = await resp.blob();
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = filename || datasetId + ".xlsx";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () {
        URL.revokeObjectURL(url);
      }, 2000);
    },

    autoResize: function () {
      if (typeof ResizeObserver === "undefined" || !window.parent || window.parent === window) {
        return;
      }
      var notify = function () {
        var h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
        window.parent.postMessage({ source: "slate-sdk", type: "resize", height: h }, window.location.origin);
      };
      var ro = new ResizeObserver(notify);
      ro.observe(document.body);
      window.addEventListener("load", notify);
      notify();
    },
  };

  global.slate = slate;
})(window);
