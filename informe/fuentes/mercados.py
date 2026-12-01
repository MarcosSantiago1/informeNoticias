"""Pulso de mercado, más precios y vencimientos de hoy. Dos secciones.

"Pulso de mercado":
- Última rueda del BCRA en el mercado de cambios, reservas, mayorista, tasas e inflación: API
  oficial del BCRA (ver bcra.py).
- Riesgo país: ArgentinaDatos (/v1/finanzas/indices/riesgo-pais), con variación contra el
  registro anterior.
- Este módulo también tiene los lectores del calendario del INDEC y de la Fed, que usa
  economia_real.py ("Datos y termómetros"). Verificados en nov. 2026.
- Cierre de Merval y S&P 500: no hay una fuente gratuita, sin clave y que permita lectores
  automáticos (Yahoo y Stooq lo prohíben; la serie de FRED está atrasada). Se toman de las
  noticias económicas con Gemini, y se descarta cualquier punto con una cifra que no esté en
  la nota citada. Sin Gemini, dice "dato aún no disponible".

"Precios y vencimientos": aumentos y vencimientos que rigen hoy, de las mismas noticias.
Sin Gemini salen los titulares que hablan de aumentos o vencimientos.
"""

import html
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.fuentes import bcra, feeds_resumidos
from informe.modelo import Item, Link, Seccion, describir

TITULO = "Pulso de mercado"
TITULO_PRECIOS = "Precios y vencimientos de hoy"
RIESGO = "https://api.argentinadatos.com/v1/finanzas/indices/riesgo-pais"
INDEC = "https://www.indec.gob.ar/Calendario/FiltrosCalendario/dia/{fecha}/es"
INDEC_WEB = "https://www.indec.gob.ar/indec/web/Calendario-Fecha-0"
FED = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
MESES_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
            "September", "October", "November", "December"]

CLAVES_MERCADOS = ["merval", "s&p", "sp 500", "s p 500", "wall street", "acciones", "adr", "bonos",
                   "riesgo pais", "bolsa", "nasdaq", "dow jones", "byma", "mercados"]
ENFOQUE_MERCADOS = ("Incluí solo el cierre de la última rueda del Merval, del S&P 500 / Wall Street y de "
                    "los bonos argentinos, con la variación porcentual exacta que dé la noticia. Además, "
                    "si alguna nota dice que HOY el BCRA anuncia tasas u otra medida, incluilo. "
                    "Copiá las cifras tal cual aparecen. Como máximo 2 puntos.")
CLAVES_PRECIOS = ["aumento", "aumenta", "suba", "sube", "tarifa", "boleto", "colectivo", "subte",
                  "nafta", "combustible", "prepaga", "alquiler", "expensas", "luz", "gas", "agua",
                  "vence", "vencimiento", "monotributo", "ganancias", "arca", "afip", "aguinaldo",
                  "rige", "entra en vigencia", "desde hoy", "a partir de hoy"]
ENFOQUE_PRECIOS = ("Incluí solo aumentos de precios o tarifas (transporte, combustibles, prepagas, servicios, "
                   "alquileres) y vencimientos impositivos o bancarios que rigen o vencen HOY ({hoy}) o "
                   "esta semana en la Argentina. Indicá el porcentaje o monto exacto que dé la noticia. "
                   "Si una nota no dice cuándo rige, no la incluyas. Como máximo 3 puntos.")
URGENCIA = 'urgencia "alta" solo si afecta hoy a mucha gente en el AMBA; si no, "media" o "baja".'


# ---- Riesgo país --------------------------------------------------------------------------

def riesgo_pais(serie: list[dict]) -> Item | None:
    validos = sorted((r for r in serie if r.get("valor") is not None and r.get("fecha")),
                     key=lambda r: r["fecha"])
    if not validos:
        return None
    ultimo = validos[-1]
    fecha = date.fromisoformat(ultimo["fecha"])
    texto = f"Riesgo país: {ultimo['valor']:.0f} puntos ({fecha.day}/{fecha.month})"
    anteriores = [r for r in validos if r["fecha"] < ultimo["fecha"]]
    if anteriores:
        diff = ultimo["valor"] - anteriores[-1]["valor"]
        texto += f", {diff:+.0f} contra el registro anterior"
    return Item(texto + ".", links=[Link("ArgentinaDatos", "https://argentinadatos.com/")])


