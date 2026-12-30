"""Cifras y trazabilidad de clientas. Lo que está en Eliminados por ser una prueba no cuenta."""
import math
import random
from collections import Counter
from datetime import timedelta

from django.utils import timezone

from .models import Encuentro, Inscripcion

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


DIAS_SEMANA = "Lun Mar Mié Jue Vie Sáb Dom".split()
FRANJAS = (("Madrugada", 0), ("Mañana", 6), ("Tarde", 12), ("Noche", 19))


def _meses_seguidos(claves):
    """Todos los meses entre el primero y el último, para que no se salte ninguno."""
    if not claves:
        return []
    (a, m), fin = min(claves), max(claves)
    salida = [(a, m)]
    while salida[-1] < fin:
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
        salida.append((a, m))
    return salida[-12:]


def _grafico_meses(pagadas):
    nuevas, club = Counter(), Counter()
    for p in pagadas:
        if p.encuentro.fecha_hora:
            f = timezone.localtime(p.encuentro.fecha_hora)
            (nuevas if p.tipo == Inscripcion.Tipo.NUEVA else club)[(f.year, f.month)] += p.monto
    claves = _meses_seguidos(set(nuevas) | set(club))
    tope = max((nuevas[k] + club[k] for k in claves), default=0)
    meses, acumulado = [], 0
    for a, m in claves:
        n, c = nuevas[(a, m)], club[(a, m)]
        acumulado += n + c
        meses.append({
            "nombre": MESES[m - 1], "anio": a, "nuevas": n, "club": c, "total": n + c,
            "alto_nuevas": round(n * 100 / tope, 1) if tope else 0,
            "alto_club": round(c * 100 / tope, 1) if tope else 0,
            "acumulado": acumulado,
        })
    return meses


def _curva(meses):
    """Puntos de la curva acumulada en una caja de 300 × 80."""
    if len(meses) < 2:
        return ""
    tope = meses[-1]["acumulado"] or 1
    return " ".join(
        f"{i * 300 / (len(meses) - 1):.1f},{76 - m['acumulado'] * 70 / tope:.1f}"
        for i, m in enumerate(meses)
    )


def _calor(filas):
    """A qué hora y qué día se inscriben: sirve para saber cuándo publicar."""
    cuenta = Counter()
    for p in filas:
        f = timezone.localtime(p.creada)
        franja = max(i for i, (_, desde) in enumerate(FRANJAS) if f.hour >= desde)
        cuenta[(franja, f.weekday())] += 1
    tope = max(cuenta.values(), default=0)
    rejilla = [
        (nombre, [
            {"dia": DIAS_SEMANA[d], "franja": nombre.lower(), "n": cuenta[(i, d)],
             "nivel": math.ceil(cuenta[(i, d)] * 4 / tope) if tope else 0}
            for d in range(7)
        ])
        for i, (nombre, _) in enumerate(FRANJAS)
    ]
    mejor = cuenta.most_common(1)
    mejor = (DIAS_SEMANA[mejor[0][0][1]], FRANJAS[mejor[0][0][0]][0].lower()) if mejor else None
    return rejilla, mejor


