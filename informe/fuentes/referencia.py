"""Datos de referencia: indicadores que cambian poco y se repiten cada día hasta que sale uno nuevo.

Fuente: API de Series de Tiempo de datos.gob.ar (apis.datos.gob.ar/series), que replica los datos
oficiales del INDEC y de los ministerios. Verificada en noviembre de 2026.

Cada indicador se guarda con su período en un archivo (config.ARCHIVO_REFERENCIA). Así:
- el informe marca "nuevo" cuando cambió el período respecto del último guardado;
- si la API no responde, se muestra el último valor guardado, con la fecha en que se consultó;
- si nunca se pudo consultar, dice "Dato no disponible aún". Nunca se inventa un valor.
"""

import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import Item, Link, Seccion

TITULO = "Datos de referencia"
API = "https://apis.datos.gob.ar/series/api/series/"
WEB = "https://datos.gob.ar/series"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
SIN_DATO = "Dato no disponible aún"


def _num(valor: float, decimales: int = 0) -> str:
    return f"{valor:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mes(d: date) -> str:
    return f"{MESES[d.month - 1]} {d.year}"


def _trimestre(d: date) -> str:
    return f"{(d.month - 1) // 3 + 1}º trim. {d.year}"


def _hasta_hoy(datos: list, hoy: date) -> list:
    """Algunas series (p. ej. el salario mínimo) traen valores ya fijados para meses futuros."""
    return [d for d in datos if d[1] is not None and date.fromisoformat(d[0]) <= hoy]


# Cada función recibe los datos de la serie ([[fecha, valor], ...]) y devuelve (período, valor en texto).

def inflacion(datos: list, hoy: date) -> tuple[str, str] | None:
    d = _hasta_hoy(datos, hoy)
    if len(d) < 2:
        return None
    mensual = (d[-1][1] / d[-2][1] - 1) * 100
    texto = f"{_num(mensual, 1)}% mensual"
    if len(d) >= 13 and d[-13][0][5:7] == d[-1][0][5:7]:
        texto += f" · {_num((d[-1][1] / d[-13][1] - 1) * 100, 1)}% interanual"
    return _mes(date.fromisoformat(d[-1][0])), texto


def porcentaje_trimestral(datos: list, hoy: date) -> tuple[str, str] | None:
    d = _hasta_hoy(datos, hoy)
    return (_trimestre(date.fromisoformat(d[-1][0])), f"{_num(d[-1][1] * 100, 1)}%") if d else None


def pesos_mensual(datos: list, hoy: date) -> tuple[str, str] | None:
    d = _hasta_hoy(datos, hoy)
    return (_mes(date.fromisoformat(d[-1][0])), f"${_num(d[-1][1])}") if d else None


@dataclass
class Indicador:
    clave: str
    nombre: str
    serie: str
    ultimos: int
    calcular: Callable[[list, date], tuple[str, str] | None]


INDICADORES = [
    Indicador("inflacion", "Inflación (INDEC)", "148.3_INIVELNAL_DICI_M_26", 13, inflacion),
    Indicador("cbt", "Canasta básica total (hogar de 4)", "150.1_LA_POBREZA_0_D_13", 1,
              pesos_mensual),
    Indicador("cba", "Canasta básica alimentaria (hogar de 4)", "150.1_LA_INDICIA_0_D_16", 1,
              pesos_mensual),
    Indicador("smvm", "Salario mínimo", "57.1_SMVMM_0_M_34", 24, pesos_mensual),
    Indicador("jubilacion", "Haber mínimo jubilatorio", "58.1_MP_0_M_13", 1, pesos_mensual),
    Indicador("desempleo", "Desempleo (EPH)", "45.2_ECTDT_0_T_33", 1, porcentaje_trimestral),
]


def _leer_guardado(archivo: Path) -> dict:
    try:
        return json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _guardar(archivo: Path, datos: dict) -> None:
    try:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass  # si no se puede guardar, el informe de hoy sale igual


def obtener(ahora: datetime | None = None, archivo: Path | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = ahora.date()
    archivo = Path(archivo or config.ARCHIVO_REFERENCIA)
    guardado = _leer_guardado(archivo)
    tabla = [["Indicador", "Valor"]]
    nuevos, de_archivo, faltan = [], [], []
    for ind in INDICADORES:
        previo = guardado.get(ind.clave)
        try:
            datos = red.get_json(API, params={"ids": ind.serie, "last": ind.ultimos, "format": "json"})
            actual = ind.calcular(datos.get("data", []), hoy)
        except Exception:
            actual = None
        if actual:
            periodo, valor = actual
            if previo and previo.get("periodo") != periodo:
                nuevos.append(ind.nombre)
            guardado[ind.clave] = {"periodo": periodo, "valor": valor, "consultado": hoy.isoformat()}
            tabla.append([f"{ind.nombre} · {periodo}" + (" ● nuevo" if ind.nombre in nuevos else ""), valor])
        elif previo:
            consultado = date.fromisoformat(previo["consultado"])
            de_archivo.append(f"{ind.nombre} (guardado el {consultado.day}/{consultado.month})")
            tabla.append([f"{ind.nombre} · {previo['periodo']}", previo["valor"]])
        else:
            faltan.append(ind.nombre)
            tabla.append([ind.nombre, SIN_DATO])
    _guardar(archivo, guardado)

    if len(faltan) == len(INDICADORES):
        return Seccion(TITULO, "error", fuente="datos.gob.ar (INDEC y ministerios)", consultado=ahora,
                       nota="No se pudo consultar la API de series de tiempo y no hay valores guardados.")
    items = [Item("Datos oficiales que cambian poco: se repiten hasta que sale el dato nuevo.",
                  links=[Link("datos.gob.ar", WEB)])]
    if nuevos:
        items.insert(0, Item("Dato nuevo desde el último informe: " + ", ".join(nuevos) + ".",
                             urgencia="media"))
    notas = []
    if de_archivo:
        notas.append("La API no respondió; se muestra el último valor guardado de: "
                     + ", ".join(de_archivo) + ".")
    return Seccion(TITULO, "ok", items, fuente="datos.gob.ar (INDEC y ministerios)", consultado=ahora,
                   nota=" ".join(notas) or None, tabla=tabla)
