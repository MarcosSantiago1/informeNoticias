"""Clima global y ambiente: alertas de desastres de GDACS y noticias ambientales de las últimas horas.

- GDACS (Sistema Global de Alertas de Desastres, ONU + Comisión Europea): RSS público, sin clave.
  Se toman solo alertas naranjas o rojas publicadas o actualizadas en la ventana de horas.
  Las sequías se ignoran: son eventos de meses que GDACS actualiza todos los días.
- Noticias: los RSS de config.FEEDS_AMBIENTE (verificados en noviembre de 2026). Como en el
  resto del informe, el modelo resume y el código valida que cada punto cite noticias reales.
"""

import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.fuentes import feeds_resumidos
from informe.modelo import Item, Link, Seccion, describir

TITULO = "Clima global y ambiente"
GDACS = "https://www.gdacs.org/xml/rss.xml"
NS = {"gdacs": "http://www.gdacs.org"}
TIPOS = {"EQ": "Sismo", "TC": "Ciclón tropical", "FL": "Inundación", "VO": "Volcán",
         "WF": "Incendio forestal", "DR": "Sequía"}
NIVELES = {"Red": "roja", "Orange": "naranja"}
MAX_NOTICIAS = 2
MAX_ALERTAS = 2

ENFOQUE = ("Incluí solo hechos climáticos o ambientales críticos a nivel mundial de las últimas "
           "24 horas: desastres, récords, decisiones o acuerdos internacionales, informes "
           "científicos con datos nuevos. Cada punto debe tener un dato concreto y un lugar. "
           f"Devolvé como máximo {MAX_NOTICIAS} puntos, los más importantes.")
URGENCIA = ('urgencia "alta" solo si hay un desastre en curso con víctimas o evacuaciones masivas; '
            'si no, "media" o "baja".')


def _fecha(texto: str | None) -> datetime | None:
    try:
        return parsedate_to_datetime(texto) if texto else None
    except (TypeError, ValueError):
        return None


def alertas_gdacs(xml: str, desde: datetime) -> list[Item]:
    raiz = ET.fromstring(xml.encode("utf-8"))
    alertas = []
    for it in raiz.iter("item"):
        nivel = it.findtext("gdacs:alertlevel", "", NS)
        tipo = it.findtext("gdacs:eventtype", "", NS)
        if nivel not in NIVELES or tipo == "DR":
            continue
        fechas = [_fecha(it.findtext("pubDate")), _fecha(it.findtext("gdacs:datemodified", None, NS))]
        reciente = max((f for f in fechas if f), default=None)
        if reciente is None or reciente < desde:
            continue
        pais = it.findtext("gdacs:country", "", NS).strip() or "ubicación sin informar"
        severidad = it.findtext("gdacs:severity", "", NS).strip()
        nombre = it.findtext("gdacs:eventname", "", NS).strip()
        texto = f"Alerta {NIVELES[nivel]} GDACS · {TIPOS.get(tipo, tipo)}"
        texto += f" {nombre}" if nombre else ""
        texto += f" en {pais}" + (f": {severidad}" if severidad else "") + "."
        link = (it.findtext("link") or "").strip().replace("http://", "https://", 1)
        alertas.append((nivel != "Red", reciente,
                        Item(texto, links=[Link("GDACS", link)] if link else [],
                             urgencia="alta" if nivel == "Red" else "media")))
    alertas.sort(key=lambda a: (a[0], -a[1].timestamp()))
    return [a[2] for a in alertas[:MAX_ALERTAS]]


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    desde = ahora - timedelta(hours=config.HORAS_VENTANA)
    notas, fuentes_ok = [], 0

    try:
        alertas = alertas_gdacs(red.get_texto(GDACS), desde)
        fuentes_ok += 1
    except Exception as e:
        alertas = []
        notas.append(f"No se pudo leer GDACS ({describir(e)}).")

    noticias, fallidos = feeds_resumidos.recolectar(config.FEEDS_AMBIENTE, desde)
    fuentes_ok += len(config.FEEDS_AMBIENTE) - len(fallidos)
    if fallidos:
        notas.append(f"No se pudieron leer: {', '.join(fallidos)}.")

    items = []
    if noticias:
        items, modo = feeds_resumidos.resumir_o_titulares(
            TITULO, noticias, usar_modelo, MAX_NOTICIAS, ENFOQUE, URGENCIA)
        notas.insert(0, f"Noticias: {modo}.")

    items = alertas + items
    if fuentes_ok == 0:
        return Seccion(TITULO, "error", fuente="GDACS + RSS", consultado=ahora,
                       nota=" ".join(notas) or "No respondió ninguna fuente.")
    if not items:
        notas.insert(0, "Sin alertas GDACS naranjas o rojas ni noticias ambientales en las "
                        f"últimas {config.HORAS_VENTANA} horas.")
        return Seccion(TITULO, "sin_novedades", fuente="GDACS + RSS", consultado=ahora,
                       nota=" ".join(notas))
    return Seccion(TITULO, "ok", items, fuente="GDACS + RSS", consultado=ahora, nota=" ".join(notas))
