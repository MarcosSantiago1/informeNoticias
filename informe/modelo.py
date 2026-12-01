"""Estructuras de datos compartidas por todas las fuentes."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Estado = Literal["ok", "sin_novedades", "error"]


@dataclass
class Link:
    fuente: str
    url: str


@dataclass
class Item:
    texto: str
    links: list[Link] = field(default_factory=list)
    urgencia: Literal["alta", "media", "baja"] | None = None


def describir(e: Exception) -> str:
    """Nombre corto del error para las notas, con el código HTTP si lo hay (p. ej. "HTTPError 404")."""
    codigo = getattr(getattr(e, "response", None), "status_code", None)
    return f"{type(e).__name__} {codigo}" if codigo else type(e).__name__


class FormatoCambiado(ValueError):
    """La fuente respondió, pero su contenido ya no tiene la forma esperada."""


@dataclass
class Seccion:
    titulo: str
    estado: Estado
    items: list[Item] = field(default_factory=list)
    fuente: str = ""
    consultado: datetime | None = None
    nota: str | None = None  # p. ej. el error, o "resumen automático"
    tabla: list[list[str]] = field(default_factory=list)  # filas, la primera es el encabezado


@dataclass
class Noticia:
    id: int
    titulo: str
    bajada: str
    link: str
    fuente: str
    fecha: datetime | None
    tambien_en: list[str] = field(default_factory=list)
