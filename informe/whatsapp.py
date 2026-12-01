# v14: archivo nuevo. Resumen corto del informe para WhatsApp y envío con CallMeBot.
# v15: suma el informe completo partido en varios mensajes (completo, enviar_varios).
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
from urllib.parse import quote_plus  # v15: para medir el largo en la URL

import requests

from informe import bloques, render
from informe.modelo import Seccion

URL = "https://api.callmebot.com/whatsapp.php"
MAX_DESTACADOS = 6
MAX_CORTES = 3
MAX_LINEA = 220  # caracteres por viñeta
MAX_TEXTO = 3000  # el texto viaja en la URL: mejor que no sea enorme
# v15: largo máximo de cada mensaje del informe completo, medido ya codificado para la URL (una tilde
# ocupa 6, un salto de línea 3). Unos 3.500 caracteres de texto. Los servidores suelen aceptar URLs de
# hasta 8 KB; si CallMeBot rechazara mensajes largos, bajá este número.
MAX_MENSAJE = 5000
PAUSA = 3  # v15: segundos entre mensajes, para que lleguen en orden y no saturar el servicio


def configurado() -> bool:
    return all(os.environ.get(v) for v in ("WHATSAPP_TELEFONO", "CALLMEBOT_APIKEY"))


def _corto(texto: str, maximo: int = MAX_LINEA) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= maximo else texto[:maximo - 1].rstrip() + "…"


def _sin_parentesis(texto: str) -> str:
    return re.sub(r"\s*\(.*\)$", "", texto)


def _nombre(titulo: str) -> str:
    return "Clima" if titulo.startswith("Clima en ") else titulo


def resumen(secciones: list[Seccion], ahora: datetime, mail: bool = False, version: str = "") -> str:
    """Arma el texto del mensaje. Solo usa lo que ya está en las secciones: no agrega datos."""
    por_titulo = {s.titulo: s for s in secciones}
    lineas = [f"*Informe diario* · {render.fecha_larga(ahora)}"]

    destacados = [(s.titulo, it) for s in secciones for it in s.items if it.urgencia == "alta"]
    ya = {id(it) for _, it in destacados[:MAX_DESTACADOS]}
    if destacados:
        lineas += ["", "*Lo importante hoy*"]
        lineas += [f"• {_nombre(t)}: {_corto(it.texto)}" for t, it in destacados[:MAX_DESTACADOS]]
        if len(destacados) > MAX_DESTACADOS:
            lineas.append(f"• y {len(destacados) - MAX_DESTACADOS} más en el informe completo.")
    lineas.append("")

    clima = next((s for s in secciones if s.titulo.startswith("Clima en ")), None)
    if clima and clima.estado == "ok":
        normal = next((it for it in clima.items if it.urgencia is None), None)
        if normal:
            lineas.append(f"*Clima:* {_corto(normal.texto)}")
    elif clima and clima.estado == "error":
        lineas.append("*Clima:* no se pudo consultar.")

    dolar = por_titulo.get("Dólar")
    if dolar and dolar.estado == "ok" and len(dolar.tabla) > 1:
        encabezado = dolar.tabla[0]
        col = encabezado.index("Venta") if "Venta" in encabezado else 2
        precios = [f"{_sin_parentesis(fila[0])} {fila[col]}" for fila in dolar.tabla[1:] if len(fila) > col]
        lineas.append("*Dólar (venta):* " + " · ".join(precios))
    elif dolar and dolar.estado == "error":
        lineas.append("*Dólar:* no se pudo consultar.")

    transporte = [por_titulo[t] for t in bloques.TRANSPORTE if t in por_titulo]
    cortes = [it for s in transporte if s.estado == "ok" for it in s.items if id(it) not in ya]
    if transporte:
        lineas.append("*Cortes y transporte:*")
        errores = [s.titulo for s in transporte if s.estado == "error"]
        if cortes:
            lineas += [f"• {_corto(it.texto)}" for it in cortes[:MAX_CORTES]]
        elif any(id(it) in ya for s in transporte for it in s.items):
            lineas.append("Ver arriba, en lo importante.")
        elif not errores:
            lineas.append(bloques.SIN_CORTES)
        if errores:
            lineas.append("(No se pudo consultar: " + ", ".join(errores) + ".)")
        programados = por_titulo.get("Cortes programados de hoy")
        if programados and programados.estado == "sin_novedades" and programados.nota:
            lineas.append(f"({_corto(programados.nota)})")

    caidas = render.fallas(secciones)
    if caidas:
        lineas += ["", f"⚠️ Fuentes caídas hoy: {len(caidas)}" + (" (detalle en el mail)." if mail else ".")]
    lineas += ["", "El informe completo te llegó al mail." if mail else "",
               f"_{version}_" if version else ""]
    texto = "\n".join(lineas).strip()
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto if len(texto) <= MAX_TEXTO else texto[:MAX_TEXTO - 1].rstrip() + "…"


# v15: informe completo en texto, con el mismo contenido y orden que el HTML.

def _fila(encabezado: list[str], fila: list[str]) -> str:
    """Una fila de tabla en una línea: "Blue: Compra $1.480 · Venta $1.500 · Var. +0,7%"."""
    if len(fila) == 2:
        return f"• {fila[0]}: {fila[1]}"
    pares = [f"{h} {c}" if h else c for h, c in zip(encabezado[1:], fila[1:]) if c]
    return f"• {fila[0]}: " + " · ".join(pares)


