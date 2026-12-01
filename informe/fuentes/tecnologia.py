"""Radar de inteligencia artificial y tecnología: lanzamientos, regulación y ciberseguridad.

Feeds de config.FEEDS_TECNOLOGIA (verificados en noviembre de 2026): TechCrunch (IA),
The Record (ciberseguridad) e Infobae Tecno. The Verge y Ars Technica bloquean lectores
automáticos. Máximo 2 puntos.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import config
from informe.fuentes import feeds_resumidos
from informe.modelo import Seccion

TITULO = "Radar de IA y tecnología"
MAXIMO = 2
CLAVES = ["ia", "inteligencia artificial", "ai", "openai", "anthropic", "gemini", "chatgpt",
          "claude", "llm", "modelo", "model", "nvidia", "regulac", "regulat", "ley", "law",
          "hack", "breach", "brecha", "ciberataque", "cyber", "ransomware", "vulnerab",
          "datos", "data", "launch", "lanza"]

ENFOQUE = ("Incluí solo lo más importante del día en: lanzamientos de modelos o herramientas de IA de "
           "alto impacto, fallos o normas que regulen la tecnología, y brechas de ciberseguridad "
           "críticas (masivas o que afecten a gobiernos o servicios esenciales). Tono analítico: "
           f"qué pasó, quién y por qué importa. Como máximo {MAXIMO} puntos.")
URGENCIA = ('urgencia "alta" solo si una brecha de seguridad afecta a usuarios en la Argentina o a '
            'servicios masivos; si no, "media" o "baja".')


def obtener(usar_modelo: bool = True, ahora: datetime | None = None) -> Seccion:
    ahora = ahora or datetime.now(ZoneInfo(config.ZONA_HORARIA))
    return feeds_resumidos.seccion(
        TITULO, config.FEEDS_TECNOLOGIA, ahora, usar_modelo, MAXIMO, ENFOQUE, URGENCIA,
        fuente="RSS de tecnología", claves=CLAVES,
        sin_novedades="Sin lanzamientos, regulaciones ni brechas destacadas en las últimas 24 horas.")
