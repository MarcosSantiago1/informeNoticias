"""Cierre rápido: una efeméride del día, de Wikipedia en español ("Un día como hoy").

API de Wikimedia (gratis, sin clave), verificada en noviembre de 2026. Se prefiere una
efeméride argentina; si no hay, la primera de la lista seleccionada por Wikipedia.
"""

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import Item, Link, Seccion

TITULO = "Cierre rápido"
API = "https://api.wikimedia.org/feed/v1/wikipedia/es/onthisday/selected/{mes:02d}/{dia:02d}"
LOCALES = re.compile(r"argentin|buenos aires|r[ií]o de la plata|malvinas|rosario|c[oó]rdoba", re.I)


def elegir(eventos: list[dict]) -> dict | None:
    validos = [e for e in eventos if e.get("text") and e.get("year") is not None]
    return next((e for e in validos if LOCALES.search(e["text"])), validos[0] if validos else None)


def obtener(hoy: date | None = None) -> Seccion:
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = hoy or ahora.date()
    datos = red.get_json(API.format(mes=hoy.month, dia=hoy.day))
    evento = elegir(datos.get("selected", []))
    if not evento:
        return Seccion(TITULO, "sin_novedades", fuente="Wikipedia", consultado=ahora,
                       nota="Wikipedia no tiene efemérides seleccionadas para hoy.")
    anio = evento["year"]
    hace = hoy.year - anio if isinstance(anio, int) else None
    texto = f"Un {hoy.day}/{hoy.month} de {anio}" + (f" (hace {hace} años)" if hace else "")
    texto += f": {evento['text'].strip()}"
    paginas = evento.get("pages") or []
    url = (((paginas[0].get("content_urls") or {}).get("desktop") or {}).get("page")
           if paginas else None)
    return Seccion(TITULO, "ok", [Item(texto, links=[Link("Wikipedia", url)] if url else [])],
                   fuente="Wikipedia", consultado=ahora)
