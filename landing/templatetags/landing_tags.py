"""Filtros de plantilla para construir enlaces WhatsApp seguros."""
from urllib.parse import quote

from django import template

register = template.Library()


@register.simple_tag
def wa_url(phone: str, message: str) -> str:
    digits = "".join(ch for ch in str(phone) if ch.isdigit())
    encoded = quote(message or "", safe="")
    return f"https://wa.me/{digits}?text={encoded}"


@register.filter
def placeholder_static(variant: str) -> str:
    mapping = {
        "current": "img/real/agenda-current.jpg",
        "upcoming": "img/real/agenda-next.jpg",
        "tablescape": "img/real/exp-club.jpg",
    }
    return mapping.get(variant, "img/real/agenda-current.jpg")


@register.filter
def liviana(url: str, ancho: int = 900) -> str:
    """Pide a Cloudinary la foto reducida y en un formato liviano; otras quedan igual."""
    url = str(url)
    if "res.cloudinary.com" not in url:
        return url
    return url.replace("/image/upload/", f"/image/upload/f_auto,q_auto,c_limit,w_{ancho}/", 1)


@register.filter
def tazas(encuentro) -> list[bool]:
    """Una marca por cupo (True = ocupado). Vacío si son demasiados para dibujarlos."""
    total = encuentro.cupos
    if not 0 < total <= 20:
        return []
    ocupados = total - encuentro.disponibles
    return [i < ocupados for i in range(total)]


@register.filter
def pesos(valor) -> str:
    """25000 -> $25.000"""
    return f"${int(valor):,}".replace(",", ".")
