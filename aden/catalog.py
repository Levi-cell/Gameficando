"""Local catalog routes. Expose only the same resources as the static site."""
from django.conf import settings
from django.urls import path, re_path
from django.views.static import serve

root = settings.BASE_DIR
urlpatterns = [
    path("", serve, {"path": "index.html", "document_root": root}),
    re_path(r"^(?P<path>index\.html|biblioteca\.(?:js|css))$", serve, {"document_root": root}),
]
for folder in ("assets", "data", "acervo"):
    urlpatterns.append(path(f"{folder}/<path:path>", serve, {"document_root": root / folder}))
