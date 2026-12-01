"""Pronóstico del día con Open-Meteo (gratis, sin clave)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.fuentes import smn
from informe.modelo import Item, Link, Seccion

URL = "https://api.open-meteo.com/v1/forecast"
URL_PUBLICA = "https://open-meteo.com/"

# Códigos de tiempo WMO, agrupados.
CODIGOS = {
    0: "despejado", 1: "mayormente despejado", 2: "parcialmente nublado", 3: "nublado",
    45: "niebla", 48: "niebla con escarcha",
    51: "llovizna débil", 53: "llovizna", 55: "llovizna intensa",
    61: "lluvia débil", 63: "lluvia", 65: "lluvia intensa",
    80: "chaparrones débiles", 81: "chaparrones", 82: "chaparrones fuertes",
    95: "tormenta", 96: "tormenta con granizo", 99: "tormenta fuerte con granizo",
}


def _describir(codigo: int) -> str:
    return CODIGOS.get(codigo, f"código {codigo}")


def obtener(hoy: date | None = None) -> Seccion:
    datos = red.get_json(URL, params={
        "latitude": config.LATITUD,
        "longitude": config.LONGITUD,
        "timezone": config.ZONA_HORARIA,
        "forecast_days": 1,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max,uv_index_max,wind_speed_10m_max",
        "hourly": "temperature_2m,precipitation_probability",
    })
    d = {k: v[0] for k, v in datos["daily"].items()}
    items = [
        Item(f"{_describir(d['weather_code']).capitalize()}. "
             f"Mínima {d['temperature_2m_min']:.0f} °C, máxima {d['temperature_2m_max']:.0f} °C."),
        Item(f"Probabilidad de lluvia: hasta {d['precipitation_probability_max']}%. "
             f"Viento máximo: {d['wind_speed_10m_max']:.0f} km/h."),
        Item(f"Índice UV máximo: {d['uv_index_max']:.0f}"
             + (" (alto: protector y sombra al mediodía)." if d["uv_index_max"] >= 6 else ".")),
    ]

    # Franjas del día: mañana, tarde, noche.
    h = datos["hourly"]
    franjas = {"mañana": range(7, 12), "tarde": range(12, 19), "noche": range(19, 24)}
    partes = []
    for nombre, horas in franjas.items():
        temps = [h["temperature_2m"][i] for i in horas]
        lluvia = max(h["precipitation_probability"][i] for i in horas)
        partes.append(f"{nombre}: {sum(temps) / len(temps):.0f} °C, lluvia {lluvia}%")
    items.append(Item("Por franja: " + "; ".join(partes) + "."))

    if d["weather_code"] >= 95:
        items.insert(0, Item("Open-Meteo pronostica tormentas hoy.", urgencia="alta"))
    elif d["precipitation_probability_max"] >= 60:
        items.insert(0, Item(f"Probabilidad de lluvia alta ({d['precipitation_probability_max']}%): "
                             "llevá paraguas.", urgencia="alta"))

    items[-1].links = [Link("Open-Meteo", URL_PUBLICA)]

    # Alertas oficiales del SMN arriba de todo. Si el SMN no responde, el pronóstico sale igual.
    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    alertas, nota_smn = smn.obtener_items(hoy or ahora.date())
    items = alertas + items
    return Seccion(
        titulo=f"Clima en {config.NOMBRE_LUGAR}",
        estado="ok",
        items=items,
        fuente="Open-Meteo + SMN",
        consultado=ahora,
        nota=" ".join(x for x in ["Pronóstico: Open-Meteo. Alertas: SMN.", nota_smn] if x),
    )
