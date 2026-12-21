"""Admin for site-visit analytics."""

from __future__ import annotations

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.unfold_admin import BDModelAdmin
from apps.booking.click_stats import format_page_path

from .models import SiteVisit
from .visit_stats import AUDIENCE_HUMANS, AUDIENCE_BOTS, AUDIENCE_ALL, count_visits


@admin.register(SiteVisit)
class SiteVisitAdmin(BDModelAdmin):
    list_display = (
        "visited_at_local",
        "page_display",
        "lang",
        "is_bot_display",
    )
    list_filter = ("is_bot", "lang")
    date_hierarchy = "visited_at"
    search_fields = ("page_path", "visit_id", "session_id", "lang")
    readonly_fields = (
        "visited_at",
        "page_path",
        "lang",
        "visit_id",
        "session_id",
        "ip_hash",
        "ip_only_hash",
        "is_bot",
    )

    @admin.display(description=_("Time (Prague)"), ordering="visited_at")
    def visited_at_local(self, obj: SiteVisit) -> str:
        from django.utils import timezone

        return timezone.localtime(obj.visited_at).strftime("%d.%m.%Y %H:%M:%S")

    @admin.display(description=_("Page"))
    def page_display(self, obj: SiteVisit) -> str:
        return format_page_path(obj.page_path)

    @admin.display(description=_("Bot"), boolean=True, ordering="is_bot")
    def is_bot_display(self, obj: SiteVisit) -> bool:
        return obj.is_bot

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object | None = None) -> bool:
        return False

    def has_delete_permission(self, request: object, obj: object | None = None) -> bool:
        return getattr(request, "user", None) and request.user.is_superuser
