"""Public read-only views: anyone can open these.

They work only with reports.public.PublicReport objects. Do not import
``contacts`` here (except contacts.disclosure, below) and do not pass Report
model instances to templates. Whether a poster accepts messages comes from
messaging.services.accepts_messages(), which returns a plain bool; the phone
number a poster chose to show comes from contacts.disclosure.public_phone(),
which returns a PublicPhone or None, and only the report page and the poster
ask for it.
"""

from http import HTTPStatus

from django.conf import settings
from django.contrib import messages
from django.core.cache import caches
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef
from django.http import Http404, HttpResponse, HttpResponseNotModified, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_GET, require_safe
from django.views.decorators.vary import vary_on_headers

from adapters.maps import map_config, tile_source
from contacts.disclosure import public_phone
from core.dates import SECONDS_PER_DAY
from core.languages import leave_out_twin
from core.links import absolute
from core.search_engines import mark_indexable, open_to_search_engines
from core.site_donation import host_of
from messaging import advice
from messaging.forms import ContactForm
from messaging.models import Role
from messaging.services import accepts_messages

from . import codes, home_count, ownership, share_card, wording
from .donations import grouped
from .forms import RADIUS_CHOICES, ReportFilterForm
from .models import Photo, Report, Status
from .public import poster_url, public_queryset, staff_preview_queryset, to_public
from .search_plan import current_stage, shown_plan
from .sharing import cut, file_name, image_alt, offered, share_context

GEOJSON_LIMIT = 500
POSTER_DESCRIPTION_LIMIT = 240
# A short code shared by more reports than this lists only the first ones.
CODE_MATCHES = 24
# Link previews and shares fetch the image again after this; the ETag makes
# that cheap when nothing changed.
SHARE_IMAGE_MAX_AGE = 600
REPORTS_PER_PAGE = 24
# Recent reports in the home page's strip.
HOME_RECENT_COUNT = 6
# Two rows are enough to tell one match from several.
ROWS_TO_TELL_ONE = 2
# The blank border around the poster's QR code, in modules: the QR standard's quiet zone.
QR_QUIET_ZONE = 4


@require_safe
def _being_checked(request):
    """The "being checked" 404: nothing of the report, its id included, so
    the language links lead to the home pages, not to the report's twin."""
    leave_out_twin(request)
    return render(request, "reports/being_checked.html", status=HTTPStatus.NOT_FOUND)


@open_to_search_engines
def home(request):
    # Reports with a photo first: the strip is the home page's picture of the site.
    with_photo = Exists(Photo.objects.filter(report=OuterRef("pk")))
    latest = public_queryset().currently_active().order_by(with_photo.desc(), "-event_at", "-id")
    recent = [to_public(r) for r in latest[:HOME_RECENT_COUNT]]
    return render(
        request, "reports/home.html", {"recent": recent, "home_count": home_count.shown_total()}
    )


