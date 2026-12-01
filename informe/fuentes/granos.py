"""Precios de granos del día, del "Flash de Cotizaciones" de la Bolsa de Cereales de Buenos Aires.

Lee el HTML de bolsadecereales.com/comercializacion (verificado en noviembre de 2026; el robots.txt
permite lectores). Muestra, para trigo, maíz, soja y girasol, el precio disponible en Rosario
(Cámara Arbitral, $/t) y el FOB oficial (MAGyP, US$/t). Si un precio viene vacío, dice "s/d".
Solo usa filas cuyo nombre dice explícitamente "$/t" o "US$/t", para no confundir monedas.
"""

import html
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import FormatoCambiado, Item, Link, Seccion

TITULO = "Granos (Bolsa de Cereales)"
URL = "https://www.bolsadecereales.com/comercializacion"
GRANOS = {"trigo": "Trigo", "maiz": "Maíz", "soja": "Soja", "girasol": "Girasol"}


def _texto(fragmento: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragmento))).strip()


def parsear(pagina: str) -> dict[str, list[dict]]:
    """{grano: [{grupo, nombre, fecha, precio}]} del Flash de Cotizaciones."""
    salida = {}
    for grano, cuerpo in re.findall(r'<table class="flash[^"]*" id="flash-(\w+)">(.*?)</table>', pagina, re.S):
        filas, grupo = [], ""
        for fila in re.findall(r"<tr[^>]*>(.*?)</tr>", cuerpo, re.S):
            celdas = [_texto(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", fila, re.S)]
            if len(celdas) == 1:
                grupo = celdas[0]
            elif len(celdas) == 4 and celdas[0] != "Mercado":
                try:
                    precio = float(celdas[3]) if celdas[3] else None
                except ValueError:
                    precio = None
                filas.append({"grupo": grupo, "nombre": celdas[0], "fecha": celdas[1], "precio": precio})
        salida[grano] = filas
    return salida


def _buscar(filas: list[dict], grupo: str, moneda: str) -> dict | None:
    for f in filas:
        if f["grupo"] == grupo and f["nombre"].endswith(moneda) and f["precio"] is not None:
            if moneda == "$/t" and "US$" in f["nombre"]:
                continue
            return f
    return None


def _num(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def obtener(ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    datos = parsear(red.get_texto(URL))
    if not datos:
        raise FormatoCambiado("no se encontró el Flash de Cotizaciones en la página")
    tabla, fechas = [["Grano", "Rosario $/t", "FOB US$/t"]], set()
    for clave, nombre in GRANOS.items():
        filas = datos.get(clave, [])
        dispo, fob = _buscar(filas, "Disponibles", "$/t"), _buscar(filas, "FOB MAGyP", "US$/t")
        fechas |= {f["fecha"] for f in (dispo, fob) if f and f["fecha"]}
        tabla.append([nombre, f"${_num(dispo['precio'])}" if dispo else "s/d",
                      f"US${_num(fob['precio'])}" if fob else "s/d"])
    if all(f[1] == "s/d" and f[2] == "s/d" for f in tabla[1:]):
        return Seccion(TITULO, "sin_novedades", fuente="Bolsa de Cereales", consultado=ahora,
                       nota="Mercado cerrado / dato no disponible aún.")
    nota = "Disponible: Cámara Arbitral de Rosario. FOB: precio oficial del MAGyP."
    if fechas:
        nota = f"Precios del {', '.join(sorted(fechas))}. " + nota
    return Seccion(TITULO, "ok", [Item("Fuente de la tabla:", links=[Link("Bolsa de Cereales", URL)])],
                   fuente="Bolsa de Cereales", consultado=ahora, nota=nota, tabla=tabla)
