"""The "Sumnjiv oglas? Javi nam" form and its thank-you page.

Public pages: the form shows only the report's public title, and the
thank-you and "too many" pages name no report at all, so none of them can
tell anything about a report or its poster.
"""

from http import HTTPStatus

from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from core.net import client_ip
from reports.public import public_queryset, to_public

from . import services
from .forms import FlagForm


@require_http_methods(["GET", "POST"])
def flag(request, public_id: str):
    report = public_queryset().filter(public_id=public_id).first()
    if report is None:
        raise Http404
    form = FlagForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            try:
                services.submit(
                    report,
                    reason=form.cleaned_data["reason"],
                    note=form.cleaned_data["note"],
                    ip=client_ip(request),
                )
            except services.TooManyFlags:
                return render(
                    request, "flags/rate_limited.html", status=HTTPStatus.TOO_MANY_REQUESTS
                )
            return redirect("flags:thanks")
        if form.is_honeypot_hit:
            return redirect("flags:thanks")
    return render(
        request,
        "flags/flag.html",
        {"report": to_public(report), "form": form},
        status=HTTPStatus.BAD_REQUEST if form.is_bound else HTTPStatus.OK,
    )


@require_GET
def thanks(request):
    return render(request, "flags/thanks.html")
