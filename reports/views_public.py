"""Public read-only views: anyone can open these.

They work only with reports.public.PublicReport objects. Do not import
``contacts`` here and do not pass Report model instances to templates.
Whether a poster accepts messages comes from
messaging.services.accepts_messages(), which returns a plain bool.
"""

import segno
from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET

from adapters.maps import map_config
from messaging.forms import ContactForm
from messaging.services import accepts_messages

from . import ownership
from .forms import RADIUS_CHOICES, ReportFilterForm
from .models import ReportType, Status
from .public import PublicReport, public_queryset, to_public
from .search_plan import plan_for

GEOJSON_LIMIT = 500


@require_GET
def home(request):
    recent = [to_public(r) for r in public_queryset().currently_active()[:6]]
    return render(request, "reports/home.html", {"recent": recent})


@require_GET
def detail(request, public_id: str):
    report = public_queryset().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    public = to_public(report)
    share_url = _absolute(public.url)
    is_owner = ownership.has_cookie_access(request, public_id)
    can_poster = _can_poster(public)
    return render(
        request,
        "reports/detail.html",
        {
            "report": public,
            "share_url": share_url,
            "share_text": _share_text(public),
            "share_image": _absolute(public.cover.url) if public.cover else "",
            "can_poster": can_poster,
            "is_owner": is_owner,
            # The owner of an active lost cat or dog report sees the search plan.
            "plan": (
                plan_for(public.report_type, public.species)
                if is_owner and public.status == Status.ACTIVE
                else None
            ),
            "poster_url": reverse("reports:poster", args=[public_id]) if can_poster else "",
            "map_config": map_config(),
            "grid_meters": settings.PUBLIC_GRID_METERS,
            # A plain bool: whether the poster accepts messages through the site.
            "accepting": accepts_messages(report),
            "form": ContactForm(),
        },
    )


def _absolute(path: str) -> str:
    """A full address for links that leave the site (QR code, share previews)."""
    return path if "://" in path else f"{settings.SITE_URL}{path}"


def _share_text(report: PublicReport) -> str:
    """One public line for share previews and prewritten posts."""
    who = report.name or report.species_label
    text = f"{report.report_type_label}: {who}"
    if report.name:
        text += f" ({report.species_label.lower()})"
    if report.area_name:
        text += f", {report.area_name}"
    return text + ". " + _("Have you seen this animal? Write through the site.")


def _can_poster(report: PublicReport) -> bool:
    """Posters are for active lost and found reports: the ones looking for a person."""
    return report.status == Status.ACTIVE and report.report_type in (
        ReportType.LOST,
        ReportType.FOUND,
    )


@require_GET
def poster(request, public_id: str):
    """A printable A4 poster: photo, a few public facts and a QR code to the
    report page. No phone number or address: the report page's contact form is
    the way to reach the poster."""
    report = public_queryset().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    public = to_public(report)
    if not _can_poster(public):
        return redirect(public.url)
    url = _absolute(public.url)
    qr = segno.make(url, error="m")
    return render(
        request,
        "reports/poster.html",
        {
            "report": public,
            "report_url": url,
            "report_url_short": url.split("://", 1)[-1],
            # Our own address rendered by segno: no user text reaches this markup.
            "qr_svg": mark_safe(qr.svg_inline(border=2, omitsize=True)),  # noqa: S308
        },
    )


def _filtered(request):
    form = ReportFilterForm(request.GET or None)
    qs = form.filter(public_queryset()) if request.GET else public_queryset().currently_active()
    return form, qs


@require_GET
def report_list(request):
    form, qs = _filtered(request)
    page = Paginator(qs, 24).get_page(request.GET.get("stranica"))
    query = request.GET.copy()
    query.pop("stranica", None)
    return render(
        request,
        "reports/list.html",
        {
            "form": form,
            "page": page,
            "reports": [to_public(r) for r in page.object_list],
            "query": query.urlencode(),
            "map_config": map_config(),
            "radius_choices": RADIUS_CHOICES,
            "near": form.near_point is not None,
        },
    )


@require_GET
def report_map(request):
    form, _qs = _filtered(request)
    return render(
        request,
        "reports/map.html",
        {"form": form, "query": request.GET.urlencode(), "map_config": map_config()},
    )


@require_GET
def report_geojson(request):
    _form, qs = _filtered(request)
    features = [to_public(r).as_geojson_feature() for r in qs[:GEOJSON_LIMIT]]
    return JsonResponse({"type": "FeatureCollection", "features": features})


@require_GET
def privacy(request):
    return render(
        request,
        "reports/privacy.html",
        {
            "grid_meters": settings.PUBLIC_GRID_METERS,
            "expiry_days": settings.REPORT_EXPIRY_DAYS,
            "message_days": settings.MESSAGE_RETENTION_DAYS,
            "contact_days": settings.CONTACT_RETENTION_DAYS,
            "alert_unconfirmed_days": settings.ALERT_UNCONFIRMED_DAYS,
        },
    )
