"""Demanda eléctrica del sistema argentino (SADI), de la API pública que usa cammesa.com.

/demanda-svc/demanda/ObtieneDemandaYTemperaturaRegion?id_region=1002 (1002 = "Total del SADI")
devuelve la curva de hoy en tramos de 5 minutos, con la de ayer y la de hace una semana.
Verificada en noviembre de 2026. Es la demanda total (residencial + comercial + industrial):
CAMMESA no publica por esta vía un dato industrial diario.
"""

import io
import re
import zipfile
from datetime import date, timedelta
from xml.sax.saxutils import unescape

from informe import red
from informe.modelo import FormatoCambiado, Item, Link

URL = "https://api.cammesa.com/demanda-svc/demanda/ObtieneDemandaYTemperaturaRegion"
WEB = "https://cammesaweb.cammesa.com/demanda/"
REGION_SADI = 1002
MINIMO_PUNTOS = 250  # el día completo son 288 tramos de 5 minutos; con menos, el pico no es confiable


def _mw(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", ".")


def pico_de_ayer(curva: list[dict]) -> Item | None:
    ayer = [p["demAyer"] for p in curva if p.get("demAyer")]
    semana = [p["demSemanaAnt"] for p in curva if p.get("demSemanaAnt")]
    if len(ayer) < MINIMO_PUNTOS:
        return None  # curva de ayer incompleta: mejor no informar que informar un pico falso
    texto = f"Demanda eléctrica (CAMMESA): pico de ayer {_mw(max(ayer))} MW"
    if len(semana) >= MINIMO_PUNTOS:
        var = (max(ayer) / max(semana) - 1) * 100
        texto += f", {f'{var:+.1f}'.replace('.', ',')}% contra el mismo día de la semana pasada"
    return Item(texto + ".", links=[Link("CAMMESA", WEB)])


def obtener_item() -> Item | None:
    return pico_de_ayer(red.get_json(URL, params={"id_region": REGION_SADI}))


# ---- Demanda industrial (grandes usuarios) --------------------------------------------------
# CAMMESA publica cada semana, en "Comportamiento de la Demanda de Energía Eléctrica en el MEM",
# un zip con un Excel ("Base de datos GU Semanal.xlsx"). Su hoja "Base diaria" trae la demanda
# media diaria (MW) de los Grandes Usuarios del MEM por rama; la columna "INDUSTRIAS" es el
# termómetro industrial. Verificado en noviembre de 2026 (link fijo, robots.txt lo permite).
# Se compara, como hace CAMMESA en el mismo archivo, el promedio de los días hábiles del mes en
# curso contra el del mismo mes del año anterior y contra el mes anterior.

URL_GU = ("https://microfe.cammesa.com/static-content/CammesaWeb/download-manager-files/covid-19/"
          "Base%20de%20datos%20GU%20Semanal.zip")
WEB_GU = ("https://cammesaweb.cammesa.com/2020/07/30/"
          "covid-19-comportamiento-de-la-demanda-de-energia-electrica-en-el-mem/")
HOJA_GU = "Base diaria"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]


def _excel_del_zip(contenido: bytes) -> zipfile.ZipFile:
    externo = zipfile.ZipFile(io.BytesIO(contenido))
    nombre = next(n for n in externo.namelist() if n.lower().endswith(".xlsx"))
    return zipfile.ZipFile(io.BytesIO(externo.read(nombre)))


