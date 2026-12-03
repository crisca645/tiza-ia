from django.urls import include, path

from consultas.admin import tiza_admin_site

urlpatterns = [
    path("admin/", tiza_admin_site.urls),
    path("", include("consultas.urls")),
]
