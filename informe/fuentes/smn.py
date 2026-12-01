"""Alertas del Servicio Meteorológico Nacional para la zona del informe (CABA por defecto).

Usa la API que alimenta smn.gob.ar (sin clave). Verificada en noviembre de 2026:
- /v1/warning/alert/location/<localidad> → alertas por fenómeno y por franja, para hoy y mañana.
- /v1/warning/heat/area/<área>           → alerta por calor extremo.
- /v1/warning/shortterm/location/<loc>  → avisos a muy corto plazo (lista vacía si no hay).

Niveles (según el JavaScript de smn.gob.ar): 1 = sin alerta, 2 = advertencia,
3 = amarillo, 4 = naranja, 5 = rojo. Calor extremo: 1 = no, 2 = amarillo, 3 = naranja, 4 = rojo.
Es una API interna de la web, no documentada: si falla, el clima sale igual con una nota.
"""

from datetime import date

import config
from informe import red
from informe.modelo import Item, Link, describir

API = "https://ws1.smn.gob.ar/v1/warning"
WEB = "https://www.smn.gob.ar/alertas_area?loc={area}"

FENOMENOS = {41: "tormenta", 37: "lluvia", 42: "nevada", 39: "viento", 47: "viento zonda",
             40: "niebla", 46: "polvo", 54: "humo", 45: "ceniza volcánica"}
NIVELES = {2: "advertencia", 3: "alerta amarilla", 4: "alerta naranja", 5: "alerta roja"}
NIVELES_CALOR = {2: "alerta amarilla", 3: "alerta naranja", 4: "alerta roja"}
FRANJAS = {"early_morning": "madrugada", "morning": "mañana", "afternoon": "tarde", "night": "noche"}


def _franjas(levels: dict | None, nivel: int) -> str:
    activas = [FRANJAS[k] for k in FRANJAS if (levels or {}).get(k) == nivel]
    return f" ({', '.join(activas)})" if activas and len(activas) < len(FRANJAS) else ""


def interpretar_alertas(datos: dict, hoy: date) -> list[tuple[int, str]]:
    """Devuelve [(nivel, texto)] de los fenómenos con nivel ≥ 2 para hoy, del más grave al menor."""
    del_dia = next((w for w in datos.get("warnings", []) if w.get("date") == hoy.isoformat()), None)
    if not del_dia:
        return []
    salida = []
    for ev in del_dia.get("events", []):
        nivel = ev.get("max_level") or 1
        if nivel < 2:
            continue
        nombre = FENOMENOS.get(ev.get("id"), f"fenómeno {ev.get('id')}")
        salida.append((nivel, f"{NIVELES.get(nivel, f'nivel {nivel}').capitalize()} por {nombre}"
                              f"{_franjas(ev.get('levels'), nivel)}"))
    return sorted(salida, key=lambda x: -x[0])


def obtener_items(hoy: date) -> tuple[list[Item], str | None]:
    """Ítems de alertas para la sección de clima, y una nota si alguna consulta falló."""
    link = [Link("SMN", WEB.format(area=config.SMN_AREA))]
    alertas, fallas = [], []

    try:
        alertas += interpretar_alertas(
            red.get_json(f"{API}/alert/location/{config.SMN_LOCALIDAD}"), hoy)
    except Exception as e:
        fallas.append(f"alertas ({describir(e)})")
    try:
        calor = red.get_json(f"{API}/heat/area/{config.SMN_AREA}").get("level") or 1
        if calor >= 2:
            alertas.append((calor + 1, f"{NIVELES_CALOR.get(calor, f'Nivel {calor}').capitalize()} "
                                       "por calor extremo"))
    except Exception as e:
        fallas.append(f"calor extremo ({describir(e)})")
    try:
        avisos = red.get_json(f"{API}/shortterm/location/{config.SMN_LOCALIDAD}")
        if avisos:
            alertas.append((4, "Hay un aviso a muy corto plazo vigente: revisá el SMN"))
    except Exception as e:
        fallas.append(f"avisos a corto plazo ({describir(e)})")

    nota = f"No se pudo consultar del SMN: {', '.join(fallas)}." if fallas else None
    if len(fallas) == 3:
        return [Item("Alertas SMN: dato aún no disponible.", links=link)], nota
    if not alertas:
        return [Item("Alertas SMN: sin alertas meteorológicas para hoy.", links=link)], nota
    alertas.sort(key=lambda x: -x[0])
    return [Item(f"SMN: {texto}.", links=link, urgencia="alta" if nivel >= 3 else "media")
            for nivel, texto in alertas], nota