def leer_hoja(excel: zipfile.ZipFile, hoja: str) -> list[dict[str, str]]:
    """Filas de una hoja como {columna: valor}, con los textos compartidos ya resueltos."""
    libro = excel.read("xl/workbook.xml").decode("utf-8")
    rid = re.search(rf'<sheet [^>]*name="{re.escape(hoja)}"[^>]*r:id="(rId\d+)"', libro).group(1)
    rels = excel.read("xl/_rels/workbook.xml.rels").decode("utf-8")
    destino = re.search(rf'Id="{rid}"[^>]*Target="([^"]+)"', rels) or re.search(
        rf'Target="([^"]+)"[^>]*Id="{rid}"', rels)
    textos = []
    if "xl/sharedStrings.xml" in excel.namelist():
        compartidos = excel.read("xl/sharedStrings.xml").decode("utf-8")
        textos = [unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", si)))
                  for si in re.findall(r"<si>(.*?)</si>", compartidos, re.S)]
    xml = excel.read("xl/" + destino.group(1).lstrip("/").removeprefix("xl/")).decode("utf-8")
    filas = []
    for cuerpo in re.findall(r"<row [^>]*>(.*?)</row>", xml, re.S):
        fila = {}
        for col, attrs, contenido in re.findall(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', cuerpo, re.S):
            v = re.search(r"<v>(.*?)</v>", contenido or "", re.S)
            if v:
                fila[col] = textos[int(v.group(1))] if 't="s"' in attrs else unescape(v.group(1))
        filas.append(fila)
    return filas


def _fecha_excel(valor: str) -> date | None:
    try:
        numero = float(valor)
    except ValueError:
        return None
    return date(1899, 12, 30) + timedelta(days=int(numero)) if 40000 < numero < 80000 else None


def serie_industria(filas: list[dict[str, str]]) -> list[tuple[date, bool, float]]:
    """[(fecha, es hábil, MW medios de la rama INDUSTRIAS)]."""
    encabezado = next((f for f in filas if "INDUSTRIAS" in f.values()), None)
    if not encabezado:
        raise FormatoCambiado("No se encontró la columna INDUSTRIAS")
    col = next(c for c, v in encabezado.items() if v == "INDUSTRIAS")
    serie = []
    for f in filas:
        fecha = _fecha_excel(f.get("A", ""))
        habil = next((v for v in f.values() if v in ("Hábil", "No Hábil")), None)
        if fecha and habil and f.get(col):
            try:
                serie.append((fecha, habil == "Hábil", float(f[col])))
            except ValueError:
                continue
    return sorted(serie)


def _promedio_habiles(serie, anio: int, mes: int, hasta_dia: int | None = None) -> float | None:
    valores = [mw for f, habil, mw in serie
               if habil and f.year == anio and f.month == mes and (hasta_dia is None or f.day <= hasta_dia)]
    return sum(valores) / len(valores) if valores else None


def _pct(v: float) -> str:
    return f"{v:+.1f}".replace(".", ",") + "%"


def item_industria(serie: list[tuple[date, bool, float]]) -> Item | None:
    habiles = [x for x in serie if x[1]]
    if not habiles:
        return None
    ultimo = habiles[-1][0]
    actual = _promedio_habiles(serie, ultimo.year, ultimo.month)
    texto = (f"Demanda eléctrica de la industria (grandes usuarios, CAMMESA): {_mw(actual)} MW de "
             f"promedio en los días hábiles de {MESES[ultimo.month - 1]} hasta el {ultimo.day}/{ultimo.month}")
    comparaciones = []
    if hace_un_anio := _promedio_habiles(serie, ultimo.year - 1, ultimo.month):
        comparaciones.append(f"{_pct((actual / hace_un_anio - 1) * 100)} interanual")
    anterior = ultimo.replace(day=1) - timedelta(days=1)
    if mes_anterior := _promedio_habiles(serie, anterior.year, anterior.month):
        comparaciones.append(f"{_pct((actual / mes_anterior - 1) * 100)} contra {MESES[anterior.month - 1]}")
    if comparaciones:
        texto += ", " + " y ".join(comparaciones)
    return Item(texto + " (dato semanal, provisorio).", links=[Link("CAMMESA", WEB_GU)])


def obtener_item_industria() -> Item | None:
    excel = _excel_del_zip(red.get_bytes(URL_GU, timeout=90))
    return item_industria(serie_industria(leer_hoja(excel, HOJA_GU)))
