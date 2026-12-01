"""Boletín Oficial: decretos y resoluciones de la primera sección de hoy.

Lee el HTML de la primera sección (boletinoficial.gob.ar/seccion/primera), verificado en
noviembre de 2026. Con Gemini se eligen las normas de alto impacto económico, agropecuario o
regulatorio; sin Gemini se descartan los trámites de rutina (designaciones, recursos, etc.) y
se muestran las primeras normas de los organismos económicos.
"""

import html
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.fuentes import feeds_resumidos
from informe.modelo import FormatoCambiado, Item, Link, Noticia, Seccion

TITULO = "Boletín Oficial / Regulación"
URL = "https://www.boletinoficial.gob.ar/seccion/primera"
BASE = "https://www.boletinoficial.gob.ar"
MAXIMO = 2
RUTINA = re.compile(r"designa|recház|rechaz|dase por|prorróga|prorroga.*(designación|funciones)|"
                    r"licencia|renuncia|asignación transitoria|sumario|recurso", re.I)
ORGANISMOS_CLAVE = re.compile(r"econom|hacienda|banco central|arca|aduana|agricultura|ganader|"
                              r"senasa|energ|enre|enargas|transporte|comercio|industria|producci|"
                              r"trabajo|cnv|superintendencia|tributari|presupuesto|regulador", re.I)

ENFOQUE = ("Incluí solo las normas publicadas hoy con alto impacto económico, agropecuario, energético, "
           "tributario, cambiario o regulatorio para personas o empresas (retenciones, aranceles, "
           "tarifas, impuestos, regímenes de importación o exportación, desregulaciones). Ignorá "
           "designaciones y trámites internos. Indicá número de norma y qué cambia. "
           f"Como máximo {MAXIMO} puntos.")
URGENCIA = 'urgencia "alta" solo si cambia precios, impuestos o tarifas desde hoy; si no, "media".'


def _texto(fragmento: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragmento))).strip()


def parsear(pagina: str) -> list[dict]:
    """[{rubro, organismo, norma, sumilla, link, fecha}] de la primera sección."""
    salida, rubro = [], ""
    for m in re.finditer(r'<h5 class="seccion-rubro[^"]*">(.*?)</h5>|'
                         r'<a href="(/detalleAviso/primera/\d+/(\d{8}))"[^>]*>(.*?)</a>',
                         pagina, flags=re.S):
        if m.group(1) is not None:
            rubro = _texto(m.group(1))
            continue
        cuerpo = m.group(4)
        organismo = _texto((re.search(r'<p class="item">(.*?)</p>', cuerpo, re.S) or [None, ""])[1])
        detalles = [_texto(d) for d in re.findall(r'<p class="item-detalle"\s*>(.*?)</p>', cuerpo, re.S)]
        norma = detalles[0] if detalles else ""
        sumilla = detalles[1] if len(detalles) > 1 else ""
        f = m.group(3)
        salida.append({"rubro": rubro, "organismo": organismo, "norma": norma, "sumilla": sumilla,
                       "link": BASE + m.group(2), "fecha": date(int(f[:4]), int(f[4:6]), int(f[6:]))})
    return salida


def relevantes_sin_modelo(normas: list[dict]) -> list[dict]:
    return [n for n in normas
            if n["rubro"].upper().startswith(("DECRETO", "RESOLUCION", "RESOLUCIÓN", "DECISION",
                                              "DECISIÓN", "COMUNICACION", "COMUNICACIÓN"))
            and not RUTINA.search(n["sumilla"]) and ORGANISMOS_CLAVE.search(n["organismo"])]


def _nombre(n: dict) -> str:
    return f"{n['norma']} ({n['organismo'].title()})" + (f": {n['sumilla']}" if n["sumilla"] else "")


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    todas = parsear(red.get_texto(URL))
    if not todas:
        raise FormatoCambiado("no se encontró ninguna norma en la página del Boletín Oficial")
    normas = [n for n in todas if n["fecha"] == ahora.date()]
    if not normas:
        return Seccion(TITULO, "sin_novedades", fuente="Boletín Oficial", consultado=ahora,
                       nota="El Boletín Oficial de hoy todavía no está publicado o no tiene normas.")
    candidatas = [n for n in normas if not RUTINA.search(n["sumilla"])]
    if usar_modelo and candidatas:
        noticias = [Noticia(i, _nombre(n), n["rubro"], n["link"], "Boletín Oficial", None)
                    for i, n in enumerate(candidatas)]
        items, modo = feeds_resumidos.resumir_o_titulares(
            TITULO, noticias, True, MAXIMO, ENFOQUE, URGENCIA, validar_cifras=True)
        if not modo.startswith("titulares"):
            nota = f"Modo: {modo}. {len(normas)} normas en la primera sección de hoy."
            estado = "ok" if items else "sin_novedades"
            return Seccion(TITULO, estado, items, fuente="Boletín Oficial", consultado=ahora,
                           nota=nota if items else nota + " Ninguna de alto impacto.")
    elegidas = relevantes_sin_modelo(normas)[:MAXIMO]
    items = [Item(_nombre(n), links=[Link("Boletín Oficial", n["link"])]) for n in elegidas]
    nota = (f"Modo: filtro por organismo, sin resumen. {len(normas)} normas en la primera "
            "sección de hoy.")
    return Seccion(TITULO, "ok" if items else "sin_novedades", items, fuente="Boletín Oficial",
                   consultado=ahora, nota=nota)