def _subseccion(s: Seccion, solo: bool) -> list[str]:
    lineas = []
    if not solo:
        lineas.append(f"_{s.titulo}_" + (" (no se pudo consultar)" if s.estado == "error" else ""))
    if s.tabla:
        lineas += [_fila(s.tabla[0], f) for f in s.tabla[1:]]
    for it in s.items:
        lineas.append(("❗ " if it.urgencia == "alta" else "• ") + " ".join(it.texto.split()))
        lineas += [f"   ↳ {l.fuente}: {l.url}" for l in it.links]
    if not s.items and s.estado == "error":
        lineas.append("No se pudo consultar hoy.")
    pie = f"Fuente: {s.fuente or '—'}" + (f". {' '.join(s.nota.split())}" if s.nota else "")
    lineas.append(f"_{pie}_")
    return lineas


def _partes(secciones: list[Seccion], ahora: datetime, version: str) -> list[str]:
    """El informe en partes que no conviene cortar (cada sección del informe es una parte)."""
    destacados = [(s.titulo, it) for s in secciones for it in s.items if it.urgencia == "alta"]
    caidas = render.fallas(secciones)
    armados, dato, sueltas = bloques.armar(secciones)

    inicio = [f"*Informe diario* · {render.fecha_larga(ahora)}"]
    if destacados or caidas:
        inicio += ["", "*Lo importante hoy*"]
        inicio += [f"• {_nombre(t)}: {' '.join(it.texto.split())}" for t, it in destacados]
        if caidas:
            inicio.append(f"• Fuentes caídas: {len(caidas)} (detalle al final).")
    partes = ["\n".join(inicio)]

    for b in armados:
        lineas = [f"*{b.numero}. {b.titulo}*"]
        for s in b.secciones:
            lineas += _subseccion(s, b.unica) + [""]
        if b.vacio:
            lineas.append(b.vacio)
        partes.append("\n".join(lineas).strip())
    for s in sueltas:
        partes.append("\n".join([f"*{s.titulo}*", *_subseccion(s, True)]))

    final = []
    if dato:
        if dato.items:
            final.append(f"*Dato del día:* {' '.join(dato.items[0].texto.split())}")
            final += [f"   ↳ {l.fuente}: {l.url}" for l in dato.items[0].links]
        else:
            final.append(f"*Dato del día:* {dato.nota or 'Dato no disponible aún.'}")
    if caidas:
        final += ["", "⚠️ *Secciones caídas hoy*"]
        final += [f"• {nombre}: {por_que}." for nombre, por_que in caidas]
        final.append("Si una sigue caída varios días seguidos, probablemente la fuente cambió su "
                     "dirección o su formato y hay que actualizar el código.")
    final += ["", "_Informe generado automáticamente. Los resúmenes pueden contener errores: ante algo "
              "importante, abrí la fuente original._" + (f" _{version}_" if version else "")]
    partes.append("\n".join(final).strip())
    return partes


def _largo(texto: str) -> int:
    """Lo que ocupa el texto dentro de la URL (las tildes y los saltos de línea ocupan más)."""
    return len(quote_plus(texto))


def _juntar(trozos: list[str], maximo: int, separador: str) -> list[str]:
    """Junta trozos seguidos mientras entren en `maximo`."""
    salida, actual = [], ""
    for trozo in trozos:
        if actual and _largo(actual + separador + trozo) > maximo:
            salida.append(actual)
            actual = trozo
        else:
            actual = f"{actual}{separador}{trozo}" if actual else trozo
    return salida + ([actual] if actual else [])


def _cortar(texto: str, maximo: int) -> list[str]:
    """Parte un texto demasiado largo: primero entre subsecciones, después entre renglones y,
    si un renglón solo ya no entra, por caracteres."""
    if _largo(texto) <= maximo:
        return [texto]
    trozos = []
    for subseccion in texto.split("\n\n"):
        if _largo(subseccion) <= maximo:
            trozos.append(subseccion)
            continue
        renglones = []
        for renglon in subseccion.split("\n"):
            while _largo(renglon) > maximo:
                corte = maximo // 6  # peor caso: cada carácter ocupa 6 en la URL
                renglones.append(renglon[:corte])
                renglon = renglon[corte:]
            renglones.append(renglon)
        trozos += _juntar(renglones, maximo, "\n")
    return _juntar(trozos, maximo, "\n\n")


def completo(secciones: list[Seccion], ahora: datetime, version: str = "",
             maximo: int = MAX_MENSAJE) -> list[str]:
    """El informe entero en la menor cantidad de mensajes, numerados (1/N). `maximo` es el largo
    de cada mensaje ya codificado para la URL."""
    tope = maximo - 20  # lugar para el "(1/N)"
    trozos = [trozo for parte in _partes(secciones, ahora, version) for trozo in _cortar(parte, tope)]
    mensajes = _juntar(trozos, tope, "\n\n")
    if len(mensajes) == 1:
        return mensajes
    return [f"({i}/{len(mensajes)})\n{m}" for i, m in enumerate(mensajes, 1)]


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
