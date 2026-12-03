# v14: archivo nuevo. Resumen corto del informe para WhatsApp y envío con CallMeBot.
# v15: suma el informe completo partido en varios mensajes (completo, enviar_varios).
# v16: el armado del texto se mudó a informe/mensajeria.py; acá queda el envío.
"""Informe por WhatsApp (opcional).

WhatsApp no muestra el HTML, así que el informe se pasa a texto. Hay dos modos (config.WHATSAPP_COMPLETO):
- completo (v15, viene activado): las 9 secciones con todo su contenido, partido en varios mensajes
  numerados (1/N, 2/N...) porque un solo mensaje sería demasiado largo para mandarlo por la URL;
- resumen: un solo mensaje corto (lo importante de hoy, clima, dólar, cortes).
El informe en HTML sigue yendo por mail.

El envío usa CallMeBot (https://www.callmebot.com/blog/free-api-whatsapp-messages/), un servicio
gratuito de un tercero, solo para uso personal y solo texto. Para activarlo:
1. Agendá el +34 610 08 06 60 y mandale por WhatsApp: "I allow callmebot to send me messages".
2. Te contesta con tu clave (apikey). Si en 2 minutos no llega, probá de nuevo a las 24 horas.
3. Cargá en GitHub los secretos WHATSAPP_TELEFONO (tu número, p. ej. +5491112345678) y CALLMEBOT_APIKEY.
"""

import os
import re
import time  # v15: pausa entre mensajes
from datetime import datetime

import requests

from informe import mensajeria  # v16: el texto se arma en mensajeria.py (compartido con Telegram)
from informe.modelo import Seccion

URL = "https://api.callmebot.com/whatsapp.php"
# v16: el armado del texto pasó a informe/mensajeria.py, para compartirlo con Telegram.
MAX_DESTACADOS = mensajeria.MAX_DESTACADOS
MAX_TEXTO = mensajeria.MAX_TEXTO
# v15: largo máximo de cada mensaje del informe completo, medido ya codificado para la URL (una tilde
# ocupa 6, un salto de línea 3). Unos 3.500 caracteres de texto. Los servidores suelen aceptar URLs de
# hasta 8 KB; si CallMeBot rechazara mensajes largos, bajá este número.
MAX_MENSAJE = 5000
PAUSA = 3  # v15: segundos entre mensajes, para que lleguen en orden y no saturar el servicio


def configurado() -> bool:
    return all(os.environ.get(v) for v in ("WHATSAPP_TELEFONO", "CALLMEBOT_APIKEY"))


def resumen(secciones: list[Seccion], ahora: datetime, mail: bool = False, version: str = "") -> str:
    """Un solo mensaje corto (v14)."""
    return mensajeria.resumen(secciones, ahora, mail=mail, version=version, formato=mensajeria.WHATSAPP)


def completo(secciones: list[Seccion], ahora: datetime, version: str = "",
             maximo: int = MAX_MENSAJE) -> list[str]:
    """El informe entero en mensajes numerados (v15)."""
    return mensajeria.completo(secciones, ahora, version=version, maximo=maximo, formato=mensajeria.WHATSAPP)


def _largo(texto: str) -> int:
    """Lo que ocupa el texto dentro de la URL."""
    return mensajeria.WHATSAPP.largo(texto)


def _telefono(valor: str) -> str:
    numero = re.sub(r"[^\d+]", "", valor)
    return numero if numero.startswith("+") else "+" + numero


def enviar(texto: str) -> None:
    """Manda el texto a tu WhatsApp. Los errores nunca muestran la clave ni el número."""
    telefono = _telefono(os.environ["WHATSAPP_TELEFONO"])
    clave = os.environ["CALLMEBOT_APIKEY"]
    try:
        r = requests.get(URL, params={"phone": telefono, "text": texto, "apikey": clave}, timeout=60)
    except requests.RequestException as e:
        # El mensaje de requests incluye la URL con la clave: no se muestra.
        raise RuntimeError(f"CallMeBot no respondió ({type(e).__name__})") from None
    if r.status_code != 200:
        respuesta = re.sub(r"<[^>]+>", " ", r.text)
        respuesta = " ".join(respuesta.replace(clave, "***").replace(telefono, "***").split())[:200]
        raise RuntimeError(f"CallMeBot respondió {r.status_code}: {respuesta}")


def enviar_varios(mensajes: list[str], pausa: float = PAUSA) -> None:
    """v15: manda los mensajes en orden. Si alguno falla, sigue con los demás y al final avisa."""
    fallados = []
    for i, m in enumerate(mensajes, 1):
        if i > 1:
            time.sleep(pausa)
        try:
            enviar(m)
        except RuntimeError as e:
            fallados.append(f"{i} ({e})")
    if fallados:
        raise RuntimeError(f"no salieron {len(fallados)} de {len(mensajes)} mensajes: " + "; ".join(fallados))
