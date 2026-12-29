"""Inscripciones: páginas públicas, panel y tarea diaria."""
import secrets
from collections import Counter
from io import BytesIO
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import F, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import avisos, correos, limites
from .forms_inscripciones import (
    CafeForm,
    DatosTransferenciaForm,
    EncuentroForm,
    InscripcionForm,
    PlazosForm,
)
from .models import (
    Encuentro,
    Inscripcion,
    SiteConfiguration,
    Workshop,
    sincronizar_encuentro,
)
from .views import _staff_required

Estado = Inscripcion.Estado


def _wa(numero: str, texto: str) -> str:
    return f"https://wa.me/{numero}?text={quote(texto)}"


def _valor(encuentro, tipo) -> int:
    return encuentro.precio_antigua if tipo == Inscripcion.Tipo.ANTIGUA else encuentro.precio_nueva


# ---------- público ----------

@never_cache
@require_GET
def inscribir_taller(request, pk):
    """Enlace de la tarjeta de un taller: lleva a su inscripción o lista de espera."""
    taller = get_object_or_404(
        Workshop.objects.exclude(status=Workshop.Status.DRAFT), pk=pk, is_featured_on_landing=True
    )
    encuentro = sincronizar_encuentro(taller)
    if encuentro is None:
        return redirect("landing:home")
    return redirect("landing:inscribirse", pk=encuentro.pk)

@never_cache
@require_http_methods(["GET", "POST"])
def inscribirse(request, pk):
    encuentro = get_object_or_404(Encuentro, pk=pk, publicado=True)
    with transaction.atomic():
        if request.method == "POST":
            # Bloquea el encuentro: dos personas a la vez no pueden tomar el último cupo.
            encuentro = Encuentro.objects.select_for_update().get(pk=pk)
        estado = encuentro.estado_publico
        form = inscripcion = None
        if estado != "cerrado":
            en_espera = estado in ("agotado", "proximo")
            form = InscripcionForm(request.POST or None, encuentro=encuentro, en_espera=en_espera)
            if request.method == "POST" and form.is_valid():
                if form.cleaned_data["sitio_web"]:
                    return redirect("landing:home")
                correo = form.cleaned_data["email"]
                if limites.demasiadas_inscripciones(request, correo):
                    form.add_error(None, "Recibimos varias inscripciones seguidas. "
                                   "Prueba en una hora o escríbenos por WhatsApp.")
                else:
                    inscripcion = form.save(commit=False)
                    inscripcion.encuentro = encuentro
                    inscripcion.monto = 0 if en_espera else _valor(encuentro, inscripcion.tipo)
                    inscripcion.estado = Estado.ESPERA if en_espera else Estado.PENDIENTE
                    if not en_espera:
                        inscripcion.reservar()
                    inscripcion.save()
                    limites.anotar_inscripcion(request, correo)
    if inscripcion:  # el correo sale con el cupo ya guardado
        correos.enviar("recibida", inscripcion)
        avisos.avisar_inscripcion(inscripcion)
        return redirect("landing:inscripcion_lista", token=inscripcion.token)
    return render(
        request,
        "inscripciones/inscribirse.html",
        {"e": encuentro, "estado": estado, "form": form, "site": SiteConfiguration.get_solo()},
    )


