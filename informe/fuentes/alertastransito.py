"""Cortes programados del día en CABA, del "Pronóstico de Piquetes" de AlertasTransito.

alertastransito.com/p/pronostico-de-piquetes.html es una página que su equipo actualiza a mano
con las movilizaciones, eventos y obras de cada día (verificada en noviembre de 2026; el robots.txt
permite lectores). Se toma solo el bloque cuyo encabezado "📅" nombra el día de hoy: si todavía
no lo publicaron, se dice y no se muestra el de otro día. Dentro del bloque se descartan los
cortes cuyo horario menciona solo otros días de la semana.
"""

import html
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import FormatoCambiado, Item, Link, Seccion
from informe.texto import recortar

TITULO = "Cortes programados de hoy"
URL = "https://www.alertastransito.com/p/pronostico-de-piquetes.html"
MAXIMO = 5
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
CORTE = re.compile(r"^(❌|🚫|⛔|🚧|⚠️|✊|📢)")
PRIORIDAD = re.compile(r"movilizac|marcha|piquete|paro|protesta|concentraci|acto\b|manifestac", re.I)


def _sin_tildes(texto: str) -> str:
    return (texto.lower().replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u"))


def lineas(pagina: str) -> list[str]:
    """Texto de la página, una línea por bloque (como lo ve una persona)."""
    m = re.search(r"""<[^>]*class=["'][^"']*post-body""", pagina)
    cuerpo = pagina[m.start():] if m else pagina
    cuerpo = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", cuerpo)
    cuerpo = re.sub(r"(?i)<br\s*/?>|</(div|p|li|h\d)>", "\n", cuerpo)
    texto = html.unescape(re.sub(r"<[^>]+>", "", cuerpo))
    return [re.sub(r"\s+", " ", l).strip() for l in texto.split("\n") if l.strip()]


def bloque_de_hoy(todas: list[str], hoy) -> list[str] | None:
    """Líneas bajo el encabezado "📅" que nombra el día de hoy, hasta el próximo encabezado o separador."""
    dia = rf"\b{hoy.day}\b"
    for i, l in enumerate(todas):
        if l.startswith("📅") and re.search(dia, l) and MESES[hoy.month - 1] in _sin_tildes(l):
            salida = []
            for siguiente in todas[i + 1:]:
                if siguiente.startswith("📅") or re.fullmatch(r"\.{8,}", siguiente):
                    break
                salida.append(siguiente)
            return salida
    return None


def _es_de_hoy(horario: str, hoy) -> bool:
    texto = _sin_tildes(horario)
    nombrados = [d for d in DIAS if re.search(rf"\b{d}", texto)]
    return not nombrados or DIAS[hoy.weekday()] in nombrados


def cortes(bloque: list[str], hoy) -> list[tuple[str, str]]:
    """[(texto, horario)] de los cortes de hoy, con el nombre del evento adelante."""
    salida, evento, pendientes = [], "", []

    def cerrar(horario: str = ""):
        nonlocal pendientes
        if pendientes and _es_de_hoy(horario, hoy):
            for p in pendientes:
                salida.append((f"{evento}: {p}" if evento else p, horario))
        pendientes = []

    for l in bloque:
        if l.lower().startswith("horario"):
            cerrar(l.split(":", 1)[-1].strip())
        elif CORTE.match(l):
            texto = CORTE.sub("", l).lstrip("🚗 ").strip()
            # un "🚫 Sábado 27 de noviembre, ..." con un día que no es hoy queda afuera
            if _es_de_hoy(texto[:40], hoy):
                pendientes.append(texto)
        elif l.startswith(("↗", "*", "NUESTRA")) or l.isupper():
            continue
        else:
            cerrar()
            evento = "" if l.lower().startswith("cortes por") else l
    cerrar()
    return salida


def obtener(ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = ahora.date()
    todas = lineas(red.get_texto(URL))
    if not any(l.startswith("📅") for l in todas):
        raise FormatoCambiado("la página ya no tiene encabezados de día (📅)")
    bloque = bloque_de_hoy(todas, hoy)
    if bloque is None:
        return Seccion(TITULO, "sin_novedades", fuente="AlertasTransito", consultado=ahora,
                       nota="AlertasTransito todavía no publicó el pronóstico de hoy.")
    lista = cortes(bloque, hoy)
    if not lista:
        return Seccion(TITULO, "sin_novedades", fuente="AlertasTransito", consultado=ahora,
                       nota="Sin cortes programados para hoy según AlertasTransito.")
    lista.sort(key=lambda c: not PRIORIDAD.search(c[0]))  # movilizaciones primero
    items = [Item(recortar(texto, 200) + (f" ({horario})" if horario else ""),
                  urgencia="media" if PRIORIDAD.search(texto) else "baja")
             for texto, horario in lista[:MAXIMO]]
    items[-1].links = [Link("AlertasTransito", URL)]
    nota = "Pronóstico de piquetes y cortes programados de AlertasTransito."
    if len(lista) > MAXIMO:
        nota += f" Hay {len(lista) - MAXIMO} cortes más en la fuente."
    return Seccion(TITULO, "ok", items, fuente="AlertasTransito", consultado=ahora, nota=nota)
