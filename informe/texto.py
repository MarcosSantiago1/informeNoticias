"""Utilidades de texto compartidas por varias fuentes."""

import html
import re


def limpiar_html(texto: str | None) -> str:
    """Saca etiquetas HTML, decodifica entidades y colapsa espacios."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", texto or ""))).strip()


def parrafos_html(texto: str | None) -> list[str]:
    """Divide un bloque HTML en párrafos (<p>...</p>) ya limpios, sin vacíos."""
    partes = re.split(r"</p\s*>", texto or "", flags=re.I)
    return [t for t in (limpiar_html(p) for p in partes) if t]


def recortar(texto: str, maximo: int) -> str:
    return texto if len(texto) <= maximo else texto[: maximo - 1].rstrip() + "…"
