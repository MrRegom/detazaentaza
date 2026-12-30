"""Inscripciones: páginas públicas, panel y tarea diaria."""
import secrets
from collections import Counter
from io import BytesIO
from urllib.parse import quote

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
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
    AcompanantesFormSet,
    completa_whatsapp,
    leer_integrantes,
    CafeForm,
    DatosTransferenciaForm,
    EncuentroForm,
    InscripcionForm,
    PlazosForm,
)
from .models import Integrante, es_del_club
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
        form = inscripcion = grupo = None
        if estado != "cerrado":
            en_espera = estado in ("agotado", "proximo")
            form = InscripcionForm(request.POST or None, encuentro=encuentro, en_espera=en_espera)
            if not en_espera:
                grupo = AcompanantesFormSet(
                    request.POST if "a-TOTAL_FORMS" in request.POST else None,
                    prefix="a", form_kwargs={"encuentro": encuentro},
                )
            if request.method == "POST":
                validos = [form.is_valid(), grupo is None or not grupo.is_bound or grupo.is_valid()]
                if all(validos):
                    if form.cleaned_data["sitio_web"]:
                        return redirect("landing:home")
                    otras = [f.cleaned_data for f in grupo.forms if f.has_changed()] if grupo else []
                    inscripcion = _guardar_grupo(request, form, encuentro, en_espera, otras)
    if inscripcion:  # el correo sale con el cupo ya guardado
        correos.enviar("recibida", inscripcion)
        avisos.avisar_inscripcion(inscripcion)
        return redirect("landing:inscripcion_lista", token=inscripcion.token)
    return render(
        request,
        "inscripciones/inscribirse.html",
        {
            "e": encuentro, "estado": estado, "form": form, "grupo": grupo,
            "site": SiteConfiguration.get_solo(),
        },
    )


def _guardar_grupo(request, form, encuentro, en_espera, otras):
    """Guarda a quien se inscribe y a sus acompañantes. Devuelve None si algo lo impide."""
    correo = form.cleaned_data["email"]
    if limites.demasiadas_inscripciones(request, correo):
        form.add_error(None, "Recibimos varias inscripciones seguidas. "
                       "Prueba en una hora o escríbenos por WhatsApp.")
        return None
    if otras:
        numeros = [form.cleaned_data["whatsapp"]] + [a["whatsapp"] for a in otras]
        correos_grupo = [correo] + [a["email"] for a in otras if a["email"]]
        if len(set(numeros)) < len(numeros) or len(set(correos_grupo)) < len(correos_grupo):
            form.add_error(None, "Cada persona necesita su propio número (y correo, si lo escribes).")
            return None
        libres = encuentro.libres(excluir=form.instance.pk)
        if len(numeros) > libres:
            form.add_error(None, f"Solo quedan {libres} cupos y son {len(numeros)} personas.")
            return None

    def completa(p):
        club = es_del_club(p.email, p.whatsapp, excluir_encuentro=encuentro.pk)
        p.tipo = Inscripcion.Tipo.ANTIGUA if club else Inscripcion.Tipo.NUEVA
        p.monto = 0 if en_espera else _valor(encuentro, p.tipo)

    principal = form.save(commit=False)
    principal.encuentro = encuentro
    principal.estado = Estado.ESPERA if en_espera else Estado.PENDIENTE
    completa(principal)
    if not en_espera:
        principal.reservar()
    principal.titular = None
    principal.save()
    for datos in otras:
        p = Inscripcion(
            encuentro=encuentro, titular=principal, estado=principal.estado,
            reservado_en=principal.reservado_en, vence=principal.vence,
            nombre=datos["nombre"], email=datos["email"], whatsapp=datos["whatsapp"],
        )
        completa(p)
        p.save()
    limites.anotar_inscripcion(request, correo)
    return principal


@never_cache
@require_POST
def consulta_club(request, pk):
    """Para saludar en el formulario: solo dice si ya vino, nunca quién es."""
    encuentro = get_object_or_404(Encuentro, pk=pk, publicado=True)
    if limites.demasiadas_consultas(request):
        return JsonResponse({}, status=429)
    email = request.POST.get("email", "").strip().lower()
    try:
        numero = completa_whatsapp(request.POST.get("whatsapp", ""))
    except ValidationError:
        numero = ""
    if "@" not in email:
        email = ""
    if not (email or numero):
        return JsonResponse({})
    club = es_del_club(email, numero, excluir_encuentro=encuentro.pk)
    tipo = Inscripcion.Tipo.ANTIGUA if club else Inscripcion.Tipo.NUEVA
    return JsonResponse({"club": club, "valor": _valor(encuentro, tipo)})