def resumen(periodo="12m", todas=None):
    ahora = timezone.now()
    todas = inscripciones() if todas is None else todas
    dias = PERIODOS[periodo][1]
    desde = ahora - timedelta(days=dias) if dias else None
    # Lo que se quitó de la lista no suma aquí (sigue en la ficha de cada persona).
    vigentes = [p for p in todas if not p.eliminada]
    # El periodo va por fecha del encuentro; lo que aún no tiene fecha cuenta como actual.
    filas = [
        p for p in vigentes
        if desde is None or not p.encuentro.fecha_hora or p.encuentro.fecha_hora >= desde
    ]
    pagadas = [p for p in filas if p.estado == Estado.PAGADA]
    recibido = sum(p.monto for p in pagadas)
    antes = 0
    if desde:
        antes = sum(
            p.monto for p in vigentes
            if p.estado == Estado.PAGADA and p.encuentro.fecha_hora
            and desde - timedelta(days=dias) <= p.encuentro.fecha_hora < desde
        )
    personas = clientas(filas)
    con_pago = [c for c in personas if c["confirmados"]]
    vuelven = sum(c["confirmados"] > 1 for c in con_pago)

    encuentros = {}
    for p in filas:
        e = encuentros.setdefault(p.encuentro_id, {"e": p.encuentro, "nuevas": 0, "club": 0, "recibido": 0})
        if p.estado == Estado.PAGADA:
            e["nuevas" if p.tipo == Inscripcion.Tipo.NUEVA else "club"] += 1
            e["recibido"] += p.monto
    lista = sorted(encuentros.values(), key=lambda d: d["e"].fecha_hora or ahora, reverse=True)
    for d in lista:
        total = max(d["e"].cupos, d["nuevas"] + d["club"], 1)
        d["pagadas"] = d["nuevas"] + d["club"]
        d["ancho_nuevas"] = round(d["nuevas"] * 100 / total, 1)
        d["ancho_club"] = round(d["club"] * 100 / total, 1)
        d["lleno"] = round(d["pagadas"] * 100 / total)

    meses = _grafico_meses(pagadas)
    estados = Counter(p.estado for p in filas)
    nuevas = sum(p.tipo == Inscripcion.Tipo.NUEVA for p in pagadas)
    pasos = [
        ("Se inscribieron", len(filas)),
        ("Pagaron", len(pagadas)),
        ("Ya vinieron", sum(p.encuentro.ya_paso for p in pagadas)),
    ]
    calor, mejor_momento = _calor(filas)
    ocupados = [d["lleno"] for d in lista if d["e"].ya_paso]
    ocupacion = round(sum(ocupados) / len(ocupados)) if ocupados else None

    hallazgos = []
    con_dinero = [m for m in meses if m["total"]]
    if len(con_dinero) > 1:
        m = max(con_dinero, key=lambda m: m["total"])
        hallazgos.append(("🏆", "Tu mejor mes", f"{m['nombre']} {m['anio']}", f"${m['total']:,}".replace(",", ".")))
    if ocupacion is not None:
        hallazgos.append(("🪑", "Tus mesas se llenan", f"{ocupacion}%", "de los cupos, en promedio"))
    if mejor_momento and len(filas) >= 5:
        hallazgos.append(("⏰", "Se inscriben más", f"{mejor_momento[0]} en la {mejor_momento[1]}", "buen momento para publicar"))
    bebidas = Counter(p.cafe_eleccion for p in filas if p.cafe_eleccion)
    if bebidas:
        hallazgos.append(("☕", "Lo más pedido", bebidas.most_common(1)[0][0], "para coordinar con la cafetería"))

    return {
        "recibido": recibido,
        "cambio": round((recibido - antes) * 100 / antes) if antes else None,
        "por_cobrar": sum(p.monto for p in filas if p.estado == Estado.PENDIENTE),
        "clientas": len(con_pago),
        "vuelven": vuelven,
        "vuelven_pct": round(vuelven * 100 / len(con_pago)) if con_pago else 0,
        "inscritas": len(filas),
        "pagadas": len(pagadas),
        "pendientes": estados[Estado.PENDIENTE],
        "canceladas": estados[Estado.CANCELADA],
        "espera": estados[Estado.ESPERA],
        "meses": meses,
        "curva": _curva(meses),
        "nuevas": nuevas,
        "club": len(pagadas) - nuevas,
        "nuevas_pct": round(nuevas * 100 / len(pagadas)) if pagadas else 0,
        "pasos": [(t, n, round(n * 100 / len(filas)) if filas else 0) for t, n in pasos],
        "calor": calor,
        "hallazgos": hallazgos,
        "top": sorted((c for c in con_pago), key=lambda c: (-c["total"], -c["confirmados"]))[:5],
        "encuentros": lista[:10],
        "todos_encuentros": lista,
        "preferencias": [
            (titulo, _barras(cuenta)) for titulo, cuenta in (
                ("Para beber", bebidas),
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


def ejemplo():
    """Cifras inventadas, solo para mostrar cómo se verá. No se guardan."""
    azar = random.Random(7)
    ahora = timezone.now()
    nombres = [f"Clienta de ejemplo {i}" for i in range(1, 41)]
    filas, pk = [], 0
    for i, dias in enumerate(range(-330, 30, 30), start=1):
        e = Encuentro(pk=i, titulo=f"Encuentro de ejemplo {i}", cupos=12, fecha_hora=ahora + timedelta(days=dias))
        for n in azar.sample(range(min(14 + i * 2, 40)), min(5 + i // 2 + azar.randint(0, 3), 12)):
            pk += 1
            vino = any(f.whatsapp == str(n) for f in filas)
            estado = azar.choices([Estado.PAGADA, Estado.PENDIENTE, Estado.CANCELADA], [17, 1 if dias > 0 else 0, 2])[0]
            p = Inscripcion(
                pk=pk, encuentro=e, nombre=nombres[n], whatsapp=str(n), estado=estado,
                tipo=Inscripcion.Tipo.ANTIGUA if vino else Inscripcion.Tipo.NUEVA,
                monto=20000 if vino else 25000,
                cafe_eleccion=azar.choice(["Capuccino", "Capuccino", "Té o infusión", "Café de grano"]),
                cafe_momento=azar.choice(["Al inicio (11:30 h)", "A mitad (12:15 h)", "A mitad (12:15 h)"]),
            )
            antes = timezone.localtime(e.fecha_hora) - timedelta(days=azar.randint(2, 18))
            p.creada = antes.replace(hour=azar.choice([9, 11, 13, 16, 17, 20, 21, 21, 22]))
            filas.append(p)
    return filas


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
