from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers


class AccountRoutes:
    """Keep allauth's URL names available without exposing unused account tools."""

    routes = {
        "profile", "account_session", "catalog_access", "account_login", "account_logout", "account_signup",
        "account_inactive", "google_start", "google_callback", "connect_google",
        "socialaccount_login_cancelled", "socialaccount_login_error",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path_info.startswith("/accounts/"):
            add_never_cache_headers(response)
        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.path_info.startswith("/accounts/"):
            return None
        route = request.resolver_match.url_name
        if route == "socialaccount_signup":
            messages.error(request, "Sign in with your email and connect Google from your account.")
            return redirect("account_login")
        if route not in self.routes:
            raise Http404
        if route in {"google_start", "google_callback", "connect_google"} and not settings.GOOGLE_LOGIN_ENABLED:
            messages.info(request, "Google sign-in is unavailable. You can use email and password.")
            return redirect("profile" if request.user.is_authenticated else "account_login")
        return None