@never_cache
@require_GET
def inscripcion_lista(request, token):
    p = get_object_or_404(Inscripcion, token=token)
    site = SiteConfiguration.get_solo()
    grupo = [p, *p.acompanantes.filter(estado=p.estado)]
    if p.estado == Estado.ESPERA:
        texto = f"Hola Natali! Soy {p.nombre}, quedé en la lista de espera de '{p.encuentro.titulo}'."
    else:
        texto = f"Hola Natali! Soy {p.nombre}, me inscribí en '{p.encuentro.titulo}' y te envío mi comprobante."
        if len(grupo) > 1:
            texto = (f"Hola Natali! Soy {p.nombre}, inscribí a {len(grupo)} personas en "
                     f"'{p.encuentro.titulo}' y te envío el comprobante.")
    return render(
        request,
        "inscripciones/lista.html",
        {
            "p": p, "e": p.encuentro, "site": site, "correo_activo": settings.CORREO_ACTIVO,
            "grupo": grupo, "total": sum(x.monto for x in grupo),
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
            momentos=e.lista_momento,
            pregunta=e.momento_pregunta,
            initial={
                "eleccion": p.cafe_eleccion,
                "acompanamiento": p.cafe_acompanamiento,
                "nota": p.cafe_nota,
                "momento": p.cafe_momento,
            },
        )
        if request.method == "POST" and form.is_valid():
            p.cafe_eleccion = form.cleaned_data.get("eleccion", "")
            p.cafe_acompanamiento = form.cleaned_data.get("acompanamiento", "")
            p.cafe_nota = form.cleaned_data["nota"]
            p.cafe_momento = form.cleaned_data.get("momento", "")
            p.save(update_fields=["cafe_eleccion", "cafe_acompanamiento", "cafe_momento", "cafe_nota"])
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
            encuentro__eliminado__isnull=True,
        )
        .select_related("encuentro")
        .order_by(F("vence").asc(nulls_last=True), "creada")
    )
    grupos = {}
    for p in pendientes:
        grupos.setdefault(p.cabeza_id, []).append(p)
    pagos = []
    for cabeza, miembros in grupos.items():  # un pago por grupo
        p = next((m for m in miembros if m.pk == cabeza), miembros[0])
        p.enlace_wa = _enlace_persona(p)
        p.grupo_n = len(miembros)
        p.grupo_total = sum(m.monto for m in miembros)
        p.grupo_nombres = ", ".join(m.nombre for m in miembros if m.pk != p.pk)
        pagos.append(p)
    return pagos


