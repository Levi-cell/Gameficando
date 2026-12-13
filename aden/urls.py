from django.conf import settings
from django.urls import include, path

from accounts import views

urlpatterns = [
    path("accounts/", views.profile, name="profile"),
    path("accounts/catalog-access/", views.catalog_access, name="catalog_access"),
    path("accounts/session/", views.session_status, name="account_session"),
    path("accounts/connect-google/", views.connect_google, name="connect_google"),
    path("accounts/google/login/", views.google_start, name="google_start"),
    path("accounts/", include("allauth.urls")),
]

# In production Nginx checks catalog_access before serving the private files.
if settings.DEBUG:
    urlpatterns.append(path("", include("aden.catalog")))
