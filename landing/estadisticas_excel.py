"""Informe en Excel: una hoja por tema, con gráficos propios de Excel."""
from io import BytesIO

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.chart import BarChart, DoughnutChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Font, PatternFill

from . import estadisticas

VINO, VERDE = "9D4958", "008F7A"
PESOS = '"$"#,##0'


def _hoja(libro, nombre, titulos, filas, anchos, pesos=()):
    hoja = libro.create_sheet(nombre)
    hoja.append(titulos)
    for fila in filas:
        hoja.append(fila)
    for fila in hoja.iter_rows(min_row=2):
        for celda in fila:
            # Lo que escribe el público nunca se interpreta como fórmula.
            if isinstance(celda.value, str):
                celda.data_type = "s"
            if celda.column in pesos:
                celda.number_format = PESOS
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=VINO)
        celda.alignment = Alignment(vertical="center")
    for i, ancho in enumerate(anchos):
        hoja.column_dimensions[chr(65 + i)].width = ancho
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions
    return hoja


def _columnas(titulo, hoja, desde, hasta, filas, apilado=True):
    grafico = BarChart()
    grafico.title = titulo
    grafico.add_data(
        Reference(hoja, min_col=desde, max_col=hasta, min_row=1, max_row=filas + 1),
        titles_from_data=True,
    )
    grafico.set_categories(Reference(hoja, min_col=1, min_row=2, max_row=filas + 1))
    if apilado:
        grafico.grouping, grafico.overlap = "stacked", 100
    for serie, color in zip(grafico.series, (VINO, VERDE)):
        serie.graphicalProperties.solidFill = color
    # Sin esto algunas versiones de Excel ocultan los ejes.
    grafico.x_axis.delete = False
    grafico.y_axis.delete = False
    grafico.width, grafico.height = 22, 10
    return grafico


def informe(periodo: str) -> bytes:
    todas = estadisticas.inscripciones()
    d = estadisticas.resumen(periodo, todas)
    libro = Workbook()

    inicio = libro.active
    inicio.title = "Resumen"
    inicio.column_dimensions["A"].width = 34
    inicio.column_dimensions["B"].width = 18
    inicio.append(["De Taza en Taza · Informe"])
    inicio["A1"].font = Font(bold=True, size=18, color=VINO)
    inicio.append([f"Periodo: {estadisticas.PERIODOS[periodo][0]} · {timezone.localtime():%d/%m/%Y}"])
    inicio.append([])
    for etiqueta, valor, formato in (
        ("Recibido", d["recibido"], PESOS), ("Por cobrar", d["por_cobrar"], PESOS),
        ("Clientas que pagaron", d["clientas"], "0"), ("Han vuelto", d["vuelven_pct"] / 100, "0%"),
        ("Inscripciones", d["inscritas"], "0"), ("Pagadas", d["pagadas"], "0"),
        ("Pendientes", d["pendientes"], "0"), ("Canceladas", d["canceladas"], "0"),
    ):
        inicio.append([etiqueta, valor])
        inicio.cell(inicio.max_row, 1).font = Font(bold=True)
        inicio.cell(inicio.max_row, 2).number_format = formato
    inicio.append([])
    inicio.append(["Tipo", "Pagos"])
    primera = inicio.max_row
    inicio.append(["Nuevas", d["nuevas"]])
    inicio.append(["Del Club", d["club"]])
    if d["pagadas"]:
        dona = DoughnutChart()
        dona.title = "Quiénes vienen"
        dona.add_data(Reference(inicio, min_col=2, min_row=primera, max_row=primera + 2), titles_from_data=True)
        dona.set_categories(Reference(inicio, min_col=1, min_row=primera + 1, max_row=primera + 2))
        dona.dataLabels = DataLabelList()
        dona.dataLabels.showPercent = True
        dona.holeSize = 60
        inicio.add_chart(dona, "D3")

    meses = _hoja(
        libro, "Por mes", ["Mes", "Nuevas", "Del Club", "Total"],
        [[f"{m['nombre']} {m['anio']}", m["nuevas"], m["club"], m["total"]] for m in d["meses"]],
        (14, 14, 14, 14), pesos=(2, 3, 4),
    )
    if d["meses"]:
        meses.add_chart(_columnas("Ingresos por mes", meses, 2, 3, len(d["meses"])), "F2")

    lista = list(reversed(d["todos_encuentros"]))
    encuentros = _hoja(
        libro, "Encuentros", ["Encuentro", "Nuevas", "Del Club", "Fecha", "Cupos", "Ocupación", "Recibido"],
        [[
            f["e"].titulo, f["nuevas"], f["club"],
            timezone.localtime(f["e"].fecha_hora).strftime("%d/%m/%Y") if f["e"].fecha_hora else "",
            f["e"].cupos, f["lleno"] / 100, f["recibido"],
        ] for f in lista],
        (44, 10, 10, 14, 10, 12, 14), pesos=(7,),
    )
    for fila in range(2, len(lista) + 2):
        encuentros.cell(fila, 6).number_format = "0%"
    if lista:
        encuentros.add_chart(_columnas("Cupos pagados por encuentro", encuentros, 2, 3, len(lista)), "I2")

    fichas = sorted(estadisticas.clientas(todas), key=lambda c: (-c["total"], c["nombre"].lower()))
    _hoja(
        libro, "Clientas", ["Nombre", "WhatsApp", "Correo", "Ha venido", "Ha pagado", "Última vez", "Suele pedir"],
        [[
            c["nombre"], c["whatsapp"], c["email"], c["visitas"], c["total"],
            timezone.localtime(c["ultima"]).strftime("%d/%m/%Y") if c["ultima"] else "", c["favorito"],
        ] for c in fichas],
        (30, 16, 30, 12, 14, 14, 22), pesos=(5,),
    )
    _hoja(
        libro, "Inscripciones",
        ["Nombre", "Encuentro", "Estado", "Tipo", "Valor", "Inscrita", "Pagada", "Pedido", "Kit entregado"],
        [[
            p.nombre, p.encuentro.titulo, p.get_estado_display(), p.get_tipo_display(), p.monto,
            timezone.localtime(p.creada).strftime("%d/%m/%Y %H:%M"),
            timezone.localtime(p.pagada_en).strftime("%d/%m/%Y") if p.pagada_en else "",
            p.pedido_cafe,
            timezone.localtime(p.kit_entregado).strftime("%d/%m/%Y") if p.kit_entregado else "",
        ] for p in todas],
        (28, 44, 20, 22, 12, 18, 14, 40, 14), pesos=(5,),
    )
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()
