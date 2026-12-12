"""Arma el HTML del informe a partir de las secciones."""

import re
from datetime import datetime
from pathlib import Path

import config
from jinja2 import Environment, FileSystemLoader, select_autoescape

from informe import bloques as esquema
from informe.modelo import Seccion

PLANTILLAS = Path(__file__).resolve().parent.parent / "plantillas"

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_larga(d: datetime) -> str:
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"


PARCIAL = re.compile(r"No se (?:pudo consultar|pudieron leer)(?: del SMN)?: (.+?)\.(?=\s|$)")


def motivo(texto: str) -> str:
    """Explica en palabras simples por qué falló una fuente, a partir del error."""
    t = texto or ""
    if "FormatoCambiado" in t or "formato" in t.lower():
        return "la página cambió de formato"
    if re.search(r"\b(404|410)\b", t):
        return "la dirección (endpoint) cambió o ya no existe"
    if re.search(r"\b(401|403)\b", t):
        return "la fuente bloqueó el acceso"
    if re.search(r"\b429\b|Too Many Requests", t):  # v17
        return "la fuente frenó las consultas (demasiados pedidos seguidos)"
    if re.search(r"\b5\d\d\b", t):
        return "el servidor de la fuente tuvo un error"
    if re.search(r"Timeout|ConnectionError|ConnectTimeout|ReadTimeout", t):
        return "la fuente no respondió"
    if re.search(r"JSONDecodeError|KeyError|IndexError|ValueError|ParseError|StopIteration|AttributeError", t):
        return "la respuesta cambió de forma"
    return "error inesperado"


def fallas(secciones: list[Seccion]) -> list[tuple[str, str]]:
    """[(qué falló, por qué)]: secciones enteras caídas y partes caídas dentro de una sección."""
    salida = []
    for s in secciones:
        if s.estado == "error":
            salida.append((s.titulo, motivo(s.nota or "")))
            continue
        for parte in PARCIAL.findall(s.nota or ""):
            for p in re.split(r",\s*(?![^()]*\))", parte):
                nombre = re.sub(r"\s*\(.*\)$", "", p).strip()
                salida.append((f"{s.titulo} → {nombre}", motivo(p)))
        if "La API no respondió" in (s.nota or ""):
            salida.append((s.titulo, "la fuente no respondió; se muestran los últimos valores guardados"))
    return salida


def generar_html(secciones: list[Seccion], ahora: datetime, demo: bool = False) -> str:
    entorno = Environment(loader=FileSystemLoader(PLANTILLAS),
                          autoescape=select_autoescape(["html", "j2"]))
    destacados = [(s.titulo, it) for s in secciones for it in s.items if it.urgencia == "alta"]
    caidas = fallas(secciones)
    bloques, dato, sueltas = esquema.armar(secciones)
    return entorno.get_template("informe.html.j2").render(
        bloques=bloques,
        dato=dato,
        sueltas=sueltas,
        destacados=destacados,
        caidas=caidas,
        fecha=fecha_larga(ahora),
        hora=ahora.strftime("%H:%M"),
        demo=demo,
        version=getattr(config, "VERSION", ""),
    )