@require_safe
def detail(request, public_id: str):
    report = public_queryset().filter(public_id=public_id).first()
    # Staff see a hidden or checked report as visitors saw it, under a banner.
    staff_preview = report is None and request.user.has_perm("reports.view_report")
    if staff_preview:
        report = staff_preview_queryset().filter(public_id=public_id).first()
    if report is None:
        if Report.objects.filter(public_id=public_id, status=Status.REVIEW).exists():
            # Being checked after flags: say so (people scanning a poster must
            # not think the animal is home), with nothing of the report.
            return _being_checked(request)
        raise Http404
    public = to_public(report, public_phone=public_phone(report))
    is_owner = ownership.has_cookie_access(request, public_id)
    poster = poster_url(public_id, public.status, public.report_type, is_dead=public.is_dead)
    # Just posted (views_post.create tags its message): sharing goes first.
    posted_lines = [str(m) for m in messages.get_messages(request) if "posted" in m.extra_tags]
    just_posted = is_owner and bool(posted_lines)
    # The owner of an active lost cat or dog report sees the search plan,
    # opened at today's part as on the manage page.
    plan = shown_plan(public.status, public.report_type, public.species) if is_owner else None
    page_sharing = share_context(public)
    # The share block is shown on an active report only (detail.html).
    share_local, share_english = (
        offered(page_sharing, lambda: share_context(to_public(report)))
        if public.status == Status.ACTIVE
        else (page_sharing, None)
    )
    response = render(
        request,
        "reports/detail.html",
        {
            "report": public,
            **page_sharing,
            "share_local": share_local,
            "share_english": share_english,
            "is_owner": is_owner,
            "staff_preview": staff_preview,
            "just_posted": just_posted,
            "posted_lines": posted_lines,
            # The finder of an active found report sees what to do now.
            "plan": plan,
            "plan_stage": plan and current_stage(plan, (timezone.now() - report.created_at).days),
            "finder_steps": is_owner and public.is_active and _has_finder_steps(public),
            "poster_url": poster,
            "map_config": map_config(),
            "grid_meters": settings.PUBLIC_GRID_METERS,
            # A plain bool: whether the poster accepts messages through the site.
            "accepting": accepts_messages(report),
            "form": ContactForm(),
            # The writer is on the other side of the report (messaging/advice.py).
            "contact_safety": advice.safety_lines(Role.SENDER, report.kind),
        },
    )
    # Being found is what an active report is for; an ended one is history
    # (core/search_engines.py). Never a staff preview: it is not public.
    if public.is_active and not staff_preview:
        mark_indexable(request, response)
    return response


@require_safe
def share_image(request, public_id: str, kind: str = share_card.POST):
    """One of the three share images (reports/share_card.py), drawn on request.

    Served for every publicly visible report, like its page, so link previews
    of a resolved or expired report keep a picture; the image then names the
    status. Hidden and deleted reports answer 404. The ETag changes whenever
    anything drawn on the image changes; the download name is made from
    public details (reports/sharing.py).
    """
    report = public_queryset().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    public = to_public(report)
    etag = share_card.etag(public, kind)
    if etag in [t.strip() for t in request.headers.get("If-None-Match", "").split(",")]:
        response = HttpResponseNotModified()
    else:
        # Drawing takes a noticeable share of a CPU, so a burst of requests
        # for one image (a shared link going round) draws it once per process.
        images = caches["share_images"]
        image = images.get(etag)
        is_whole = True
        if image is None:
            image, is_whole = share_card.render(public, kind)
            if is_whole:
                images.set(etag, image)
        response = HttpResponse(image, content_type="image/jpeg")
        response["Content-Disposition"] = f'inline; filename="{file_name(public, kind)}"'
        if not is_whole:
            # Drawn without a photo that could not be read: kept nowhere, and
            # no ETag, so the photo is back as soon as its file is.
            response["Cache-Control"] = "no-store"
            return response
    response["ETag"] = etag
    response["Cache-Control"] = f"public, max-age={SHARE_IMAGE_MAX_AGE}"
    return response


@require_safe
@vary_on_headers("User-Agent")  # templates/_in_app_line.html
def image_page(request, public_id: str, kind: str = share_card.POST):
    """A page with one share image, a download link and what to do when
    downloads are blocked (in-app browsers): press and hold the picture."""
    report = public_queryset().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    public = to_public(report)
    name = "story_image" if kind == share_card.STORY else "share_image"
    return render(
        request,
        "reports/image_page.html",
        {
            "report": public,
            "kind": kind,
            "image_url": reverse(f"reports:{name}", args=[public_id]),
            "image_size": share_card.SIZES[kind],
            "file_name": file_name(public, kind),
            "image_alt": image_alt(public),
        },
    )


