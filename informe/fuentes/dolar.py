"""Cotizaciones del dólar con DolarApi y variación diaria con ArgentinaDatos (ambas gratis, sin clave).

- DolarApi (/v1/dolares): último valor de cada tipo, con su fecha de actualización.
- ArgentinaDatos (/v1/cotizaciones/dolares/<casa>): histórico diario. La variación se calcula
  contra el último registro con fecha anterior al día del valor actual, y se informa esa fecha
  para que se pueda chequear. Verificadas en noviembre de 2026.

Si ArgentinaDatos falla, las cotizaciones salen igual y la variación dice "s/d".
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.modelo import Item, Link, Seccion

URL = "https://dolarapi.com/v1/dolares"
URL_PUBLICA = "https://dolarapi.com/"
HISTORICO = "https://api.argentinadatos.com/v1/cotizaciones/dolares/{casa}"
URL_HISTORICO = "https://argentinadatos.com/"

# casa en DolarApi → nombre en el informe. Los cuatro primeros son los del esquema del informe.
NOMBRES = {"oficial": "Oficial (BNA)", "blue": "Blue", "bolsa": "MEP", "contadoconliqui": "CCL"}
CON_VARIACION = ["oficial", "blue", "bolsa", "contadoconliqui"]


def _pesos(valor) -> str:
    if valor is None:
        return "—"
    return f"${valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fecha_valor(d: dict) -> date | None:
    try:
        utc = datetime.fromisoformat(d["fechaActualizacion"].replace("Z", "+00:00"))
        return utc.astimezone(ZoneInfo(config.ZONA_HORARIA)).date()
    except (KeyError, TypeError, ValueError):
        return None


def variacion(actual: float | None, historico: list[dict], dia: date | None) -> tuple[float, date] | None:
    """(% de variación de la venta, fecha de referencia) o None si no se puede calcular."""
    if not actual or dia is None:
        return None
    anteriores = [h for h in historico if h.get("venta") and h.get("fecha", "") < dia.isoformat()]
    if not anteriores:
        return None
    ref = max(anteriores, key=lambda h: h["fecha"])
    return (actual / ref["venta"] - 1) * 100, date.fromisoformat(ref["fecha"])


def _porcentaje(v: float) -> str:
    return f"{v:+.1f}%".replace(".", ",")


def obtener() -> Seccion:
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    datos = red.get_json(URL)
    por_casa = {d["casa"]: d for d in datos}

    items, sin_variacion, referencias = [], [], set()
    tabla = [["Tipo", "Compra", "Venta", "Var."]]
    for casa in CON_VARIACION:
        nombre, d = NOMBRES[casa], por_casa.get(casa)
        if not d:
            tabla.append([nombre, "Dato no disponible aún", "—", "—"])
            continue
        try:
            var = variacion(d.get("venta"), red.get_json(HISTORICO.format(casa=casa)),
                            _fecha_valor(d))
        except Exception:
            var = None
        if var:
            referencias.add(var[1])
        else:
            sin_variacion.append(nombre)
        tabla.append([nombre, _pesos(d.get("compra")), _pesos(d.get("venta")),
                      _porcentaje(var[0]) if var else "s/d"])

    if not any(c in por_casa for c in CON_VARIACION):
        return Seccion("Dólar", "sin_novedades", fuente="DolarApi", consultado=ahora,
                       nota="Dato aún no disponible / Mercado cerrado.")

    # Brecha entre el blue y el oficial, si están ambos.
    of, bl = por_casa.get("oficial"), por_casa.get("blue")
    if of and bl and of.get("venta") and bl.get("venta"):
        brecha = (bl["venta"] / of["venta"] - 1) * 100
        items.append(Item(f"Brecha blue / oficial: {brecha:.1f}%".replace(".", ",")))

    links = [Link("DolarApi", URL_PUBLICA), Link("ArgentinaDatos", URL_HISTORICO)]
    if items:
        items[-1].links = links
    else:
        items.append(Item("Fuentes de la tabla:", links=links))
    notas = []
    if referencias:
        fechas = ", ".join(f"{f.day}/{f.month}" for f in sorted(referencias))
        notas.append(f"Variación de la venta contra el cierre registrado del {fechas} (ArgentinaDatos).")
    fechas_valor = {_fecha_valor(por_casa[c]) for c in CON_VARIACION if c in por_casa} - {None}
    if fechas_valor and max(fechas_valor) < ahora.date():
        notas.append("Mercado todavía cerrado hoy: los valores son del último cierre.")
    if sin_variacion:
        notas.append(f"Sin variación para: {', '.join(sin_variacion)}.")
    return Seccion("Dólar", "ok", items, fuente="DolarApi + ArgentinaDatos", consultado=ahora,
                   nota=" ".join(notas) or None, tabla=tabla)
