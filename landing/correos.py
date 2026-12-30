"""Correos automáticos de inscripciones."""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import escape, format_html, linebreaks
from django.utils.safestring import mark_safe

from .avisos import avisar
from .models import (
    FRASE_PLAZO,
    Encuentro,
    Inscripcion,
    SiteConfiguration,
)

logger = logging.getLogger(__name__)

ASUNTOS = {
    "espera": "Estás en la lista de espera · {titulo}",
    "recibida": "Recibimos tu inscripción · {titulo}",
    "confirmada": "¡Tu cupo está confirmado! · {titulo}",
    "encuesta": "¿Qué te preparamos? · {titulo}",
    "recordatorio": "Tu cupo te espera: falta el pago · {titulo}",
    "vencida": "Tu reserva venció · {titulo}",
    "ultimo_aviso": "Último aviso: tu cupo está por liberarse · {titulo}",
}


def url_portada(encuentro: Encuentro) -> str:
    """Foto de encabezado: la del encuentro o, si no tiene, la de las tazas."""
    if not encuentro.foto_correo:
        return f"{settings.SITE_URL}/static/img/real/correo-portada.jpg"
    url = encuentro.foto_correo.url
    return f"{settings.SITE_URL}{url}" if url.startswith("/") else url


def aviso_plazo(texto: str, vence) -> tuple[str, str]:
    """La frase fija con la fecha más el texto del panel, en texto simple y en HTML."""
    fecha = date_format(timezone.localtime(vence), r'l j \d\e F \a \l\a\s H:i')
    resto = texto.removeprefix(FRASE_PLAZO).strip()
    simple = f"{FRASE_PLAZO.format(fecha=fecha)} {resto}".strip()
    fija = format_html("Te lo guardamos hasta el <strong>{} h</strong>.", fecha)
    return simple, mark_safe(linebreaks(f"{fija} {escape(resto)}".strip()))


def enviar(tipo: str, inscripcion: Inscripcion, grupo: list | None = None, ultimo: bool = False) -> bool:
    """Envía un correo y dice si salió. Un fallo nunca rompe la inscripción."""
    destino = inscripcion.correo_de_contacto
    if not settings.CORREO_ACTIVO or not destino:
        return False
    if grupo is None:
        grupo = [inscripcion]
        if not inscripcion.titular_id:
            grupo += list(inscripcion.acompanantes.filter(estado=inscripcion.estado))
    for persona in grupo:
        persona.url_cafe = enlace_cafe(persona)
    encuentro = inscripcion.encuentro
    site = SiteConfiguration.get_solo()
    contexto = {
        "p": inscripcion,
        "grupo": grupo,
        "ultimo": ultimo,
        "texto_aviso": (site.correo_aviso_2 if ultimo else site.correo_aviso_1).strip(),
        "total": sum(x.monto for x in grupo),
        "solo_ella": [x.pk for x in grupo] == [inscripcion.pk],
        "e": encuentro,
        "site": site,
        "enlace_cafe": enlace_cafe(inscripcion),
        "enlace_wa": f"https://wa.me/{site.whatsapp_number}",
        "fotos": f"{settings.SITE_URL}/static/img/real",
        "web": settings.SITE_URL,
        "portada": url_portada(encuentro),
        "enlace_inscripcion": settings.SITE_URL + reverse("landing:inscribirse", args=[encuentro.pk]),
    }
    if inscripcion.vence or grupo[0].vence:
        contexto["plazo"], contexto["plazo_html"] = aviso_plazo(
            site.correo_plazo, inscripcion.vence or grupo[0].vence
        )
    cuerpo = render_to_string(f"inscripciones/correos/{tipo}.txt", contexto)
    bonito = render_to_string(f"inscripciones/correos/{tipo}.html", contexto)
    try:
        send_mail(
            ASUNTOS["espera" if inscripcion.estado == "espera" else "ultimo_aviso" if ultimo else tipo].format(
                titulo=encuentro.titulo
            ),
            cuerpo,
            settings.DEFAULT_FROM_EMAIL,
            [destino],
            html_message=bonito,
        )
    except Exception:  # SMTP puede fallar de muchas formas
        logger.exception("No se pudo enviar el correo %s", tipo)
        return False
    return True


