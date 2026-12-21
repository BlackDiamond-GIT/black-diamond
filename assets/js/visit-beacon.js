/* visit-beacon.js — privacy-safe page-visit counter for black-diamond.cz.
   Sends one fire-and-forget GET per page load. No cookies. No personal data.
   Session ID is stored in sessionStorage only. */
(function () {
  "use strict";

  var SESSION_KEY = "bd_analytics_session";
  var ENDPOINT = "/api/analytics/visit/";

  /* ── ID helpers ───────────────────────────────────────────────────────── */
  function newId() {
    if (window.crypto && typeof crypto.randomUUID === "function") {
      return crypto.randomUUID();
    }
    return String(Date.now()) + "-" + String(Math.random()).slice(2);
  }

  function getSessionId() {
    try {
      var stored = sessionStorage.getItem(SESSION_KEY);
      if (stored) return stored;
      stored = newId();
      sessionStorage.setItem(SESSION_KEY, stored);
      return stored;
    } catch (_e) {
      return newId();
    }
  }

  /* ── Build URL ────────────────────────────────────────────────────────── */
  var lang = (document.documentElement.lang || "cs").split("-")[0];
  var path = window.location.pathname + window.location.search;
  var visitId = newId();
  var sessionId = getSessionId();

  var url =
    ENDPOINT +
    "?path=" + encodeURIComponent(path) +
    "&lang=" + encodeURIComponent(lang) +
    "&visit=" + encodeURIComponent(visitId) +
    "&session=" + encodeURIComponent(sessionId);

  /* ── Fire beacon ──────────────────────────────────────────────────────── */
  if (typeof fetch === "function") {
    fetch(url, { method: "GET", keepalive: true, credentials: "omit" }).catch(
      function () { new Image().src = url; }
    );
  } else {
    new Image().src = url;
  }
})();
