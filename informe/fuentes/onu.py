"""Agenda del día del Consejo de Seguridad y la Asamblea General (Journal of the United Nations).

Usa la API pública que alimenta journal.un.org (sin clave). Verificada en noviembre de 2026:
- /api/v2/meetings/all/AAAA-MM-DD     → reuniones del día en Nueva York, agrupadas por órgano.
- /api/v2/meetings/official/<id>      → detalle de una reunión, con el orden del día en HTML.

Es una API interna de la web, no documentada: si un día cambia, esta sección sale como
"no se pudo consultar" y el resto del informe sigue igual.
"""

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import Item, Link, Seccion
from informe.texto import limpiar_html, recortar

TITULO = "Naciones Unidas (agenda del día)"
API = "https://journal-api.un.org/api/v2/meetings"
WEB = "https://journal.un.org/en/new-york"
NUEVA_YORK = ZoneInfo("America/New_York")

# Órganos de la Asamblea General que entran (el resto, como la ACABQ, se deja afuera).
ORGANOS_AG = {
    "General Assembly": "Asamblea General (plenario)",
    "First Committee": "AG · Primera Comisión (desarme)",
    "Second Committee": "AG · Segunda Comisión (economía)",
    "Third Committee": "AG · Tercera Comisión (DD. HH.)",
    "Fourth Committee": "AG · Cuarta Comisión (descolonización)",
    "Fifth Committee": "AG · Quinta Comisión (presupuesto)",
    "Sixth Committee": "AG · Sexta Comisión (jurídica)",
}
MAX_TEMAS = 3        # temas del orden del día por reunión
MAX_CARACTERES = 300


def _hora_local(inicio: str) -> str:
    """'2026-11-24T10:00:00' (hora de Nueva York) → '12:00' en la zona del informe."""
    try:
        d = datetime.fromisoformat(inicio).replace(tzinfo=NUEVA_YORK)
    except (TypeError, ValueError):
        return ""
    return d.astimezone(ZoneInfo(config.ZONA_HORARIA)).strftime("%H:%M")


def temas_del_orden_del_dia(agenda_html: str) -> list[str]:
    """Convierte el orden del día en una lista de temas legibles.

    Los ítems vienen como <p class="indent0"> (tema) y <p class="indent1"> (subtema).
    Se descarta "Adoption of the agenda" y, si un tema tiene subtemas, se muestran juntos.
    """
    temas: list[list[str]] = []
    for nivel, cuerpo in re.findall(r"""<p[^>]*class=["']indent(\d)["'][^>]*>(.*?)</p>""",
                                    agenda_html or "", flags=re.S | re.I):
        texto = limpiar_html(cuerpo)
        if not texto or texto.lower().startswith("adoption of the agenda"):
            continue
        if nivel == "0" or not temas:
            temas.append([texto])
        else:
            temas[-1].append(texto)
    salida = []
    for tema, *subtemas in temas:
        salida.append(f"{tema}: {', '.join(subtemas)}" if subtemas else tema)
    return salida


def _reuniones(datos: dict) -> list[tuple[str, dict]]:
    """Filtra las reuniones oficiales del CS y de la AG (plenario y comisiones principales)."""
    elegidas = []
    for grupo in (datos.get("officialMeetings") or {}).get("groups", []):
        nombre_grupo = grupo.get("groupNameTitle", "")
        for sesion in grupo.get("sessions", []):
            nombre = sesion.get("name", "")
            if nombre_grupo == "Security Council":
                organo = "Consejo de Seguridad"
            elif nombre_grupo == "General Assembly" and nombre in ORGANOS_AG:
                organo = ORGANOS_AG[nombre]
            else:
                continue
            for m in sesion.get("meetings", []):
                elegidas.append((organo, m))
    # Primero el Consejo de Seguridad, después por hora.
    elegidas.sort(key=lambda om: (om[0] != "Consejo de Seguridad", om[1].get("startDate", "")))
    return elegidas


def obtener(hoy: date | None = None) -> Seccion:
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = hoy or ahora.date()
    datos = red.get_json(f"{API}/all/{hoy.isoformat()}")
    reuniones = _reuniones(datos)
    url_dia = f"{WEB}/all/{hoy.isoformat()}"

    if not reuniones:
        return Seccion(TITULO, "sin_novedades", fuente="UN Journal", consultado=ahora,
                       nota="Sin reuniones oficiales del Consejo de Seguridad ni de la "
                            "Asamblea General en el Journal de hoy.")

    items, sin_detalle = [], 0
    for organo, m in reuniones:
        numero = limpiar_html(m.get("meetingNumber"))
        hora = _hora_local(m.get("startDate", ""))
        encabezado = " · ".join(x for x in [organo, hora, numero] if x)
        if m.get("isCancelled"):
            items.append(Item(f"{encabezado}: cancelada."))
            continue

        temas = []
        try:
            detalle = red.get_json(f"{API}/official/{m['id']}")
            temas = temas_del_orden_del_dia((detalle.get("agenda") or {}).get("en", ""))
        except Exception:
            sin_detalle += 1  # sin orden del día igual mostramos que hay reunión

        texto = encabezado
        if temas:
            texto += ": " + recortar("; ".join(temas[:MAX_TEMAS]), MAX_CARACTERES)
        if m.get("isClosed"):
            texto += " (a puerta cerrada)"
        link = f"{WEB}/meeting/officials/{m['id']}/{hoy.isoformat()}"
        items.append(Item(texto, links=[Link("UN Journal", link)]))

    nota = "Horarios convertidos a hora de Buenos Aires. Temas en inglés, como los publica la ONU."
    if sin_detalle:
        nota += f" No se pudo leer el orden del día de {sin_detalle} reunión(es)."
    items[-1].links.append(Link("Journal completo", url_dia))
    return Seccion(TITULO, "ok", items, fuente="UN Journal", consultado=ahora, nota=nota)
