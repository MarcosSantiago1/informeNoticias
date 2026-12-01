"""Nuevos discos: lanzamientos del viernes (o de hoy, si es viernes) y de las últimas 48 horas.

Fuente: las listas "List of <año> albums" de Wikipedia en inglés, leídas con la API de
MediaWiki (gratis, sin clave). Verificado en noviembre de 2026: la lista del año es un índice
que apunta a "List of 2026 albums (January–June)" y "(July–December)", y cada mes es una
tabla con fecha, artista, álbum, género, sello y referencia.

No hay ranking de popularidad: como aproximación se priorizan los discos que ya tienen
artículo propio en Wikipedia, después los de artistas con artículo y después los que
informan género. Los datos (artista, título, género, sello) salen tal cual de la tabla.
"""

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import Item, Link, Seccion

TITULO = "Nuevos discos"
API = "https://en.wikipedia.org/w/api.php"
WIKI = "https://en.wikipedia.org/wiki/"
MESES = ["January", "February", "March", "April", "May", "June", "July", "August",
         "September", "October", "November", "December"]
MAXIMO = 5
VIERNES = 4


def fechas_a_buscar(hoy: date) -> tuple[date, list[date]]:
    """Devuelve (viernes de referencia, días de "estreno sorpresa" de las últimas 48 h)."""
    if hoy.weekday() == VIERNES:
        return hoy, []
    viernes = hoy - timedelta(days=(hoy.weekday() - VIERNES) % 7)
    recientes = [hoy - timedelta(days=d) for d in (0, 1, 2)]
    return viernes, [d for d in recientes if d > viernes]


def limpiar_celda(texto: str) -> str:
    texto = re.sub(r"<ref[^>]*/>", "", texto)
    texto = re.sub(r"<ref[^>]*>.*?</ref>", "", texto, flags=re.S)
    texto = re.sub(r"<br\s*/?>", " ", texto, flags=re.I)
    texto = re.sub(r"\{\{[^{}]*\}\}", "", texto)
    texto = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", texto)
    texto = re.sub(r"\[\[([^\]]+)\]\]", r"\1", texto)
    texto = re.sub(r"'{2,}", "", texto)
    texto = re.sub(r"<[^>]+>", "", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _articulo(celda: str) -> str | None:
    m = re.search(r"\[\[([^\]|]+)", celda)
    return m.group(1).strip() if m else None


def parsear_mes(wikitexto: str, anio: int, mes: int) -> list[dict]:
    """Extrae las filas de la tabla del mes ("=== November ===")."""
    nombre = MESES[mes - 1]
    inicio = re.search(rf"^===?\s*{nombre}\s*===?\s*$", wikitexto, flags=re.M)
    if not inicio:
        return []
    fin = re.search(r"^==", wikitexto[inicio.end():], flags=re.M)
    seccion = wikitexto[inicio.end(): inicio.end() + fin.start()] if fin else wikitexto[inicio.end():]

    discos, dia = [], None
    for fila in re.split(r"\n\|-", seccion):
        celdas = []
        for linea in fila.strip("\n").splitlines():
            if linea.startswith("!"):
                m = re.search(rf"{nombre}\s*(?:<br\s*/?>)?\s*(\d{{1,2}})", linea)
                if m:
                    dia = int(m.group(1))
            elif linea.startswith("|") and not linea.startswith(("|+", "|}", "|-")):
                celdas.extend(c for c in linea[1:].split("||"))
            elif celdas:
                celdas[-1] += "\n" + linea  # celda que sigue en la línea siguiente
        if dia is None or len(celdas) < 2:
            continue
        celdas += [""] * (4 - len(celdas))
        artista, album, genero, sello = celdas[:4]
        try:
            fecha = date(anio, mes, dia)
        except ValueError:
            continue
        discos.append({
            "fecha": fecha,
            "artista": limpiar_celda(artista),
            "album": limpiar_celda(album),
            "genero": limpiar_celda(genero),
            "sello": limpiar_celda(sello),
            "articulo": _articulo(album) if "[[" in album else None,
            "puntaje": 2 * ("[[" in album) + ("[[" in artista) + bool(limpiar_celda(genero)),
        })
    return [d for d in discos if d["artista"] and d["album"]]


def _wikitexto(pagina: str) -> str:
    datos = red.get_json(API, params={
        "action": "parse", "page": pagina, "prop": "wikitext",
        "format": "json", "formatversion": "2", "redirects": "1",
    })
    return datos["parse"]["wikitext"]


def _pagina_del_mes(anio: int, mes: int) -> str:
    """Wikitexto que contiene la tabla del mes. Sigue el índice si la lista está partida."""
    indice = _wikitexto(f"List of {anio} albums")
    if re.search(rf"^===?\s*{MESES[mes - 1]}\s*===?\s*$", indice, flags=re.M):
        return indice
    for sub in re.findall(rf"\[\[(List of {anio} albums \(([A-Za-z]+)[–-]([A-Za-z]+)\))\]\]", indice):
        titulo, desde, hasta = sub
        if desde in MESES and hasta in MESES and MESES.index(desde) < mes <= MESES.index(hasta) + 1:
            return _wikitexto(titulo)
    raise LookupError(f"No encontré la lista de discos de {MESES[mes - 1]} {anio}")


def obtener(hoy: date | None = None) -> Seccion:
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = hoy or ahora.date()
    viernes, recientes = fechas_a_buscar(hoy)
    buscadas = {viernes, *recientes}

    discos = []
    for anio, mes in sorted({(d.year, d.month) for d in buscadas}):
        discos += [d for d in parsear_mes(_pagina_del_mes(anio, mes), anio, mes)
                   if d["fecha"] in buscadas]

    if not discos:
        return Seccion(TITULO, "sin_novedades", fuente="Wikipedia", consultado=ahora,
                       nota=f"La lista de Wikipedia no registra lanzamientos para el "
                            f"{viernes.day}/{viernes.month} ni para las últimas 48 horas.")

    # Primero los de las últimas 48 h con buen puntaje, después el viernes; estable por orden.
    discos.sort(key=lambda d: -d["puntaje"])
    elegidos = discos[:MAXIMO]

    items = []
    for d in elegidos:
        genero = d["genero"] or "género no informado"
        texto = f"{d['artista']} – «{d['album']}» ({genero})"
        if d["sello"]:
            texto += f" · sello {d['sello']}"
        if d["fecha"] != viernes:
            texto += f" · salió el {d['fecha'].day}/{d['fecha'].month}"
        links = [Link("Wikipedia", WIKI + d["articulo"].replace(" ", "_"))] if d["articulo"] else []
        items.append(Item(texto, links=links))

    referencia = "de hoy" if viernes == hoy else f"del viernes {viernes.day}/{viernes.month}"
    nota = (f"Lanzamientos {referencia}" + (" y de las últimas 48 horas" if recientes else "")
            + f", según Wikipedia ({len(discos)} en total; se muestran {len(elegidos)}).")
    return Seccion(TITULO, "ok", items, fuente="Wikipedia", consultado=ahora, nota=nota)
