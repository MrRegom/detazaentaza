"""Frenos contra pruebas de contraseñas e inscripciones automáticas.

Se guardan en la base de datos porque Vercel no comparte memoria entre instancias.
"""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import Intento

VENTANA_CLAVE = timedelta(minutes=15)
FALLOS_POR_USUARIO = 5  # mismo usuario desde el mismo lugar
FALLOS_POR_LUGAR = 20
VENTANA_INSCRIPCION = timedelta(hours=1)
INSCRIPCIONES_POR_LUGAR = 8  # alcanza para varias personas en una misma red
INSCRIPCIONES_POR_CORREO = 3


def ip(request) -> str:
    # Vercel escribe estas cabeceras; quien visita no puede falsearlas.
    reenviada = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    return request.META.get("HTTP_X_REAL_IP") or reenviada or request.META.get("REMOTE_ADDR", "")


def _huella(*partes) -> str:
    return salted_hmac("limites", "|".join(partes), algorithm="sha256").hexdigest()


def _cuantos(clave: str, ventana: timedelta) -> int:
    return Intento.objects.filter(clave=clave, creado__gte=timezone.now() - ventana).count()


def _anotar(*claves: str) -> None:
    Intento.objects.filter(creado__lt=timezone.now() - timedelta(days=1)).delete()
    Intento.objects.bulk_create([Intento(clave=c) for c in claves])


def _claves_acceso(request, usuario: str) -> tuple[str, str]:
    return _huella("acceso", ip(request), usuario.lower()), _huella("acceso", ip(request))


def acceso_bloqueado(request, usuario: str) -> bool:
    propia, lugar = _claves_acceso(request, usuario)
    return (
        _cuantos(propia, VENTANA_CLAVE) >= FALLOS_POR_USUARIO
        or _cuantos(lugar, VENTANA_CLAVE) >= FALLOS_POR_LUGAR
    )


def anotar_fallo(request, usuario: str) -> None:
    _anotar(*_claves_acceso(request, usuario))


def olvidar_fallos(request, usuario: str) -> None:
    Intento.objects.filter(clave=_claves_acceso(request, usuario)[0]).delete()


def _claves_inscripcion(request, correo: str) -> tuple[str, str]:
    return _huella("inscripcion", ip(request)), _huella("inscripcion", correo.lower())


def demasiadas_inscripciones(request, correo: str) -> bool:
    lugar, propia = _claves_inscripcion(request, correo)
    return (
        _cuantos(lugar, VENTANA_INSCRIPCION) >= INSCRIPCIONES_POR_LUGAR
        or _cuantos(propia, VENTANA_INSCRIPCION) >= INSCRIPCIONES_POR_CORREO
    )


def anotar_inscripcion(request, correo: str) -> None:
    _anotar(*_claves_inscripcion(request, correo))


def demasiadas_consultas(request) -> bool:
    """Evita que se prueben números en serie para saber quién ya vino."""
    clave = _huella("club", ip(request))
    if _cuantos(clave, VENTANA_INSCRIPCION) >= 60:
        return True
    _anotar(clave)
    return False


class SinEspacios:
    """Validador de contraseñas nuevas."""

    def validate(self, password, user=None):
        if any(c.isspace() for c in password):
            raise ValidationError("La contraseña no puede llevar espacios.", code="con_espacios")

    def get_help_text(self):
        return "Sin espacios."
