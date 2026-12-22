"""Enrutamiento principal de De Taza en Taza."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "De Taza en Taza | Administracion"
admin.site.site_title = "De Taza en Taza"
admin.site.index_title = "Gestion de agenda, galeria y contenido"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("landing.urls")),
]

if settings.DEBUG and not settings.USE_CLOUDINARY:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
