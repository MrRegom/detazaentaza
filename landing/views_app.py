"""El panel como app instalable: manifiesto, servicio en segundo plano y alertas."""
import json

from django.http import HttpResponse, JsonResponse
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import avisos
from .models import Dispositivo
from .views import _staff_required


@require_GET
def manifiesto(request):
    iconos = [
        {"src": static(f"img/app/icon-{t}.png"), "sizes": f"{t}x{t}", "type": "image/png", "purpose": uso}
        for t in (192, 512)
        for uso in ("any", "maskable")
    ]
    return JsonResponse(
        {
            "name": "De Taza en Taza · Panel",
            "short_name": "De Taza",
            "lang": "es",
            "start_url": reverse("landing:panel_dashboard"),
            "scope": "/panel/",
            "display": "standalone",
            "background_color": "#fb9283",
            "theme_color": "#f2f2f7",
            "icons": iconos,
        },
        content_type="application/manifest+json",
    )


SERVICIO = """self.addEventListener("push", function (event) {
  var d = event.data ? event.data.json() : {};
  event.waitUntil(self.registration.showNotification(d.titulo || "De Taza en Taza", {
    body: d.texto || "", icon: ICONO, data: { url: d.url || "/panel/" }
  }));
});
self.addEventListener("notificationclick", function (event) {
  event.notification.close();
  event.waitUntil(clients.openWindow(event.notification.data.url));
});
"""


@require_GET
@never_cache
def servicio(request):
    codigo = f"var ICONO = {json.dumps(static('img/app/icon-192.png'))};\n{SERVICIO}"
    return HttpResponse(codigo, content_type="text/javascript")


def _datos(request) -> dict:
    try:
        datos = json.loads(request.body)
    except ValueError:
        return {}
    return datos if isinstance(datos, dict) else {}


@_staff_required
@require_POST
def suscribir(request):
    datos = _datos(request)
    llaves = datos.get("keys") or {}
    endpoint, p256dh, auth = str(datos.get("endpoint", "")), llaves.get("p256dh"), llaves.get("auth")
    if not (endpoint.startswith("https://") and len(endpoint) <= 600 and p256dh and auth):
        return JsonResponse({"ok": False}, status=400)
    Dispositivo.objects.update_or_create(
        endpoint=endpoint,
        defaults={"usuario": request.user, "p256dh": str(p256dh)[:120], "auth": str(auth)[:40]},
    )
    return JsonResponse({"ok": True})


@_staff_required
@require_POST
def probar(request):
    propios = Dispositivo.objects.filter(usuario=request.user, endpoint=_datos(request).get("endpoint", ""))
    enviados = avisos.avisar("Alertas activadas", "Así te avisaremos cada nueva inscripción.", dispositivos=propios)
    return JsonResponse({"ok": bool(enviados)})