def proximo_encuentro():
    """El encuentro publicado más cercano, con sus cuentas para la portada del panel."""
    e = (
        Encuentro.objects.filter(publicado=True, eliminado__isnull=True, fecha_hora__gt=timezone.now())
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
                Q(nombre__icontains=q) | Q(email__icontains=q) | Q(whatsapp__icontains=q),
                eliminada__isnull=True, encuentro__eliminado__isnull=True,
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
            encuentros=Encuentro.objects.filter(eliminado__isnull=True), datos=datos, plazos=plazos,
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
    """Va a Eliminados: no se borra nada y se puede recuperar."""
    encuentro = get_object_or_404(Encuentro, pk=pk)
    encuentro.eliminado, encuentro.publicado = timezone.now(), False
    encuentro.save(update_fields=["eliminado", "publicado"])
    messages.success(request, f"«{encuentro.titulo}» pasó a Eliminados.")
    return redirect("landing:panel_encuentros")


@_staff_required
@require_POST
def panel_quitar_canceladas(request, pk):
    """Saca de la lista a una cancelada (o a todas) sin perder su registro."""
    encuentro = get_object_or_404(Encuentro, pk=pk)
    canceladas = encuentro.inscripciones.filter(estado=Estado.CANCELADA, eliminada__isnull=True)
    if request.POST.get("persona", "").isdigit():
        canceladas = canceladas.filter(pk=request.POST["persona"])
    cuantas = canceladas.update(eliminada=timezone.now())
    messages.success(request, f"{cuantas} pasaron a Eliminados." if cuantas != 1 else "Pasó a Eliminados.")
    return redirect("landing:panel_encuentro", pk=pk)


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_eliminados(request):
    if request.method == "POST":
        persona, encuentro = request.POST.get("persona", ""), request.POST.get("encuentro", "")
        if persona.isdigit():
            Inscripcion.objects.filter(pk=persona).update(eliminada=None)
        elif encuentro.isdigit():
            Encuentro.objects.filter(pk=encuentro).update(eliminado=None)
        messages.success(request, "Recuperado.")
        return redirect("landing:panel_eliminados")
    return render(
        request,
        "panel/eliminados.html",
        _contexto(
            encuentros=Encuentro.objects.filter(eliminado__isnull=False).order_by("-eliminado"),
            personas=Inscripcion.objects.filter(eliminada__isnull=False)
            .select_related("encuentro").order_by("-eliminada"),
        ),
    )


def _filtradas(request, encuentro):
    personas = encuentro.inscripciones.filter(eliminada__isnull=True)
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
    todas = list(encuentro.inscripciones.filter(eliminada__isnull=True))
    cuenta = Counter(p.estado for p in todas)
    confirmadas = [p for p in todas if p.estado == Estado.PAGADA]
    cafe = Counter(p.cafe_eleccion for p in confirmadas if p.cafe_eleccion)
    momentos = Counter(p.cafe_momento for p in confirmadas if p.cafe_momento)
    acompanamientos = Counter(p.cafe_acompanamiento for p in confirmadas if p.cafe_acompanamiento)
    personas = list(_filtradas(request, encuentro))
    for p in personas:
        p.enlace_wa = _enlace_persona(p)
        p.verificar = p.tipo == Inscripcion.Tipo.ANTIGUA and not p.es_antigua_verificada
    nombres = {p.pk: p.nombre for p in todas}
    tamanos = Counter(p.titular_id for p in todas if p.titular_id and p.estado == Estado.PENDIENTE)
    for p in personas:
        p.inscrita_por = nombres.get(p.titular_id, "")
        # El botón de grupo sale una vez, en quien hizo la inscripción.
        p.grupo_n = tamanos[p.pk] + (p.estado == Estado.PENDIENTE) if tamanos[p.pk] else 0
        if p.grupo_n > 1:
            p.grupo_total = sum(x.monto for x in todas if x.cabeza_id == p.pk and x.estado == Estado.PENDIENTE)
    return render(
        request,
        "panel/encuentro_detail.html",
        _contexto(
            encuentro=encuentro,
            personas=personas,
            kits=sum(p.tipo == Inscripcion.Tipo.NUEVA and p.estado in (Estado.PAGADA, Estado.PENDIENTE) for p in todas),
            total=len(todas) - cuenta[Estado.CANCELADA] - cuenta[Estado.ESPERA],
            pagadas=cuenta[Estado.PAGADA],
            pendientes=cuenta[Estado.PENDIENTE],
            espera=cuenta[Estado.ESPERA],
            cafe=cafe.most_common(),
            acompanamientos=acompanamientos.most_common(),
            momentos=momentos.most_common(),
            canceladas=cuenta[Estado.CANCELADA],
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
def panel_grupo(request, pk):
    """Confirma de una vez a todas las pendientes de un grupo."""
    p = get_object_or_404(Inscripcion, pk=pk)
    volver = request.POST.get("volver", "")
    if not (volver.startswith("/panel/") and url_has_allowed_host_and_scheme(volver, None)):
        volver = reverse("landing:panel_encuentro", args=[p.encuentro_id])
    with transaction.atomic():
        Encuentro.objects.select_for_update().get(pk=p.encuentro_id)
        pagadas = list(p.grupo().filter(estado=Estado.PENDIENTE))
        for x in pagadas:
            x.estado, x.vence, x.pagada_en = Estado.PAGADA, None, timezone.now()
            x.save(update_fields=["estado", "vence", "pagada_en"])
    enviados = sum(correos.enviar("confirmada", x) for x in pagadas if x.email)
    aviso = "correo enviado" if enviados else "no se envió correo, avísales por WhatsApp"
    messages.success(request, f"Grupo confirmado: {len(pagadas)} cupos, {aviso}.")
    return redirect(volver)


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_club(request):
    """Lista de quienes ya vinieron, para cobrarles como del Club."""
    if request.method == "POST":
        if request.POST.get("quitar", "").isdigit():
            Integrante.objects.filter(pk=request.POST["quitar"]).delete()
            messages.success(request, "Quitada de la lista.")
        else:
            nuevas, malas = leer_integrantes(request.POST.get("lista", ""))
            messages.success(request, f"Se agregaron {nuevas} a la lista.")
            if malas:
                messages.error(request, "Sin número ni correo válido: " + "; ".join(malas[:10]))
        return redirect("landing:panel_club")
    return render(
        request, "panel/club.html", _contexto(integrantes=Integrante.objects.all())
    )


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
        "Bebestible", "Acompañamiento", "Nota", "Inscrita", "Pagada", "Inscrita por", "Momento",
    ]
    hoja.append(titulos)
    for p in _filtradas(request, encuentro):
        hoja.append([
            p.nombre, p.email, p.whatsapp, p.get_tipo_display(), p.get_estado_display(), p.monto,
            "Sí" if p.acepta_grupo else "No", p.cafe_eleccion,
            p.cafe_acompanamiento, p.cafe_nota,
            timezone.localtime(p.creada).strftime("%d/%m/%Y %H:%M"),
            timezone.localtime(p.pagada_en).strftime("%d/%m/%Y %H:%M") if p.pagada_en else "",
            p.titular.nombre if p.titular_id else "",
            p.cafe_momento,
        ])
    for fila in hoja.iter_rows(min_row=2):
        for celda in fila:
            # Lo que escribe el público nunca se interpreta como fórmula.
            if isinstance(celda.value, str):
                celda.data_type = "s"
    for celda in hoja[1]:
        celda.font = Font(bold=True)
    for letra, ancho in zip("ABCDEFGHIJKLMN", (28, 30, 16, 22, 20, 10, 16, 20, 30, 18, 18, 18, 28, 34)):
        hoja.column_dimensions[letra].width = ancho
    salida = BytesIO()
    libro.save(salida)
    respuesta = HttpResponse(
        salida.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    respuesta["Content-Disposition"] = f'attachment; filename="inscripciones-{encuentro.pk}.xlsx"'
    return respuesta
