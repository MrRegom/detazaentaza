"""Pantallas de estadísticas, clientas y entrega de kits."""
from urllib.parse import quote

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from . import estadisticas, estadisticas_excel
from .models import Inscripcion
from .views import _staff_required
from .views_inscripciones import _contexto, _wa


def _pagina(request, plantilla, **extra):
    return render(request, plantilla, _contexto(active_tab="estadisticas", **extra))


def _con_enlace(ficha, texto):
    ficha["enlace_wa"] = _wa(ficha["whatsapp"], texto) if ficha["whatsapp"] else (
        f"mailto:{ficha['email']}?body={quote(texto)}" if ficha["email"] else ""
    )
    return ficha


@_staff_required
@require_GET
def panel_estadisticas(request):
    periodo = request.GET.get("periodo")
    if periodo not in estadisticas.PERIODOS:
        periodo = "12m"
    es_ejemplo = request.GET.get("ejemplo") == "1"
    datos = estadisticas.resumen(periodo, estadisticas.ejemplo() if es_ejemplo else None)
    if es_ejemplo:
        datos["por_invitar"] = []
    for c in datos["por_invitar"]:
        _con_enlace(c, f"Hola {c['nombre'].split()[0]}! Te echamos de menos en De Taza en Taza 🌷")
    return _pagina(
        request, "panel/estadisticas.html", periodo=periodo, d=datos, ejemplo=es_ejemplo,
        periodos=[(k, v[0]) for k, v in estadisticas.PERIODOS.items()], kits=[] if es_ejemplo else estadisticas.kits(),
    )


@_staff_required
@require_GET
def panel_estadisticas_excel(request):
    periodo = request.GET.get("periodo")
    if periodo not in estadisticas.PERIODOS:
        periodo = "12m"
    respuesta = HttpResponse(
        estadisticas_excel.informe(periodo),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    respuesta["Content-Disposition"] = f'attachment; filename="informe-de-taza-{timezone.localdate():%Y-%m-%d}.xlsx"'
    return respuesta


@_staff_required
@require_GET
def panel_clientas(request):
    q = request.GET.get("q", "").strip().lower()
    fichas = estadisticas.clientas()
    if q:
        fichas = [
            c for c in fichas
            if any(q in f"{p.nombre} {p.email} {p.whatsapp}".lower() for p in c["historial"])
        ]
    fichas.sort(key=lambda c: (-c["visitas"], -c["total"], c["nombre"].lower()))
    return _pagina(request, "panel/clientas.html", fichas=fichas, q=request.GET.get("q", ""))


@_staff_required
@require_GET
def panel_clienta(request, pk):
    for ficha in estadisticas.clientas():
        if any(p.pk == pk for p in ficha["historial"]):
            _con_enlace(ficha, f"Hola {ficha['nombre'].split()[0]}!")
            return _pagina(request, "panel/clienta.html", c=ficha)
    raise Http404


@_staff_required
@require_POST
def panel_kit(request, pk):
    persona = get_object_or_404(Inscripcion, pk=pk)
    persona.kit_entregado = None if persona.kit_entregado else timezone.now()
    persona.save(update_fields=["kit_entregado"])
    volver = request.POST.get("volver", "")
    if not url_has_allowed_host_and_scheme(volver, {request.get_host()}, request.is_secure()):
        volver = reverse("landing:panel_estadisticas")
    return redirect(f"{volver}#kit-{pk}")
