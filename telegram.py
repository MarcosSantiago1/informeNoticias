# v16: archivo nuevo. Informe por Telegram con un bot propio (API oficial y gratuita de Telegram).
"""Informe por Telegram (opcional).

Manda el informe a tu chat con un bot tuyo, usando la API oficial de Telegram
(https://core.telegram.org/bots/api). Qué se manda lo eligen dos opciones de config.py:
- TELEGRAM_TEXTO: "completo" (todo el informe en varios mensajes numerados), "resumen" (un mensaje
  corto) o "" (sin texto);
- TELEGRAM_ARCHIVO: además, el informe en HTML como archivo, para verlo con el diseño del mail.

Para activarlo:
1. En Telegram, escribile a @BotFather, mandale /newbot y seguí los pasos (nombre y un usuario que
   termine en "bot"). Te da un token: va en el secreto TELEGRAM_TOKEN.
2. Abrí el chat con tu bot nuevo y mandale cualquier mensaje (por ejemplo /start).
3. Para saber tu número de chat, abrí en el navegador https://api.telegram.org/bot<TOKEN>/getUpdates
   (con tu token en lugar de <TOKEN>) y buscá "chat":{"id":123456789. Ese número va en el secreto
   TELEGRAM_CHAT_ID. También aparece en el registro del workflow si corrés el informe sin ese secreto.
"""

import html
import os
import re
import time
from datetime import datetime

import requests

from informe import mensajeria
from informe.modelo import Seccion

API = "https://api.telegram.org/bot{token}/{metodo}"
# Telegram acepta hasta 4096 caracteres por mensaje, sin contar las etiquetas de formato.
# Se mide con etiquetas incluidas, así que 4000 queda del lado seguro.
MAX_MENSAJE = 4000
PAUSA = 1.5  # Telegram pide no mandar más de un mensaje por segundo al mismo chat
MAX_ESPERA = 30  # si Telegram pide esperar (demasiados mensajes seguidos), se reintenta una vez


class ErrorTelegram(RuntimeError):
    def __init__(self, codigo: int, descripcion: str, esperar: int | None = None):
        super().__init__(f"Telegram respondió {codigo}: {descripcion}")
        self.codigo, self.descripcion, self.esperar = codigo, descripcion, esperar


def configurado() -> bool:
    return all(os.environ.get(v) for v in ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID"))


def mensajes(secciones: list[Seccion], ahora: datetime, modo: str, version: str = "") -> list[str]:
    """El texto a mandar, con formato de Telegram (negritas, cursivas y links)."""
    if modo == "completo":
        return mensajeria.completo(secciones, ahora, version=version, maximo=MAX_MENSAJE,
                                   formato=mensajeria.TELEGRAM)
    if modo == "resumen":
        return [mensajeria.resumen(secciones, ahora, version=version, formato=mensajeria.TELEGRAM)]
    return []


def _llamar(metodo: str, **kwargs) -> dict | list | bool:
    """Llama a la API. Los errores nunca muestran el token (que va dentro de la URL)."""
    token = os.environ["TELEGRAM_TOKEN"]
    try:
        r = requests.post(API.format(token=token, metodo=metodo), timeout=60, **kwargs)
    except requests.RequestException as e:
        raise RuntimeError(f"Telegram no respondió ({type(e).__name__})") from None
    try:
        datos = r.json()
    except ValueError:
        datos = {}
    if not datos.get("ok"):
        descripcion = str(datos.get("description") or r.text[:200]).replace(token, "***")
        esperar = (datos.get("parameters") or {}).get("retry_after")
        raise ErrorTelegram(r.status_code, descripcion, esperar)
    return datos.get("result")


def _llamar_con_reintento(metodo: str, **kwargs):
    try:
        return _llamar(metodo, **kwargs)
    except ErrorTelegram as e:
        if not e.esperar or e.esperar > MAX_ESPERA:
            raise
        time.sleep(e.esperar)
        return _llamar(metodo, **kwargs)


def _sin_formato(texto: str) -> str:
    """El mismo texto sin etiquetas, por si Telegram no pudiera leer el formato."""
    texto = re.sub(r'<a href="([^"]*)">(.*?)</a>', lambda m: f"{m[2]}: {html.unescape(m[1])}", texto)
    return html.unescape(re.sub(r"<[^>]+>", "", texto))


def enviar_texto(texto: str) -> None:
    cuerpo = {"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": texto, "parse_mode": "HTML",
              "link_preview_options": {"is_disabled": True}}  # sin vista previa de cada link
    try:
        _llamar_con_reintento("sendMessage", json=cuerpo)
    except ErrorTelegram as e:
        if e.codigo != 400 or "pars" not in e.descripcion.lower():  # "can't parse entities"
            raise
        cuerpo["text"] = _sin_formato(texto)
        del cuerpo["parse_mode"]
        _llamar_con_reintento("sendMessage", json=cuerpo)


def enviar_archivo(contenido: str, nombre: str, leyenda: str) -> None:
    _llamar_con_reintento("sendDocument", data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "caption": leyenda[:1024]},
                          files={"document": (nombre, contenido.encode("utf-8"), "text/html")})


def enviar_todo(textos: list[str], archivo: tuple[str, str, str] | None = None, pausa: float = PAUSA) -> None:
    """Manda los mensajes en orden y, al final, el archivo (contenido, nombre, leyenda). Si algo
    falla, sigue con lo demás y al final avisa qué no salió."""
    envios = [(f"mensaje {n}", lambda t=t: enviar_texto(t)) for n, t in enumerate(textos, 1)]
    if archivo:
        envios.append(("archivo HTML", lambda: enviar_archivo(*archivo)))
    fallados = []
    for n, (nombre, envio) in enumerate(envios):
        if n:
            time.sleep(pausa)
        try:
            envio()
        except RuntimeError as e:
            fallados.append(f"{nombre} ({e})")
    if fallados:
        raise RuntimeError(f"no salieron {len(fallados)} de {len(envios)} envíos: " + "; ".join(fallados))


def ayuda_chat_id() -> str | None:
    """Si está el token pero falta TELEGRAM_CHAT_ID, busca quién le escribió al bot y explica qué
    número cargar. Telegram guarda esos mensajes 24 horas."""
    if not os.environ.get("TELEGRAM_TOKEN") or os.environ.get("TELEGRAM_CHAT_ID"):
        return None
    try:
        novedades = _llamar("getUpdates") or []
    except RuntimeError as e:
        return f"Falta el secreto TELEGRAM_CHAT_ID y no se pudo consultar al bot: {e}"
    chats = {}
    for n in novedades:
        chat = (n.get("message") or n.get("edited_message") or {}).get("chat") or {}
        if "id" in chat:
            chats[chat["id"]] = chat.get("first_name") or chat.get("title") or chat.get("username") or ""
    if not chats:
        return ("Falta el secreto TELEGRAM_CHAT_ID. Mandale un mensaje a tu bot desde Telegram y volvé a "
                "correr el informe en menos de 24 horas: acá va a aparecer el número a cargar.")
    lista = ", ".join(f"{nombre} → {chat_id}" for chat_id, nombre in chats.items())
    return f"Falta el secreto TELEGRAM_CHAT_ID. Le escribieron al bot: {lista}. Cargá tu número como TELEGRAM_CHAT_ID."
