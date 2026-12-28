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
def pesos(valor) -> str:
    """25000 -> $25.000"""
    return f"${int(valor):,}".replace(",", ".")
