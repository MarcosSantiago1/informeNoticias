"""Normalización de texto y eliminación de titulares duplicados.

Usa difflib (biblioteca estándar). Si más adelante querés detectar duplicados
redactados muy distinto, este es el lugar para cambiar a embeddings
(sentence-transformers) sin tocar el resto del código.
"""

import re
import unicodedata
from difflib import SequenceMatcher

from informe.modelo import Noticia


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto)
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", sin_tildes.lower())).strip()


def similitud(a: str, b: str) -> float:
    return SequenceMatcher(None, normalizar(a), normalizar(b)).ratio()


def deduplicar(noticias: list[Noticia], umbral: float) -> list[Noticia]:
    """Se queda con la primera aparición y anota en qué otros medios salió."""
    unicas: list[Noticia] = []
    for n in noticias:
        repetida = next((u for u in unicas if similitud(u.titulo, n.titulo) >= umbral), None)
        if repetida is None:
            unicas.append(n)
        elif n.fuente != repetida.fuente and n.fuente not in repetida.tambien_en:
            repetida.tambien_en.append(n.fuente)
    return unicas