# ---- Agenda oficial -----------------------------------------------------------------------

def agenda_indec(fragmento_html: str) -> list[tuple[str, str]]:
    """[(publicación, hora)] del HTML del calendario del INDEC para un día."""
    celdas = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
              for c in re.findall(r'class="cal-content text-calendario[^"]*">(.*?)</div>',
                                  fragmento_html, flags=re.S)]
    salida, titulo = [], None
    for c in celdas:
        if re.fullmatch(r"\d{1,2}:\d{2}\s*hs\.?", c):
            if titulo:
                salida.append((titulo, c.replace(" ", "")))
                titulo = None
        elif c:
            if titulo:
                salida.append((titulo, ""))
            titulo = c
    if titulo:
        salida.append((titulo, ""))
    return salida


def decisiones_fed(pagina: str, anio: int) -> list[date]:
    """Días de anuncio (último día de cada reunión) del calendario de la Fed para un año."""
    inicio = pagina.find(f"{anio} FOMC Meetings")
    if inicio < 0:
        return []
    fin = pagina.find("FOMC Meetings", inicio + 20)
    bloque = pagina[inicio: fin if fin > 0 else None]
    fechas = []
    for mes, dias in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?'
                                r'fomc-meeting__date[^>]*>([^<]+)<', bloque, flags=re.S):
        ultimo_mes = mes.strip().split("/")[-1]
        dia = re.findall(r"\d+", dias)
        mes_n = next((i + 1 for i, m in enumerate(MESES_EN) if m.startswith(ultimo_mes[:3])), None)
        if not dia or not mes_n or "notation" in dias.lower():
            continue
        try:
            fechas.append(date(anio, mes_n, int(dia[-1])))
        except ValueError:
            continue
    return fechas


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = ahora.date()
    items, notas, caidas = [], [], []

    try:
        it = riesgo_pais(red.get_json(RIESGO))
        items.append(it or Item("Riesgo país: dato aún no disponible."))
    except Exception as e:
        caidas.append(f"riesgo país ({describir(e)})")
        items.append(Item("Riesgo país: dato aún no disponible."))

    try:
        items += bcra.obtener_items(hoy) or [Item("BCRA: dato aún no disponible.")]
    except Exception as e:
        caidas.append(f"BCRA ({describir(e)})")
        items.append(Item("BCRA: dato aún no disponible."))

    # Cierres de mercado desde las noticias (solo con modelo, con cifras validadas).
    if usar_modelo:
        sec = feeds_resumidos.seccion(
            TITULO, config.FEEDS_ECONOMIA, ahora, usar_modelo, 2, ENFOQUE_MERCADOS, URGENCIA,
            fuente="", sin_novedades="", claves=CLAVES_MERCADOS, validar_cifras=True)
        if sec.items and not (sec.nota or "").startswith("Modo: titulares"):
            items += sec.items
        else:
            items.append(Item("Merval y S&P 500: dato aún no disponible en las noticias de hoy."))
    else:
        items.append(Item("Merval y S&P 500: dato aún no disponible (requiere el resumen automático)."))

    notas.append("Riesgo país: ArgentinaDatos. Rueda, reservas y tasas: API del BCRA. "
                 "Merval y S&P 500: noticias económicas.")
    if caidas:
        notas.append(f"No se pudo consultar: {', '.join(caidas)}.")
    return Seccion(TITULO, "ok", items, fuente="ArgentinaDatos + BCRA + RSS",
                   consultado=ahora, nota=" ".join(notas))


def obtener_precios(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = ahora.date()
    return feeds_resumidos.seccion(
        TITULO_PRECIOS, config.FEEDS_ECONOMIA, ahora, usar_modelo, 3,
        ENFOQUE_PRECIOS.format(hoy=f"{hoy.day}/{hoy.month}/{hoy.year}"), URGENCIA,
        fuente="RSS de economía", claves=CLAVES_PRECIOS, validar_cifras=True,
        sin_novedades="Sin aumentos ni vencimientos destacados para hoy en las noticias.")
