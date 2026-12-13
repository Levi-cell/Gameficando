from django.conf import settings
from django.urls import include, path

from accounts import views

urlpatterns = [
    path("accounts/", views.profile, name="profile"),
    path("accounts/session/", views.session_status, name="account_session"),
    path("accounts/connect-google/", views.connect_google, name="connect_google"),
    path("accounts/google/login/", views.google_start, name="google_start"),
    path("accounts/", include("allauth.urls")),
]

# The static catalog stays accessible offline. In production the web server
# serves only these public paths and proxies /accounts/ to Django.
if settings.DEBUG:
    urlpatterns.append(path("", include("aden.catalog")))
