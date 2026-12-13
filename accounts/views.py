import secrets
import time

from allauth.account.internal.flows.reauthentication import reauthenticate_by_password
from allauth.core import ratelimit
from allauth.socialaccount.adapter import get_adapter
from allauth.socialaccount.models import SocialAccount
from allauth.socialaccount.providers.base import AuthProcess
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST, require_safe

from .forms import ConnectForm
from .navigation import catalog_destination, sign_in_url


def catalog_return(request):
    # Only the catalog and its deep links are valid return destinations.
    return catalog_destination(request.POST.get("next") or request.GET.get("next"))


def auth_context(request):
    return {"google_enabled": settings.GOOGLE_LOGIN_ENABLED, "catalog_url": catalog_return(request)}


@require_safe
def catalog_access(request):
    """Nginx auth_request must never see a redirect or an anonymous 200."""
    if request.user.is_authenticated:
        return HttpResponse(status=204)
    # Forward only catalog links, never an arbitrary URL or a data file.
    original = request.headers.get("X-Original-URI", "")
    response = HttpResponse(status=401)
    response["X-Aden-Login"] = sign_in_url(original if len(original) <= 1024 else "/")
    return response


@require_GET
def session_status(request):
    return JsonResponse({"authenticated": request.user.is_authenticated})


def has_google(user):
    return SocialAccount.objects.filter(user=user, provider="google").exists()


@login_required
@require_GET
def profile(request):
    return render(request, "account/profile.html", {"google_connected": has_google(request.user),
                                                     "form": ConnectForm()})


@require_POST
def google_start(request):
    if request.user.is_authenticated:
        return redirect("profile")
    provider = get_adapter(request).get_provider(request, "google")
    return provider.redirect(request, process=AuthProcess.LOGIN, next_url=catalog_return(request),
                             data={"signup": request.POST.get("intent") == "signup"})


@sensitive_post_parameters("password")
@login_required
@require_POST
def connect_google(request):
    if not request.user.has_usable_password() or has_google(request.user):
        return redirect("profile")
    limited = ratelimit.consume_or_429(request, action="reauthenticate", user=request.user)
    if limited:
        return limited
    form = ConnectForm(request.POST)
    if form.is_valid():
        if request.user.check_password(form.cleaned_data["password"]):
            reauthenticate_by_password(request)
            nonce = secrets.token_urlsafe(32)
            request.session["aden_link"] = {
                "nonce": nonce, "issued": time.time(), "user": request.user.pk,
                "session": request.session.session_key, "hash": request.user.get_session_auth_hash(),
            }
            provider = get_adapter(request).get_provider(request, "google")
            return provider.redirect(request, process=AuthProcess.CONNECT, next_url=reverse("profile"),
                                     data={"aden_link": nonce})
        form.add_error("password", "Check your current password and try again.")
    return render(request, "account/profile.html", {"form": form, "google_connected": False})