@require_safe
def short_code(request, code: str):
    """The short address typed from an image or a poster (reports/codes.py).

    One public report whose id starts with the code: redirect to it. Several:
    list them (public ones only). None, but exactly one report being checked
    after flags, and the code is the printed six letters or the whole id
    (the QR code): the same "being checked" page as its full address, so a
    neighbour who scans the poster does not read "removed" and stop looking.
    Otherwise the general not-found page, so nothing about hidden or deleted
    reports shows and a checked id cannot be walked letter by letter.
    """
    found = list(public_queryset().filter(public_id__startswith=code.lower())[: CODE_MATCHES + 1])
    if not found and not codes.may_say_being_checked(code):
        raise Http404
    if not found:
        checked = Report.objects.filter(public_id__startswith=code.lower(), status=Status.REVIEW)
        # Among public and checked reports together the checked one is the only match.
        if checked[:ROWS_TO_TELL_ONE].count() == 1:
            return _being_checked(request)
        raise Http404
    if len(found) == 1:
        return redirect(to_public(found[0]).url)
    return render(
        request,
        "reports/code_matches.html",
        {"code": code.upper(), "reports": [to_public(r) for r in found[:CODE_MATCHES]]},
    )


def _has_finder_steps(public) -> bool:
    """The finder's "What now?" box: a found report, or any report of an
    animal that is no longer alive (reports/_finder_steps.html)."""
    return public.report_type == "found" or public.is_dead


@require_safe
def poster(request, public_id: str):
    """A printable A4 poster: photo, a few public facts and a QR code to the
    report page, and the poster's phone number only if they chose to show it.
    No address: the report page's contact form is the other way to reach them."""
    report = public_queryset().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    public = to_public(report, public_phone=public_phone(report))
    if public.is_dead:
        # Not even a redirect: no poster of an animal that is no longer alive.
        raise Http404
    if not poster_url(public_id, public.status, public.report_type, is_dead=False):
        return redirect(public.url)
    url = absolute(public.url)
    qr = codes.qr_code(public_id)
    return render(
        request,
        "reports/poster.html",
        {
            "report": public,
            "headline": public.headline.upper(),
            "poster_question": wording.poster_question(public.species, public.sex),
            "poster_tip": wording.poster_tip(public.species, public.sex),
            "report_url": url,
            # The short address to type (reports/codes.py): the full one is in the QR code.
            "report_url_short": codes.typed_address(public_id),
            "description": cut(" ".join(public.description.split()), POSTER_DESCRIPTION_LIMIT),
            # Our own address rendered by segno: no user text reaches this markup.
            "qr_svg": mark_safe(qr.svg_inline(border=QR_QUIET_ZONE, omitsize=True)),  # noqa: S308
        },
    )


def _filtered(request):
    form = ReportFilterForm(request.GET or None)
    qs = form.filter(public_queryset()) if request.GET else public_queryset().currently_active()
    return form, qs


@require_safe
@open_to_search_engines
def report_list(request):
    form, qs = _filtered(request)
    page = Paginator(qs, REPORTS_PER_PAGE).get_page(request.GET.get("stranica"))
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


@require_safe
@open_to_search_engines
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


@require_safe
@open_to_search_engines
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
            "flag_days": settings.FLAG_RETENTION_DAYS,
            "sign_in_days": settings.AXES_LOG_RETENTION_DAYS,
            "cookie_days": settings.OWNER_COOKIE_MAX_AGE // SECONDS_PER_DAY,
            "fundraisers": settings.FUNDRAISING,
            "tile_host": tile_source(settings.MAP_TILE_URL).split("://", 1)[1],
        },
    )


@require_safe
@open_to_search_engines
def about(request):
    return render(request, "reports/about.html", {"home_count": home_count.shown_total()})


@require_safe
@open_to_search_engines
def support(request):
    """Donations to the person who runs the site; a 404 until DONATION_* are set."""
    if not settings.SUPPORT_PAGE_VISIBLE:
        raise Http404
    return render(
        request,
        "reports/support.html",
        {
            "donation_url": settings.DONATION_URL,
            "donation_host": host_of(settings.DONATION_URL),
            "donation_iban": settings.DONATION_IBAN,
            "donation_iban_grouped": grouped(settings.DONATION_IBAN),
            "donation_recipient": settings.DONATION_RECIPIENT,
        },
    )
