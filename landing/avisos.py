"""Alertas al celular o computador del panel (Web Push)."""
import base64
import hashlib
import hmac
import json
import logging

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.urls import reverse
from pywebpush import WebPushException, webpush

from .models import Dispositivo

logger = logging.getLogger(__name__)

# Orden de la curva P-256.
_ORDEN = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _numero_privado() -> int:
    """Sale de SECRET_KEY, así no hay otra clave que guardar en Vercel."""
    huella = hmac.new(settings.SECRET_KEY.encode(), b"avisos-panel", hashlib.sha256).digest()
    return int.from_bytes(huella, "big") % (_ORDEN - 1) + 1


def clave_publica() -> str:
    privada = ec.derive_private_key(_numero_privado(), ec.SECP256R1())
    return _b64(privada.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    ))


def avisar(titulo: str, texto: str, url: str = "", dispositivos=None) -> int:
    """Manda la alerta y dice a cuántos llegó. Un fallo nunca rompe lo que la provocó."""
    if dispositivos is None:
        dispositivos = Dispositivo.objects.filter(usuario__is_active=True, usuario__is_staff=True)
    mensaje = json.dumps({"titulo": titulo, "texto": texto, "url": url or reverse("landing:panel_dashboard")})
    enviados = 0
    try:
        for d in list(dispositivos):
            try:
                webpush(
                    {"endpoint": d.endpoint, "keys": {"p256dh": d.p256dh, "auth": d.auth}},
                    mensaje,
                    vapid_private_key=_b64(_numero_privado().to_bytes(32, "big")),
                    vapid_claims={"sub": settings.SITE_URL},
                    ttl=24 * 3600,
                    timeout=5,
                )
                enviados += 1
            except WebPushException as error:
                if getattr(error.response, "status_code", None) in (403, 404, 410):
                    d.delete()  # ese equipo ya no recibe: se olvida
                else:
                    logger.warning("No se pudo avisar a un dispositivo: %s", error)
    except Exception:
        logger.exception("No se pudieron enviar las alertas")
    return enviados


def avisar_inscripcion(p) -> None:
    en_espera = p.estado == "espera"
    avisar(
        "Nueva en lista de espera" if en_espera else "Nueva inscripción",
        f"{p.nombre} · {p.encuentro.titulo}",
        reverse("landing:panel_encuentro", args=[p.encuentro_id]),
    )
