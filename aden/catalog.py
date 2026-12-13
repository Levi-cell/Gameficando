"""Development server equivalent of the production catalog access rules."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.urls import path, re_path
from django.views.decorators.cache import never_cache
from django.views.static import serve

root = settings.BASE_DIR
private_file = never_cache(login_required(serve, redirect_field_name=None))

urlpatterns = [
    # Public resources needed to render the sign-in and registration screens.
    re_path(r"^(?P<path>biblioteca\.css|assets/(?:accounts\.(?:css|js)|aden-sigil\.svg|aden\.webp))$",
            serve, {"document_root": root}),
    path("", never_cache(login_required(serve)), {"path": "index.html", "document_root": root}),
    re_path(r"^(?P<path>index\.html|biblioteca\.js)$", private_file, {"document_root": root}),
]
for folder in ("assets", "data", "acervo"):
    urlpatterns.append(path(f"{folder}/<path:path>", private_file, {"document_root": root / folder}))