@never_cache
@require_GET
def inscripcion_lista(request, token):
    p = get_object_or_404(Inscripcion, token=token)
    site = SiteConfiguration.get_solo()
    if p.estado == Estado.ESPERA:
        texto = f"Hola Natali! Soy {p.nombre}, quedé en la lista de espera de '{p.encuentro.titulo}'."
    else:
        texto = f"Hola Natali! Soy {p.nombre}, me inscribí en '{p.encuentro.titulo}' y te envío mi comprobante."
    return render(
        request,
        "inscripciones/lista.html",
        {
            "p": p, "e": p.encuentro, "site": site, "correo_activo": settings.CORREO_ACTIVO,
            "enlace_wa": _wa(site.whatsapp_number, texto),
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def cafe(request, token):
    p = get_object_or_404(Inscripcion, token=token, estado=Estado.PAGADA)
    e = p.encuentro
    form = None
    if e.encuesta_abierta:
        form = CafeForm(
            request.POST or None,
            opciones=e.lista_cafe,
            acompanamientos=e.lista_acompanamiento,
            texto_nota=e.texto_nota,
            initial={
                "eleccion": p.cafe_eleccion,
                "acompanamiento": p.cafe_acompanamiento,
                "nota": p.cafe_nota,
            },
        )
        if request.method == "POST" and form.is_valid():
            p.cafe_eleccion = form.cleaned_data.get("eleccion", "")
            p.cafe_acompanamiento = form.cleaned_data.get("acompanamiento", "")
            p.cafe_nota = form.cleaned_data["nota"]
            p.save(update_fields=["cafe_eleccion", "cafe_acompanamiento", "cafe_nota"])
            messages.success(request, "¡Gracias! Guardamos tu respuesta.")
            return redirect("landing:cafe", token=token)
    return render(
        request,
        "inscripciones/cafe.html",
        {"p": p, "e": e, "form": form, "site": SiteConfiguration.get_solo()},
    )


def _es_tarea_autorizada(request) -> bool:
    enviado = request.headers.get("Authorization", "")
    return bool(settings.CRON_SECRET) and secrets.compare_digest(
        enviado.encode(), f"Bearer {settings.CRON_SECRET}".encode()
    )


@require_GET
def tarea_encuesta_cafe(request):
    """La llama Vercel Cron una vez al día."""
    if not _es_tarea_autorizada(request):
        return HttpResponse(status=403)
    correos.procesar_pagos_pendientes()  # respaldo si la tarea de cada hora falla
    return JsonResponse({"enviados": correos.enviar_encuestas_de_manana()})


@require_GET
def tarea_pagos(request):
    """La llama un servicio externo cada hora (el plan de Vercel solo permite una al día)."""
    if not _es_tarea_autorizada(request):
        return HttpResponse(status=403)
    return JsonResponse(correos.procesar_pagos_pendientes())


# ---------- panel ----------

def pagos_por_confirmar() -> list:
    """Pendientes de encuentros que aún no comienzan; primero las que vencen antes."""
    pendientes = list(
        Inscripcion.objects.filter(
            Q(encuentro__fecha_hora__isnull=True) | Q(encuentro__fecha_hora__gt=timezone.now()),
            estado=Estado.PENDIENTE,
        )
        .select_related("encuentro")
        .order_by(F("vence").asc(nulls_last=True), "creada")
    )
    for p in pendientes:
        p.enlace_wa = _enlace_persona(p)
    return pendientes


def proximo_encuentro():
    """El encuentro publicado más cercano, con sus cuentas para la portada del panel."""
    e = (
        Encuentro.objects.filter(publicado=True, fecha_hora__gt=timezone.now())
        .order_by("fecha_hora")
        .first()
    )
    if e:
        cuenta = Counter(e.inscripciones.values_list("estado", flat=True))
        e.pagadas, e.pendientes = cuenta[Estado.PAGADA], cuenta[Estado.PENDIENTE]
        e.en_espera = cuenta[Estado.ESPERA]
    return e


def _contexto(**extra):
    return {
        "site": SiteConfiguration.get_solo(),
        "active_tab": "inscripciones",
        "correo_activo": settings.CORREO_ACTIVO,
        **extra,
    }


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_encuentros(request):
    site = SiteConfiguration.get_solo()
    es_plazos = "guardar_plazos" in request.POST
    datos = DatosTransferenciaForm(None if es_plazos else request.POST or None, instance=site)
    # Instancia aparte: un dato inválido no debe colarse en la página al validar.
    plazos = PlazosForm(
        request.POST if es_plazos else None, instance=SiteConfiguration.get_solo()
    )
    elegido = plazos if es_plazos else datos
    if request.method == "POST" and elegido.is_valid():
        elegido.save()
        messages.success(
            request,
            "Plazos de pago guardados." if es_plazos
            else "Datos de transferencia y condiciones guardados.",
        )
        return redirect("landing:panel_encuentros")
    q = request.GET.get("q", "").strip()
    halladas = []
    if q:
        halladas = list(
            Inscripcion.objects.filter(
                Q(nombre__icontains=q) | Q(email__icontains=q) | Q(whatsapp__icontains=q)
            )
            .select_related("encuentro")
            .order_by("-creada")[:30]
        )
        for p in halladas:
            p.enlace_wa = _enlace_persona(p)
    return render(
        request,
        "panel/encuentro_list.html",
        _contexto(
            encuentros=Encuentro.objects.all(), datos=datos, plazos=plazos,
            q=q, halladas=halladas, por_pagar=pagos_por_confirmar(),
        ),
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_encuentro_editar(request, pk=None):
    encuentro = get_object_or_404(Encuentro, pk=pk) if pk else Encuentro()
    form = EncuentroForm(request.POST or None, instance=encuentro)
    if request.method == "POST":
        if form.is_valid():
            guardado = form.save()
            messages.success(request, "Encuentro guardado.")
            return redirect("landing:panel_encuentro", pk=guardado.pk)
        messages.error(request, "Revisa los campos marcados.")
    return render(
        request,
        "panel/encuentro_form.html",
        _contexto(form=form, encuentro=encuentro, nuevo=pk is None),
    )


@_staff_required
@require_POST
def panel_encuentro_duplicar(request, pk):
    copia = get_object_or_404(Encuentro, pk=pk)
    copia.pk = None
    copia._state.adding = True
    copia.publicado = False
    copia.encuesta_enviada = None
    copia.cierre = None
    copia.cafe_cierre = None
    copia.save()
    messages.success(request, "Copia creada. Cambia la fecha y márcala visible cuando esté lista.")
    return redirect("landing:panel_encuentro_editar", pk=copia.pk)


@_staff_required
@require_POST
def panel_encuentro_eliminar(request, pk):
    encuentro = get_object_or_404(Encuentro, pk=pk)
    if encuentro.inscripciones.exists():
        messages.error(request, "Tiene inscripciones, así que se guarda como historial. Puedes ocultarlo.")
        return redirect("landing:panel_encuentro", pk=pk)
    encuentro.delete()
    messages.success(request, "Encuentro eliminado.")
    return redirect("landing:panel_encuentros")


def _filtradas(request, encuentro):
    personas = encuentro.inscripciones.all()
    q = request.GET.get("q", "").strip()
    if q:
        personas = personas.filter(Q(nombre__icontains=q) | Q(email__icontains=q) | Q(whatsapp__icontains=q))
    if request.GET.get("estado") in Estado.values:
        personas = personas.filter(estado=request.GET["estado"])
    if request.GET.get("tipo") in Inscripcion.Tipo.values:
        personas = personas.filter(tipo=request.GET["tipo"])
    return personas


def _enlace_persona(p: Inscripcion) -> str:
    e = p.encuentro
    if not p.whatsapp:
        return f"mailto:{p.email}?subject={quote(e.titulo)}"
    nombre = p.nombre.split()[0]
    if p.estado == Estado.PENDIENTE:
        texto = f"Hola {nombre}! Recibimos tu inscripción a '{e.titulo}'. Tu cupo se confirma con la transferencia."
    elif p.estado == Estado.ESPERA:
        texto = f"Hola {nombre}! Se liberó un cupo para '{e.titulo}'. ¿Lo quieres?"
    elif p.estado == Estado.PAGADA and e.encuesta_abierta:
        texto = f"Hola {nombre}! Cuéntanos qué te preparamos para '{e.titulo}': {correos.enlace_cafe(p)}"
    else:
        texto = f"Hola {nombre}!"
    return _wa(p.whatsapp, texto)


@_staff_required
def panel_encuentro(request, pk):
    encuentro = get_object_or_404(Encuentro, pk=pk)
    todas = list(encuentro.inscripciones.all())
    cuenta = Counter(p.estado for p in todas)
    confirmadas = [p for p in todas if p.estado == Estado.PAGADA]
    cafe = Counter(p.cafe_eleccion for p in confirmadas if p.cafe_eleccion)
    acompanamientos = Counter(p.cafe_acompanamiento for p in confirmadas if p.cafe_acompanamiento)
    personas = list(_filtradas(request, encuentro))
    for p in personas:
        p.enlace_wa = _enlace_persona(p)
        p.verificar = p.tipo == Inscripcion.Tipo.ANTIGUA and not p.es_antigua_verificada
    return render(
        request,
        "panel/encuentro_detail.html",
        _contexto(
            encuentro=encuentro,
            personas=personas,
            total=len(todas) - cuenta[Estado.CANCELADA] - cuenta[Estado.ESPERA],
            pagadas=cuenta[Estado.PAGADA],
            pendientes=cuenta[Estado.PENDIENTE],
            espera=cuenta[Estado.ESPERA],
            cafe=cafe.most_common(),
            acompanamientos=acompanamientos.most_common(),
            sin_respuesta=[p.nombre for p in confirmadas if not p.pedido_cafe],
            estados=Estado.choices,
            tipos=Inscripcion.Tipo.choices,
            filtro=request.GET,
        ),
    )


@_staff_required
@require_POST
def panel_persona(request, pk):
    p = get_object_or_404(Inscripcion.objects.select_related("encuentro"), pk=pk)
    estado = request.POST.get("estado")
    tipo = request.POST.get("tipo")
    if estado not in Estado.values or tipo not in Inscripcion.Tipo.values:
        return HttpResponse(status=400)
    # Desde la portada del panel o la búsqueda se vuelve ahí mismo.
    volver = request.POST.get("volver", "")
    if not (volver.startswith("/panel/") and url_has_allowed_host_and_scheme(volver, None)):
        volver = reverse("landing:panel_encuentro", args=[p.encuentro_id])
    with transaction.atomic():
        # Bloquea el encuentro para que dos confirmaciones a la vez no pasen el aforo.
        e = Encuentro.objects.select_for_update().get(pk=p.encuentro_id)
        p.refresh_from_db()  # la tarea de pagos pudo cambiarla recién
        recien_pagada = estado == Estado.PAGADA and p.estado != Estado.PAGADA
        ocupa = estado in (Estado.PAGADA, Estado.PENDIENTE) and estado != p.estado
        if ocupa and e.libres(excluir=p.pk) == 0:
            messages.error(request, "No quedan cupos. Sube el aforo o deja a la persona en lista de espera.")
            return redirect(volver)
        if tipo != p.tipo or (not p.monto and estado in (Estado.PENDIENTE, Estado.PAGADA)):
            p.tipo = tipo
            p.monto = _valor(e, tipo)
        if estado != Estado.PENDIENTE:
            p.vence = None
        elif p.estado != Estado.PENDIENTE:
            p.reservar()
        p.estado = estado
        if recien_pagada:
            p.pagada_en = timezone.now()
        p.save()
    if not recien_pagada:
        messages.success(request, f"{p.nombre}: cambios guardados.")
    elif correos.enviar("confirmada", p):
        messages.success(request, f"{p.nombre}: cupo confirmado y correo enviado.")
    else:
        messages.success(request, f"{p.nombre}: cupo confirmado. No se envió correo, avísale por WhatsApp.")
    return redirect(volver)


@_staff_required
@require_POST
def panel_encuesta(request, pk):
    encuentro = get_object_or_404(Encuentro, pk=pk)
    if not encuentro.encuesta_abierta:
        messages.error(request, "La encuesta no está abierta (sin opciones o fuera de plazo).")
    elif not settings.CORREO_ACTIVO:
        messages.error(request, "El correo aún no está configurado. Usa el botón de WhatsApp.")
    else:
        messages.success(request, f"Encuesta enviada a {correos.enviar_encuesta(encuentro)} persona(s).")
    return redirect("landing:panel_encuentro", pk=pk)


@_staff_required
@require_GET
def panel_excel(request, pk):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    encuentro = get_object_or_404(Encuentro, pk=pk)
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Inscripciones"
    titulos = [
        "Nombre", "Correo", "WhatsApp", "Tipo", "Estado", "Valor", "Grupo WhatsApp",
        "Bebestible", "Acompañamiento", "Nota", "Inscrita", "Pagada",
    ]
    hoja.append(titulos)
    for p in _filtradas(request, encuentro):
        hoja.append([
            p.nombre, p.email, p.whatsapp, p.get_tipo_display(), p.get_estado_display(), p.monto,
            "Sí" if p.acepta_grupo else "No", p.cafe_eleccion,
            p.cafe_acompanamiento, p.cafe_nota,
            timezone.localtime(p.creada).strftime("%d/%m/%Y %H:%M"),
            timezone.localtime(p.pagada_en).strftime("%d/%m/%Y %H:%M") if p.pagada_en else "",
        ])
    for fila in hoja.iter_rows(min_row=2):
        for celda in fila:
            # Lo que escribe el público nunca se interpreta como fórmula.
            if isinstance(celda.value, str):
                celda.data_type = "s"
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for letra, ancho in zip("ABCDEFGHIJK", (28, 30, 16, 22, 20, 10, 16, 20, 30, 18, 18)):
        hoja.column_dimensions[letra].width = ancho
    salida = BytesIO()
    libro.save(salida)
    respuesta = HttpResponse(
        salida.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    respuesta["Content-Disposition"] = f'attachment; filename="inscripciones-{encuentro.pk}.xlsx"'
    return respuesta
