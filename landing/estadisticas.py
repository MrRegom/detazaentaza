"""Cifras y trazabilidad de clientas. Lo que está en Eliminados por ser una prueba no cuenta."""
from collections import Counter
from datetime import timedelta

from django.utils import timezone

from .models import Inscripcion

Estado = Inscripcion.Estado
PERIODOS = {"3m": ("3 meses", 92), "12m": ("12 meses", 366), "todo": ("Todo", None)}
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()


def inscripciones():
    """Todas las de encuentros vigentes, incluidas las canceladas quitadas de la lista."""
    return list(
        Inscripcion.objects.filter(encuentro__eliminado__isnull=True)
        .select_related("encuentro", "titular")
        .order_by("creada")
    )


def clientas(filas=None):
    """Junta las inscripciones de una misma persona: mismo WhatsApp o mismo correo."""
    filas = inscripciones() if filas is None else filas
    padre = {}

    def raiz(x):
        while padre.setdefault(x, x) != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for p in filas:
        for dato in (p.whatsapp and f"w:{p.whatsapp}", p.email and f"e:{p.email.lower()}"):
            if dato:
                padre[raiz(f"p:{p.pk}")] = raiz(dato)
    grupos = {}
    for p in filas:
        grupos.setdefault(raiz(f"p:{p.pk}"), []).append(p)
    return [_ficha(g) for g in grupos.values()]


def _ficha(historial):
    ahora = timezone.now()
    pagadas = [p for p in historial if p.estado == Estado.PAGADA]
    pasadas = {p.encuentro_id: p.encuentro.fecha_hora for p in pagadas if p.encuentro.ya_paso}
    ultima = historial[-1]
    pedidos = Counter(p.cafe_eleccion for p in historial if p.cafe_eleccion)
    return {
        # La primera inscripción identifica la ficha: no cambia cuando vuelve.
        "id": min(p.pk for p in historial),
        "nombre": ultima.nombre,
        "whatsapp": next((p.whatsapp for p in reversed(historial) if p.whatsapp), ""),
        "email": next((p.email for p in reversed(historial) if p.email), ""),
        "historial": sorted(historial, key=lambda p: p.encuentro.fecha_hora or p.creada, reverse=True),
        "visitas": len(pasadas),
        "confirmados": len({p.encuentro_id for p in pagadas}),
        "total": sum(p.monto for p in pagadas),
        "ultima": max(pasadas.values(), default=None),
        "proxima": any(
            p.estado in (Estado.PAGADA, Estado.PENDIENTE)
            and p.encuentro.fecha_hora and p.encuentro.fecha_hora > ahora
            for p in historial
        ),
        "favorito": pedidos.most_common(1)[0][0] if pedidos else "",
    }


def _barras(cuenta):
    """[(etiqueta, valor, ancho %)] de mayor a menor."""
    tope = max(cuenta.values(), default=0)
    return [(k, v, round(v * 100 / tope)) for k, v in cuenta.most_common()]


def resumen(periodo="12m"):
    ahora = timezone.now()
    todas = inscripciones()
    dias = PERIODOS[periodo][1]
    desde = ahora - timedelta(days=dias) if dias else None
    # El periodo va por fecha del encuentro; lo que aún no tiene fecha cuenta como actual.
    filas = [
        p for p in todas
        if desde is None or not p.encuentro.fecha_hora or p.encuentro.fecha_hora >= desde
    ]
    pagadas = [p for p in filas if p.estado == Estado.PAGADA]
    personas = clientas(filas)
    con_pago = [c for c in personas if c["confirmados"]]
    vuelven = sum(c["confirmados"] > 1 for c in con_pago)

    meses, encuentros = Counter(), {}
    for p in sorted(pagadas, key=lambda p: p.encuentro.fecha_hora or ahora):
        f = p.encuentro.fecha_hora
        if f:
            f = timezone.localtime(f)
            meses[(f.year, f.month)] += p.monto
    for p in filas:
        e = encuentros.setdefault(p.encuentro_id, {"e": p.encuentro, "nuevas": 0, "club": 0, "recibido": 0})
        if p.estado == Estado.PAGADA:
            e["nuevas" if p.tipo == Inscripcion.Tipo.NUEVA else "club"] += 1
            e["recibido"] += p.monto
    lista = sorted(encuentros.values(), key=lambda d: d["e"].fecha_hora or ahora, reverse=True)[:10]
    for d in lista:
        total = max(d["e"].cupos, d["nuevas"] + d["club"], 1)
        d["pagadas"] = d["nuevas"] + d["club"]
        d["ancho_nuevas"] = round(d["nuevas"] * 100 / total, 1)
        d["ancho_club"] = round(d["club"] * 100 / total, 1)

    tope = max(meses.values(), default=0)
    estados = Counter(p.estado for p in filas)
    return {
        "recibido": sum(p.monto for p in pagadas),
        "por_cobrar": sum(p.monto for p in filas if p.estado == Estado.PENDIENTE),
        "clientas": len(con_pago),
        "vuelven": vuelven,
        "vuelven_pct": round(vuelven * 100 / len(con_pago)) if con_pago else 0,
        "inscritas": len(filas),
        "pagadas": len(pagadas),
        "pendientes": estados[Estado.PENDIENTE],
        "canceladas": estados[Estado.CANCELADA],
        "espera": estados[Estado.ESPERA],
        "meses": [
            (f"{MESES[m - 1]} {a}", v, round(v * 100 / tope) if tope else 0)
            for (a, m), v in sorted(meses.items())
        ],
        "encuentros": lista,
        "preferencias": [
            (titulo, _barras(cuenta)) for titulo, cuenta in (
                ("Para beber", Counter(p.cafe_eleccion for p in filas if p.cafe_eleccion)),
                ("Para acompañar", Counter(p.cafe_acompanamiento for p in filas if p.cafe_acompanamiento)),
                ("En qué momento", Counter(p.cafe_momento for p in filas if p.cafe_momento)),
            ) if cuenta
        ],
        # Para invitarlas: ya vinieron y no están en ningún encuentro por venir.
        "por_invitar": sorted(
            (c for c in clientas(todas) if c["visitas"] and not c["proxima"]),
            key=lambda c: c["ultima"],
        )[:15],
    }


def kits():
    """Kits de bienvenida de los encuentros por venir y de los de las últimas tres semanas."""
    desde = timezone.now() - timedelta(days=21)
    filas = (
        Inscripcion.objects.filter(
            estado=Estado.PAGADA, tipo=Inscripcion.Tipo.NUEVA,
            encuentro__eliminado__isnull=True, encuentro__fecha_hora__gte=desde,
        )
        .select_related("encuentro")
        .order_by("encuentro__fecha_hora", "nombre")
    )
    grupos = {}
    for p in filas:
        g = grupos.setdefault(p.encuentro_id, {"e": p.encuentro, "personas": [], "entregados": 0})
        g["personas"].append(p)
        g["entregados"] += bool(p.kit_entregado)
    return list(grupos.values())
