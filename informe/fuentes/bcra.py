"""Principales variables del BCRA, de su API oficial de estadísticas (v4.0, gratis, sin clave).

Es la misma información del informe monetario diario del BCRA, pero en JSON. Verificada en
noviembre de 2026 (la v3 ya está dada de baja):
- /estadisticas/v4.0/monetarias          → todas las variables con su último valor y fecha.
- /estadisticas/v4.0/monetarias/<id>?desde=&hasta= → la serie de una variable.

Si el BCRA cambia los números de variable, revisá la lista completa en esa primera URL.
"""

from datetime import date, timedelta

from informe import red
from informe.modelo import Item, Link

API = "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias"
WEB = "https://www.bcra.gob.ar/PublicacionesEstadisticas/Principales_variables.asp"
RESERVAS, MAYORISTA, BADLAR, TAMAR, INFLACION = 1, 5, 7, 44, 27
COMPRA_DIVISAS = 78  # "Variación de reservas internacionales por compra de divisas" (MULC), M USD


def _num(valor: float, decimales: int = 0) -> str:
    return f"{valor:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fecha(texto: str) -> str:
    d = date.fromisoformat(texto)
    return f"{d.day}/{d.month}"


def variacion_reservas(serie: list[dict]) -> float | None:
    """Diferencia en millones de USD entre los dos últimos registros."""
    datos = sorted((d for d in serie if d.get("valor") is not None), key=lambda d: d["fecha"])
    return datos[-1]["valor"] - datos[-2]["valor"] if len(datos) >= 2 else None


def items_bcra(variables: list[dict], serie_reservas: list[dict] | None) -> list[Item]:
    por_id = {v.get("idVariable"): v for v in variables}
    partes = []
    if (v := por_id.get(RESERVAS)) and v.get("ultValorInformado") is not None:
        texto = f"reservas USD {_num(v['ultValorInformado'])} M ({_fecha(v['ultFechaInformada'])}"
        diff = variacion_reservas(serie_reservas or [])
        texto += f", {'+' if diff and diff > 0 else ''}{_num(diff)} M)" if diff is not None else ")"
        partes.append(texto)
    if (v := por_id.get(MAYORISTA)) and v.get("ultValorInformado") is not None:
        partes.append(f"mayorista ${_num(v['ultValorInformado'], 2)} ({_fecha(v['ultFechaInformada'])})")
    tasas = [f"{nombre} {_num(v['ultValorInformado'], 2)}%"
             for nombre, i in (("BADLAR", BADLAR), ("TAMAR", TAMAR))
             if (v := por_id.get(i)) and v.get("ultValorInformado") is not None]
    if tasas:
        partes.append("tasas " + ", ".join(tasas) + " TNA")
    if (v := por_id.get(INFLACION)) and v.get("ultValorInformado") is not None:
        d = date.fromisoformat(v["ultFechaInformada"])
        partes.append(f"inflación de {d.month}/{d.year}: {_num(v['ultValorInformado'], 1)}%")
    items = []
    if (v := por_id.get(COMPRA_DIVISAS)) and v.get("ultValorInformado") is not None:
        monto = v["ultValorInformado"]
        verbo = "compró" if monto > 0 else "vendió" if monto < 0 else "no compró ni vendió"
        texto = f"Última rueda informada por el BCRA ({_fecha(v['ultFechaInformada'])}): {verbo}"
        texto += f" US$ {_num(abs(monto))} M en el mercado de cambios." if monto else " divisas."
        items.append(Item(texto, links=[Link("BCRA", WEB)]))
    if partes:
        items.append(Item("BCRA: " + "; ".join(partes) + ".", links=[Link("BCRA", WEB)]))
    return items


def obtener_items(hoy: date) -> list[Item]:
    variables = red.get_json(API).get("results", [])
    try:
        serie = red.get_json(f"{API}/{RESERVAS}", params={
            "desde": (hoy - timedelta(days=15)).isoformat(), "hasta": hoy.isoformat()})
        serie = (serie.get("results") or [{}])[0].get("detalle", [])
    except Exception:
        serie = None  # sin variación de reservas, el resto sale igual
    return items_bcra(variables, serie)
