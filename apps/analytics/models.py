"""Page-visit analytics for black-diamond.cz."""

from __future__ import annotations

from django.db import models
from django.utils.translation import gettext_lazy as _


class SiteVisit(models.Model):
    """One row per page-load (enter), including bounces."""

    visited_at = models.DateTimeField(_("Visited at"), auto_now_add=True, db_index=True)
    page_path = models.CharField(_("Page path"), max_length=300, blank=True)
    # lang, visit_id, session_id and ip_only_hash are written but rarely
    # looked up individually — no single-column index to keep storage lean.
    # Distinct sessions per period use the (visited_at, session_id) composite.
    lang = models.CharField(_("Language"), max_length=5, blank=True)
    visit_id = models.CharField(_("Page view ID"), max_length=64, blank=True)
    session_id = models.CharField(_("Session ID"), max_length=64, blank=True)
    ip_hash = models.CharField(_("IP hash"), max_length=64, blank=True)
    ip_only_hash = models.CharField(_("IP-only hash"), max_length=64, blank=True)
    is_bot = models.BooleanField(_("Bot traffic"), default=False, db_index=True)

    class Meta:
        verbose_name = _("Site visit")
        verbose_name_plural = _("Site visits")
        ordering = ("-visited_at",)
        indexes = [
            models.Index(fields=["visited_at", "is_bot"]),
            models.Index(fields=["visited_at", "session_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.page_path or '/'} @ {self.visited_at:%Y-%m-%d %H:%M}"
