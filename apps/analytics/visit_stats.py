"""Visit counters for admin dashboards."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from django.db.models import QuerySet

from .models import SiteVisit

AUDIENCE_HUMANS = "humans"
AUDIENCE_BOTS = "bots"
AUDIENCE_ALL = "all"


class VisitCounts(TypedDict):
    page_views: int
    unique_visitors: int


def filter_visits_by_audience(qs: "QuerySet[SiteVisit]", audience: str) -> "QuerySet[SiteVisit]":
    if audience == AUDIENCE_BOTS:
        return qs.filter(is_bot=True)
    if audience == AUDIENCE_ALL:
        return qs
    return qs.filter(is_bot=False)


def count_visits(
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    audience: str = AUDIENCE_HUMANS,
) -> VisitCounts:
    qs = SiteVisit.objects.filter(visited_at__gte=start, visited_at__lt=end)
    qs = filter_visits_by_audience(qs, audience)
    unique = (
        qs.exclude(session_id="").values("session_id").distinct().count()
        if qs.exists()
        else 0
    )
    return VisitCounts(page_views=qs.count(), unique_visitors=unique)