def enlace_cafe(inscripcion: Inscripcion) -> str:
    return settings.SITE_URL + reverse("landing:cafe", args=[inscripcion.token])


def enviar_encuesta(encuentro: Encuentro) -> int:
    """Manda la encuesta a las confirmadas que aún no responden."""
    pendientes = encuentro.inscripciones.filter(
        estado=Inscripcion.Estado.PAGADA, cafe_eleccion="", cafe_acompanamiento="", cafe_momento=""
    )
    # Un correo por destinatario: quien inscribió recibe los enlaces de sus acompañantes sin correo.
    por_correo = {}
    for p in pendientes.select_related("titular"):
        if p.correo_de_contacto:
            por_correo.setdefault(p.correo_de_contacto, []).append(p)
    enviados = 0
    for destino, personas in por_correo.items():
        primera = next((x for x in personas if x.email == destino), None)
        if enviar("encuesta", primera or personas[0].titular, grupo=personas):
            enviados += len(personas)
    if enviados:
        encuentro.encuesta_enviada = timezone.now()
        encuentro.save(update_fields=["encuesta_enviada"])
    return enviados


def enviar_encuestas_de_manana() -> int:
    """Tarea diaria: encuentros de mañana que aún no tienen encuesta enviada."""
    manana = timezone.localdate() + timedelta(days=1)
    total = 0
    for encuentro in Encuentro.objects.filter(
        fecha_hora__date=manana, encuesta_enviada__isnull=True, eliminado__isnull=True
    ):
        if encuentro.encuesta_abierta:
            total += enviar_encuesta(encuentro)
    return total


def procesar_pagos_pendientes() -> dict:
    """Recuerda el pago a las horas elegidas en el panel y cancela lo que cumplió el plazo."""
    ahora = timezone.now()
    pendientes = Inscripcion.objects.filter(
        Q(encuentro__fecha_hora__isnull=True) | Q(encuentro__fecha_hora__gt=ahora),
        estado=Inscripcion.Estado.PENDIENTE,
        vence__isnull=False,
        encuentro__eliminado__isnull=True,
    ).select_related("encuentro", "titular")
    hechos = {"recordatorios": 0, "canceladas": 0}
    horas = SiteConfiguration.get_solo().horas_recordatorios
    grupos = {}  # quien inscribió a otras recibe un solo correo por todas
    for p in pendientes:
        grupos.setdefault((p.cabeza_id, p.vence), []).append(p)
    for (cabeza, vence), miembros in grupos.items():
        primera = next((m for m in miembros if m.pk == cabeza), miembros[0])
        quien = primera if primera.email else primera.titular or primera
        # El filtro por estado evita pisar un pago confirmado mientras corre la tarea.
        siguen = Inscripcion.objects.filter(
            pk__in=[m.pk for m in miembros], estado=Inscripcion.Estado.PENDIENTE, vence=vence
        )
        if ahora >= vence:
            cuantas = siguen.update(estado=Inscripcion.Estado.CANCELADA, vence=None)
            if cuantas:
                for m in miembros:
                    m.estado = Inscripcion.Estado.CANCELADA
                enviar("vencida", quien, grupo=miembros)
                titulo = primera.encuentro.titulo
                if cuantas == 1:
                    avisar("Reserva vencida: se liberó un cupo", f"{primera.nombre} · {titulo}")
                else:
                    avisar(f"Reserva vencida: se liberaron {cuantas} cupos", f"Grupo de {quien.nombre} · {titulo}")
                hechos["canceladas"] += cuantas
            continue
        # Las reservadas antes de poder cambiar las horas tenían siempre 48.
        inicio = primera.reservado_en or vence - timedelta(hours=48)
        toca = sum(ahora - inicio >= timedelta(hours=h) for h in horas)
        ultimo = len(horas) > 1 and toca >= len(horas)  # el segundo aviso es más firme
        if (toca > primera.recordatorios and siguen.exists()
                and enviar("recordatorio", quien, grupo=miembros, ultimo=ultimo)):
            siguen.update(recordatorios=toca)
            hechos["recordatorios"] += 1
    return hechos
