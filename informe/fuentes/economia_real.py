"""Sección 3: economía real, agro e informes del día. Arma tres subsecciones:

- "Datos y termómetros": publicaciones de hoy del INDEC, decisión de la Fed si es hoy, pico de
  demanda eléctrica de ayer (CAMMESA), demanda eléctrica de la industria (grandes usuarios,
  CAMMESA, semanal) y relevamientos de inflación de consultoras (LCG, EcoGo,
  Analytica, etc.) que aparezcan en las noticias económicas.
- "Pulso agro": Bichos de Campo (RSS verificado en nov. 2026). La Bolsa de Comercio de Rosario
  y la Bolsa de Cereales no tienen un RSS que se pueda leer automáticamente.
- "Industria y energía": UIA, CAME, ADIMRA, pymes, energía y minería en las noticias
  económicas. EconoJournal prohíbe lectores automáticos en su robots.txt, así que no se usa.

El Boletín Oficial está en boletin.py.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.fuentes import cammesa, feeds_resumidos
from informe.fuentes.mercados import FED, INDEC, INDEC_WEB, agenda_indec, decisiones_fed
from informe.modelo import Item, Link, Seccion, describir

TITULO_DATOS = "Datos y termómetros"
TITULO_AGRO = "Pulso agro"
TITULO_INDUSTRIA = "Industria y energía"

CLAVES_CONSULTORAS = ["lcg", "ecogo", "eco go", "analytica", "econviews", "equilibra",
                      "relevamiento de precios", "precios de alimentos", "inflacion semanal",
                      "canasta"]
ENFOQUE_CONSULTORAS = ("Incluí solo relevamientos de precios o inflación de consultoras privadas (LCG, "
                       "EcoGo, Analytica, EconViews, Equilibra u otras) publicados en las últimas 24 "
                       "horas, con la cifra exacta y la consultora. Como máximo 1 punto.")
ENFOQUE_AGRO = ("Incluí solo la noticia agroindustrial más importante del día: liquidación de divisas, "
                "retenciones, precios de granos o hacienda, economías regionales, clima productivo o "
                "conflictos del sector. Con un dato concreto. Exactamente 1 punto, o ninguno si no hay "
                "nada relevante.")
CLAVES_INDUSTRIA = ["uia", "came", "adimra", "industria", "industrial", "pyme", "pymes",
                    "manufactur", "energia", "vaca muerta", "petroleo", "gas natural", "mineria",
                    "litio", "cobre", "siderurg", "automotri", "construccion"]
ENFOQUE_INDUSTRIA = ("Incluí solo la novedad más importante del día sobre industria manufacturera, pymes, "
                     "energía o minería en la Argentina (informes de UIA, CAME o ADIMRA, producción, "
                     "inversiones, cierres o conflictos). Con un dato concreto. Exactamente 1 punto, o "
                     "ninguno si no hay nada relevante.")
URGENCIA = 'urgencia "media" o "baja".'


def obtener_datos(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = ahora.date()
    items, caidas = [], []

    agenda = []
    try:
        for titulo, hora in agenda_indec(red.get_texto(INDEC.format(fecha=hoy.isoformat()))):
            agenda.append(f"{titulo}" + (f" ({hora})" if hora else ""))
    except Exception as e:
        caidas.append(f"calendario INDEC ({describir(e)})")
    if agenda:
        items.append(Item("INDEC publica hoy: " + "; ".join(agenda) + ".",
                          links=[Link("INDEC", INDEC_WEB)], urgencia="media"))
    try:
        if hoy in decisiones_fed(red.get_texto(FED), hoy.year):
            items.append(Item("La Reserva Federal anuncia hoy su decisión de tasas (habitualmente "
                              "a las 14:00 de Washington).", links=[Link("Fed", FED)], urgencia="media"))
    except Exception as e:
        caidas.append(f"calendario de la Fed ({describir(e)})")
    try:
        if it := cammesa.obtener_item():
            items.append(it)
    except Exception as e:
        caidas.append(f"CAMMESA ({describir(e)})")
    try:
        if it := cammesa.obtener_item_industria():
            items.append(it)
    except Exception as e:
        caidas.append(f"CAMMESA grandes usuarios ({describir(e)})")

    nota_consultoras = None
    if usar_modelo:
        sec = feeds_resumidos.seccion(
            TITULO_DATOS, config.FEEDS_ECONOMIA, ahora, True, 1, ENFOQUE_CONSULTORAS, URGENCIA,
            fuente="", sin_novedades="", claves=CLAVES_CONSULTORAS, validar_cifras=True)
        if sec.items and not (sec.nota or "").startswith("Modo: titulares"):
            items += sec.items
    else:
        nota_consultoras = "Los relevamientos de consultoras requieren el resumen automático."

    notas = ["INDEC, Fed y CAMMESA: fuentes oficiales. Consultoras: noticias económicas."]
    if nota_consultoras:
        notas.append(nota_consultoras)
    if caidas:
        notas.append(f"No se pudo consultar: {', '.join(caidas)}.")
    if not items:
        notas.insert(0, "Sin publicaciones del INDEC ni datos nuevos hoy.")
        return Seccion(TITULO_DATOS, "sin_novedades" if len(caidas) < 4 else "error",
                       fuente="INDEC + Fed + CAMMESA + RSS", consultado=ahora, nota=" ".join(notas))
    return Seccion(TITULO_DATOS, "ok", items, fuente="INDEC + Fed + CAMMESA + RSS",
                   consultado=ahora, nota=" ".join(notas))


def obtener_agro(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    return feeds_resumidos.seccion(
        TITULO_AGRO, config.FEEDS_AGRO, ahora, usar_modelo, 1, ENFOQUE_AGRO, URGENCIA,
        fuente="Bichos de Campo", validar_cifras=True,
        sin_novedades="Sin novedades agroindustriales destacadas en las últimas 24 horas.")


def obtener_industria(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    return feeds_resumidos.seccion(
        TITULO_INDUSTRIA, config.FEEDS_ECONOMIA, ahora, usar_modelo, 1, ENFOQUE_INDUSTRIA, URGENCIA,
        fuente="RSS de economía", claves=CLAVES_INDUSTRIA, validar_cifras=True,
        sin_novedades="Sin novedades industriales o energéticas destacadas en las últimas 24 horas.")
