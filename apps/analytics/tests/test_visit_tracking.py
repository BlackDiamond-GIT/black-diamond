"""Tests for the site-visit tracking endpoint and helpers."""

from __future__ import annotations

from django.test import TestCase, RequestFactory
from django.urls import reverse

from apps.analytics.models import SiteVisit
from apps.analytics.visit_tracking import log_site_visit


# ── Helpers ────────────────────────────────────────────────────────────────────

_BOT_UA = "Googlebot/2.1 (+http://www.google.com/bot.html)"
_HUMAN_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
_ENDPOINT = "/api/analytics/visit/"


class _BaseVisitTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()


# ── Endpoint: human visit ──────────────────────────────────────────────────────

class TrackVisitEndpointTests(_BaseVisitTest):
    def test_human_visit_is_stored(self):
        response = self.client.get(
            _ENDPOINT,
            {"lang": "cs", "visit": "visit-abc-123", "session": "sess-xyz-456"},
            HTTP_USER_AGENT=_HUMAN_UA,
            HTTP_X_FORWARDED_FOR="1.2.3.4",
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(SiteVisit.objects.count(), 1)
        visit = SiteVisit.objects.first()
        self.assertFalse(visit.is_bot)
        self.assertEqual(visit.lang, "cs")
        self.assertEqual(visit.visit_id, "visit-abc-123")
        self.assertEqual(visit.session_id, "sess-xyz-456")

    def test_bot_ua_is_flagged(self):
        response = self.client.get(
            _ENDPOINT,
            {"visit": "bot-visit-1", "lang": "cs"},
            HTTP_USER_AGENT=_BOT_UA,
            HTTP_X_FORWARDED_FOR="10.0.0.1",
        )
        self.assertEqual(response.status_code, 204)
        # Bot UA → endpoint returns 204 without storing
        self.assertEqual(SiteVisit.objects.count(), 0)

    def test_post_method_rejected(self):
        response = self.client.post(_ENDPOINT, {"visit": "v1", "lang": "cs"})
        self.assertEqual(response.status_code, 405)

    def test_options_allowed(self):
        response = self.client.options(_ENDPOINT)
        self.assertEqual(response.status_code, 204)

    def test_oversized_query_string_rejected(self):
        """A very long query string is rejected with 400 before any parsing."""
        big_value = "x" * 1100
        response = self.client.get(_ENDPOINT, {"path": big_value})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(SiteVisit.objects.count(), 0)

    def test_no_csrf_token_required(self):
        """The endpoint must work without a CSRF token (beacon from any page)."""
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        response = client.get(
            _ENDPOINT,
            {"visit": "csrf-test-visit", "lang": "en"},
            HTTP_USER_AGENT=_HUMAN_UA,
        )
        self.assertEqual(response.status_code, 204)

    def test_duplicate_visit_id_not_stored_twice(self):
        """The same visit_id within 5 minutes must only create one row."""
        params = {
            "visit": "dedup-visit-id",
            "session": "dedup-session",
            "lang": "en",
            "path": "/en/",
        }
        self.client.get(_ENDPOINT, params, HTTP_USER_AGENT=_HUMAN_UA)
        self.client.get(_ENDPOINT, params, HTTP_USER_AGENT=_HUMAN_UA)
        self.assertEqual(SiteVisit.objects.count(), 1)

    def test_lang_fallback_on_unsupported_value(self):
        """An unknown lang value is silently mapped to 'cs'."""
        self.client.get(
            _ENDPOINT,
            {"visit": "lang-test-visit", "lang": "xx"},
            HTTP_USER_AGENT=_HUMAN_UA,
        )
        visit = SiteVisit.objects.first()
        self.assertIsNotNone(visit)
        self.assertEqual(visit.lang, "cs")

    def test_english_page_stored_with_en_lang(self):
        self.client.get(
            _ENDPOINT,
            {"visit": "en-visit", "lang": "en", "path": "/en/"},
            HTTP_USER_AGENT=_HUMAN_UA,
        )
        visit = SiteVisit.objects.first()
        self.assertEqual(visit.lang, "en")

    def test_page_path_stored(self):
        self.client.get(
            _ENDPOINT,
            {"visit": "path-visit", "lang": "cs", "path": "/cs/masaze/"},
            HTTP_USER_AGENT=_HUMAN_UA,
        )
        visit = SiteVisit.objects.first()
        self.assertEqual(visit.page_path, "/cs/masaze/")

    def test_no_personal_data_stored(self):
        """The row must NOT store a raw IP address."""
        self.client.get(
            _ENDPOINT,
            {"visit": "privacy-visit", "lang": "cs"},
            HTTP_USER_AGENT=_HUMAN_UA,
            HTTP_X_FORWARDED_FOR="203.0.113.42",
        )
        visit = SiteVisit.objects.first()
        # ip_hash and ip_only_hash must be hex strings, never the raw IP
        self.assertNotIn("203.0.113.42", visit.ip_hash)
        self.assertNotIn("203.0.113.42", visit.ip_only_hash)
        self.assertTrue(len(visit.ip_hash) == 64)


# ── log_site_visit helper ──────────────────────────────────────────────────────

class LogSiteVisitHelperTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def _make_request(self, ua=_HUMAN_UA, ip="5.6.7.8"):
        req = self.factory.get("/")
        req.META["HTTP_USER_AGENT"] = ua
        req.META["HTTP_X_FORWARDED_FOR"] = ip
        return req

    def test_returns_true_for_human(self):
        req = self._make_request()
        result = log_site_visit(
            req, page_path="/cs/", lang="cs", visit_id="helper-v1", session_id="s1"
        )
        self.assertTrue(result)
        self.assertEqual(SiteVisit.objects.count(), 1)

    def test_returns_false_on_duplicate(self):
        req = self._make_request()
        log_site_visit(req, page_path="/cs/", lang="cs", visit_id="dup-v2", session_id="s1")
        result = log_site_visit(req, page_path="/cs/", lang="cs", visit_id="dup-v2", session_id="s1")
        self.assertFalse(result)
        self.assertEqual(SiteVisit.objects.count(), 1)

    def test_bot_visit_stored_with_flag(self):
        """log_site_visit stores bots too — the view filters them out early."""
        req = self._make_request(ua=_BOT_UA)
        log_site_visit(req, page_path="/", lang="cs", visit_id="bot-v1", session_id="b1")
        visit = SiteVisit.objects.first()
        self.assertIsNotNone(visit)
        self.assertTrue(visit.is_bot)
