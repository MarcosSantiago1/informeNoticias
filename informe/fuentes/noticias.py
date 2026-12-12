"""Noticias desde RSS: recolección, prefiltro por categoría, deduplicación y resumen."""

import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse  # v17: para reconocer las ediciones extranjeras
from zoneinfo import ZoneInfo

import config
from informe import red, resumen_llm
from informe.dedupe import deduplicar, normalizar
from informe.modelo import Item, Link, Noticia, Seccion, describir


def _limpiar_html(texto: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", texto or ""))).strip()


def _fecha(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        return parsedate_to_datetime(texto)
    except (TypeError, ValueError):
        return None


def edicion_extranjera(link: str) -> bool:
    """v17: True si la nota es de la edición de otro país de un medio argentino
    (p. ej. infobae.com/mexico/...). Ver config.EDICIONES_EXTRANJERAS."""
    partes = urlparse(link)
    dominio = partes.netloc.lower().removeprefix("www.")
    primera = partes.path.strip("/").split("/")[0].lower()
    return primera in getattr(config, "EDICIONES_EXTRANJERAS", {}).get(dominio, ())


def leer_feed(nombre: str, url: str) -> list[dict]:
    raiz = ET.fromstring(red.get_texto(url).encode("utf-8"))
    salida = []
    for it in raiz.iter("item"):
        link = (it.findtext("link") or "").strip()
        if edicion_extranjera(link):  # v17: afuera las notas de las ediciones de otros países
            continue
        salida.append({
            "titulo": _limpiar_html(it.findtext("title")),
            "bajada": _limpiar_html(it.findtext("description"))[:400],
            "link": link,
            "fuente": nombre,
            "fecha": _fecha(it.findtext("pubDate")),
        })
    return salida


def recolectar() -> tuple[list[Noticia], list[str]]:
    """Lee todos los feeds. Devuelve las noticias y la lista de feeds que fallaron."""
    crudas, fallidos = [], []
    for nombre, url in config.FEEDS.items():
        try:
            crudas.extend(leer_feed(nombre, url))
        except Exception as e:  # un feed caído no frena a los demás
            fallidos.append(f"{nombre} ({describir(e)})")

    limite = datetime.now(ZoneInfo(config.ZONA_HORARIA)) - timedelta(hours=config.HORAS_VENTANA)
    noticias, links_vistos = [], set()
    for c in crudas:
        if not (c["titulo"] and c["link"]) or c["link"] in links_vistos:
            continue  # la misma nota suele estar en varios feeds del mismo medio
        if c["fecha"] is not None and c["fecha"] < limite:
            continue
        links_vistos.add(c["link"])
        noticias.append(Noticia(id=len(noticias), **c))
    return noticias, fallidos


def clasificar(noticias: list[Noticia]) -> dict[str, list[Noticia]]:
    por_categoria = {}
    def coincide(texto: str, claves: list[str]) -> bool:
        return any(re.search(rf"\b{re.escape(normalizar(k))}", texto) for k in claves)

    for categoria, claves in config.CATEGORIAS.items():
        requisitos = getattr(config, "REQUISITOS_CATEGORIA", {}).get(categoria)
        exclusiones = getattr(config, "EXCLUSIONES_CATEGORIA", {}).get(categoria, [])
        elegidas = []
        for n in noticias:
            texto = normalizar(f"{n.titulo} {n.bajada}")
            if (coincide(texto, claves) and (not requisitos or coincide(texto, requisitos))
                    and not coincide(texto, exclusiones)):
                elegidas.append(n)
        elegidas = deduplicar(elegidas, config.UMBRAL_DUPLICADO)
        por_categoria[categoria] = elegidas[: config.MAX_NOTICIAS_POR_CATEGORIA]
    return por_categoria


def _como_titulares(noticias: list[Noticia]) -> list[Item]:
    items = []
    for n in noticias:
        texto = n.titulo + (f" (también en {', '.join(n.tambien_en)})" if n.tambien_en else "")
        items.append(Item(texto, links=[Link(n.fuente, n.link)]))
    return items


def obtener(usar_modelo: bool = True) -> list[Seccion]:
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    noticias, fallidos = recolectar()
    nota_feeds = f"No se pudieron leer: {', '.join(fallidos)}." if fallidos else None

    if not noticias:
        return [Seccion(c, "error", fuente="RSS", consultado=ahora,
                        nota=nota_feeds or "Ningún feed devolvió noticias.")
                for c in config.CATEGORIAS]

    secciones = []
    primera_llamada = True
    for categoria, elegidas in clasificar(noticias).items():
        if not elegidas:
            secciones.append(Seccion(categoria, "sin_novedades", fuente="RSS",
                                     consultado=ahora, nota=nota_feeds))
            continue

        items, modo = None, "titulares"
        if usar_modelo:
            try:
                if not primera_llamada:
                    time.sleep(config.PAUSA_ENTRE_LLAMADAS)
                primera_llamada = False
                items = resumen_llm.resumir(categoria, elegidas)
                modo = "resumen automático"
            except Exception as e:  # sin cuota, sin clave, respuesta inválida: caemos a titulares
                modo = f"titulares (el resumen falló: {describir(e)})"
        if items is None:
            items = _como_titulares(elegidas)

        nota = " ".join(x for x in [f"Modo: {modo}.", nota_feeds] if x)
        estado = "ok" if items else "sin_novedades"
        secciones.append(Seccion(categoria, estado, items, fuente="RSS", consultado=ahora, nota=nota))
    return secciones
