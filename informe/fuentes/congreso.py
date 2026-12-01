"""Congreso Nacional: actividad de hoy en Diputados y el Senado, a partir de noticias parlamentarias.

Las agendas oficiales (hcdn.gob.ar y senado.gob.ar) tienen protección contra lectores
automáticos (verificado en noviembre de 2026), así que no se pueden leer desde GitHub Actions.
En su lugar se usan los RSS de config.FEEDS_CONGRESO (Parlamentario.com, Infobae Política),
filtrados por palabras del trabajo legislativo. Con modelo, se resume solo lo que esté
agendado para hoy; sin modelo, salen los titulares. Siempre se agregan los links a las
agendas oficiales para chequear.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import config
from informe.fuentes import feeds_resumidos
from informe.modelo import Item, Link, Seccion

TITULO = "Congreso Nacional (agenda del día)"
SIN_ACTIVIDAD = "Sin sesiones ni reuniones de comisión relevantes en agenda hoy."
AGENDA_DIPUTADOS = "https://www.hcdn.gob.ar/comisiones/agenda/"
AGENDA_SENADO = "https://www.senado.gob.ar/parlamentario/Agenda/AgendaWeb/{d},{m},{a}?agendaCompleta"
MAXIMO = 3

CLAVES = ["sesion", "sesiona", "recinto", "comision", "plenario", "dictamen", "diputados",
          "senado", "senadores", "camara baja", "camara alta", "media sancion", "bicameral",
          "proyecto de ley", "quorum", "interpelacion", "informe de gestion"]

ENFOQUE = ("Incluí solo lo que esté agendado para HOY ({hoy}) en el Congreso Nacional: sesiones en el "
           "recinto de Diputados o del Senado, reuniones de comisión, plenarios, dictámenes o "
           "visitas de funcionarios. Indicá la cámara, el tema y, si figura, la ley o el proyecto. "
           "Si una noticia no dice que la actividad es hoy, no la incluyas. "
           f"Como máximo {MAXIMO} puntos. Si no hay nada agendado para hoy, devolvé una lista vacía.")
URGENCIA = 'urgencia "alta" solo para una sesión en el recinto con una ley de alto impacto; si no, "media".'


def links_oficiales(hoy: date) -> list[Link]:
    return [Link("Agenda Diputados", AGENDA_DIPUTADOS),
            Link("Agenda Senado", AGENDA_SENADO.format(d=hoy.day, m=hoy.month, a=hoy.year))]


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = ahora.date()
    desde = ahora - timedelta(hours=config.HORAS_VENTANA)
    noticias, fallidos = feeds_resumidos.recolectar(config.FEEDS_CONGRESO, desde, claves=CLAVES)
    notas = [f"No se pudieron leer: {', '.join(fallidos)}."] if fallidos else []
    oficiales = links_oficiales(hoy)

    if len(fallidos) == len(config.FEEDS_CONGRESO):
        return Seccion(TITULO, "error", [Item("Agendas oficiales para consultar:", links=oficiales)],
                       fuente="RSS parlamentarios", consultado=ahora, nota=" ".join(notas))

    items, modo = [], None
    if noticias:
        items, modo = feeds_resumidos.resumir_o_titulares(
            TITULO, noticias, usar_modelo, MAXIMO,
            ENFOQUE.format(hoy=f"{hoy.day}/{hoy.month}/{hoy.year}"), URGENCIA)

    if not items:
        items = [Item(SIN_ACTIVIDAD, links=oficiales)]
        notas.insert(0, "Según las noticias parlamentarias de las últimas 24 h; "
                        "confirmalo en las agendas oficiales.")
        return Seccion(TITULO, "sin_novedades", items, fuente="RSS parlamentarios",
                       consultado=ahora, nota=" ".join(notas))

    items[-1].links += oficiales
    if modo and modo.startswith("titulares"):
        notas.insert(0, f"Modo: {modo}. Sin resumen no se puede filtrar solo lo agendado para hoy: "
                        "son las noticias legislativas más recientes.")
    else:
        notas.insert(0, f"Modo: {modo}, solo actividad agendada para hoy según los medios.")
    return Seccion(TITULO, "ok", items, fuente="RSS parlamentarios", consultado=ahora,
                   nota=" ".join(notas))
