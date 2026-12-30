from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def healthz(request):
    """Lightweight check used by the hosting platform."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", healthz, name="healthz"),
    path("", include("apps.accounts.urls")),
    path("", include("apps.tickets.urls")),
]
