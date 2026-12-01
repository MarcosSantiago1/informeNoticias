"""Lógica común de las secciones armadas con RSS + resumen validado (ambiente, salud, Congreso).

Recolecta los feeds, descarta lo que sea más viejo que la ventana, filtra (opcional) por
palabras clave, une duplicados y, si hay modelo, resume con las mismas garantías que las
noticias locales: cada punto cita noticias reales y los links salen de nuestros datos.
Sin modelo, muestra los titulares más recientes.
"""

import os
import re
import time
from datetime import datetime, timedelta

import config
from informe import resumen_llm
from informe.dedupe import deduplicar, normalizar
from informe.fuentes.noticias import leer_feed
from informe.modelo import Item, Link, Noticia, Seccion, describir


def _patron(clave: str) -> str:
    """Las claves cortas ("ia", "g20", "ley") van como palabra entera; las largas, como prefijo."""
    return rf"\b{re.escape(clave)}\b" if len(clave) < 4 else rf"\b{re.escape(clave)}"


def recolectar(feeds: dict[str, str], desde: datetime,
               claves: list[str] | None = None) -> tuple[list[Noticia], list[str]]:
    crudas, fallidos = [], []
    for nombre, url in feeds.items():
        try:
            crudas.extend(leer_feed(nombre, url))
        except Exception as e:  # un feed caído no frena a los demás
            fallidos.append(f"{nombre} ({describir(e)})")
    claves_n = [normalizar(k) for k in claves or []]
    noticias, vistos = [], set()
    for c in sorted(crudas, key=lambda c: c["fecha"] or desde, reverse=True):
        if not (c["titulo"] and c["link"]) or c["link"] in vistos:
            continue
        if c["fecha"] is not None and c["fecha"] < desde:
            continue
        texto = normalizar(f"{c['titulo']} {c['bajada']}")
        if claves_n and not any(re.search(_patron(k), texto) for k in claves_n):
            continue
        vistos.add(c["link"])
        noticias.append(Noticia(id=len(noticias), **c))
    noticias = deduplicar(noticias, config.UMBRAL_DUPLICADO)
    return noticias[: config.MAX_NOTICIAS_POR_CATEGORIA], fallidos


def resumir_o_titulares(titulo: str, noticias: list[Noticia], usar_modelo: bool, maximo: int,
                        enfoque: str, criterio_urgencia: str,
                        validar_cifras: bool = False) -> tuple[list[Item], str]:
    """Devuelve (ítems, modo). Con modelo, el resumen puede devolver 0 ítems: nada relevante."""
    if usar_modelo:
        try:
            if os.environ.get("GEMINI_API_KEY"):
                time.sleep(config.PAUSA_ENTRE_LLAMADAS)  # comparte la cuota por minuto
            items = resumen_llm.resumir(titulo, noticias, enfoque=enfoque,
                                        criterio_urgencia=criterio_urgencia,
                                        validar_cifras=validar_cifras)
            return items[:maximo], "resumen automático"
        except Exception as e:
            modo = f"titulares (el resumen falló: {describir(e)})"
    else:
        modo = "titulares (los más recientes)"
    return [Item(n.titulo, links=[Link(n.fuente, n.link)]) for n in noticias[:maximo]], modo


def seccion(titulo: str, feeds: dict[str, str], ahora: datetime, usar_modelo: bool, maximo: int,
            enfoque: str, criterio_urgencia: str, fuente: str, sin_novedades: str,
            horas: int | None = None, claves: list[str] | None = None,
            validar_cifras: bool = False) -> Seccion:
    """Sección completa a partir de feeds: error si no respondió ninguno, sin novedades si no
    quedó nada relevante, y si no, el resumen (o los titulares) con su nota."""
    horas = horas or config.HORAS_VENTANA
    noticias, fallidos = recolectar(feeds, ahora - timedelta(hours=horas), claves)
    notas = [f"No se pudieron leer: {', '.join(fallidos)}."] if fallidos else []
    if feeds and len(fallidos) == len(feeds):
        return Seccion(titulo, "error", fuente=fuente, consultado=ahora, nota=" ".join(notas))
    items, modo = [], None
    if noticias:
        items, modo = resumir_o_titulares(titulo, noticias, usar_modelo, maximo, enfoque,
                                          criterio_urgencia, validar_cifras)
    if not items:
        notas.insert(0, sin_novedades)
        return Seccion(titulo, "sin_novedades", fuente=fuente, consultado=ahora,
                       nota=" ".join(notas))
    notas.insert(0, f"Modo: {modo}.")
    return Seccion(titulo, "ok", items, fuente=fuente, consultado=ahora, nota=" ".join(notas))
