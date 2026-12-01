"""Geopolítica express: el hecho mundial más relevante del día fuera de la ONU y las elecciones.

Feeds de config.FEEDS_GEOPOLITICA (verificados en noviembre de 2026): BBC Mundo, ONU Noticias
e Infobae. France 24, El País y DW no se pudieron verificar o bloquean lectores automáticos.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import config
from informe.fuentes import feeds_resumidos
from informe.modelo import Seccion

TITULO = "Geopolítica express"
MAXIMO = 2
CLAVES = ["guerra", "conflicto", "ataque", "misil", "bombardeo", "alto el fuego", "tregua",
          "sancion", "arancel", "acuerdo comercial", "tratado", "cumbre", "g20", "g7", "brics",
          "otan", "nato", "ucrania", "rusia", "gaza", "israel", "iran", "china", "taiwan",
          "corea del norte", "golpe de estado", "canciller", "diplomat", "frontera", "invasion"]

ENFOQUE = ("Incluí solo los hechos geopolíticos más importantes del mundo en las últimas 24 horas: "
           "conflictos armados, ataques, treguas, sanciones, acuerdos comerciales, aranceles o cumbres "
           "internacionales. Dejá afuera la política interna argentina, la agenda de la ONU y las "
           "elecciones (tienen su propia sección). Cada punto con lugar, actores y un dato concreto. "
           f"Como máximo {MAXIMO} puntos.")
URGENCIA = ('urgencia "alta" solo si hay una escalada militar grave o una medida con impacto directo en '
            'la Argentina; si no, "media".')


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    return feeds_resumidos.seccion(
        TITULO, config.FEEDS_GEOPOLITICA, ahora, usar_modelo, MAXIMO, ENFOQUE, URGENCIA,
        fuente="RSS internacionales", claves=CLAVES,
        sin_novedades="Sin hechos geopolíticos destacados en las últimas 24 horas.")
