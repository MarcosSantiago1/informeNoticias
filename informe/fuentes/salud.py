"""Salud pública internacional: brotes de la OMS y novedades de la OPS.

- OMS, "Disease Outbreak News": API pública que usa who.int (JSON OData, sin clave).
  El RSS general de noticias de la OMS está desactualizado, por eso no se usa.
- OPS: RSS de paho.org.
Verificadas en noviembre de 2026. Las alertas sanitarias locales (dengue, hospitales,
Ministerio de Salud) siguen saliendo en la categoría "Salud y hospitales" de las noticias.

Los partes de brotes salen pocas veces por semana, así que la ventana es más larga que la
de las noticias (config.HORAS_VENTANA_SALUD, 36 h por defecto).
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import config
from informe import red
from informe.dedupe import deduplicar
from informe.fuentes import feeds_resumidos
from informe.modelo import Noticia, Seccion, describir
from informe.texto import limpiar_html

TITULO = "Salud pública"
DON_API = ("https://www.who.int/api/news/diseaseoutbreaknews?sf_culture=en"
           "&$orderby=PublicationDateAndTime%20desc&$top=10"
           "&$select=Title,PublicationDateAndTime,UrlName,Summary")
DON_WEB = "https://www.who.int/emergencies/disease-outbreak-news/item/"
MAXIMO = 2

ENFOQUE = ("Incluí solo brotes, alertas epidemiológicas, emergencias sanitarias o medidas de salud "
           "pública con alcance internacional o regional (Américas). Cada punto: enfermedad, lugar "
           f"y un dato concreto (casos, muertes, nivel de riesgo). Como máximo {MAXIMO} puntos.")
URGENCIA = ('urgencia "alta" solo si hay un brote o emergencia que pueda afectar a la Argentina o a '
            'la región; si no, "media" o "baja".')


def partes_oms(datos: dict, desde: datetime) -> list[dict]:
    salida = []
    for d in datos.get("value", []):
        try:
            fecha = datetime.fromisoformat(d["PublicationDateAndTime"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError):
            continue
        if fecha < desde or not d.get("Title"):
            continue
        salida.append({"titulo": limpiar_html(d["Title"]),
                       "bajada": limpiar_html(d.get("Summary"))[:400],
                       "link": DON_WEB + d.get("UrlName", ""),
                       "fuente": "OMS (brotes)", "fecha": fecha})
    return salida


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    desde = ahora - timedelta(hours=config.HORAS_VENTANA_SALUD)
    notas, fuentes_ok = [], 0

    crudas = []
    try:
        crudas = partes_oms(red.get_json(DON_API), desde)
        fuentes_ok += 1
    except Exception as e:
        notas.append(f"No se pudo leer la OMS ({describir(e)}).")

    de_feeds, fallidos = feeds_resumidos.recolectar(config.FEEDS_SALUD, desde)
    fuentes_ok += len(config.FEEDS_SALUD) - len(fallidos)
    if fallidos:
        notas.append(f"No se pudieron leer: {', '.join(fallidos)}.")

    # Los partes de la OMS primero: son la fuente más específica.
    noticias = [Noticia(id=i, **c) for i, c in enumerate(crudas)]
    noticias += [Noticia(id=len(noticias) + i, titulo=n.titulo, bajada=n.bajada, link=n.link,
                         fuente=n.fuente, fecha=n.fecha) for i, n in enumerate(de_feeds)]
    noticias = deduplicar(noticias, config.UMBRAL_DUPLICADO)

    if fuentes_ok == 0:
        return Seccion(TITULO, "error", fuente="OMS + OPS", consultado=ahora, nota=" ".join(notas))
    if not noticias:
        notas.insert(0, f"Sin partes de brotes de la OMS ni novedades de la OPS en las últimas "
                        f"{config.HORAS_VENTANA_SALUD} horas.")
        return Seccion(TITULO, "sin_novedades", fuente="OMS + OPS", consultado=ahora,
                       nota=" ".join(notas))

    items, modo = feeds_resumidos.resumir_o_titulares(
        TITULO, noticias, usar_modelo, MAXIMO, ENFOQUE, URGENCIA)
    notas.insert(0, f"Modo: {modo}. Ventana: {config.HORAS_VENTANA_SALUD} h.")
    estado = "ok" if items else "sin_novedades"
    return Seccion(TITULO, estado, items, fuente="OMS + OPS", consultado=ahora, nota=" ".join(notas))
