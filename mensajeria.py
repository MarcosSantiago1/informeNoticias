# v16: archivo nuevo. El informe pasado a texto para mensajería (antes estaba en whatsapp.py).
# El mismo texto sirve para WhatsApp y para Telegram: cambia solo el formato (negritas, cursivas, links).
"""El informe en texto, para mandarlo por mensajería.

- completo(): las 9 secciones con todo su contenido, partido en varios mensajes numerados (1/N, 2/N...)
  porque entero no entra en uno solo.
- resumen(): un solo mensaje corto (lo importante de hoy, clima, dólar, cortes).

Solo usa lo que ya está en las secciones: no agrega ni inventa datos.
"""

import html
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable
from urllib.parse import quote_plus

from informe import bloques, render
from informe.modelo import Seccion

MAX_DESTACADOS = 6
MAX_CORTES = 3
MAX_LINEA = 220  # caracteres por viñeta en el resumen
MAX_TEXTO = 3000  # largo máximo del resumen


@dataclass(frozen=True)
class Formato:
    """Cómo se marca el texto en cada aplicación. `escapar` se aplica a todo dato que venga de las
    fuentes; `negrita` y `cursiva` reciben texto ya escapado."""
    negrita: Callable[[str], str]
    cursiva: Callable[[str], str]
    escapar: Callable[[str], str]
    link: Callable[[str, str], str]  # (nombre de la fuente, url) → texto
    largo: Callable[[str], int]  # cómo se mide el largo de un mensaje para respetar el tope


# WhatsApp (CallMeBot): *negrita*, _cursiva_, links a la vista. El texto viaja en la URL, así que el
# largo se mide ya codificado (una tilde ocupa 6, un salto de línea 3).
WHATSAPP = Formato(
    negrita=lambda t: f"*{t}*",
    cursiva=lambda t: f"_{t}_",
    escapar=lambda t: t,
    link=lambda fuente, url: f"{fuente}: {url}",
    largo=lambda t: len(quote_plus(t)),
)

# Telegram con parse_mode HTML: <b>, <i>, <a href>. Hay que escapar <, > y & de los datos.
# El tope de Telegram cuenta el texto visible; medir con etiquetas incluidas queda del lado seguro.
TELEGRAM = Formato(
    negrita=lambda t: f"<b>{t}</b>",
    cursiva=lambda t: f"<i>{t}</i>",
    escapar=lambda t: html.escape(t, quote=False),
    link=lambda fuente, url: f'<a href="{html.escape(url)}">{html.escape(fuente, quote=False)}</a>',
    largo=len,
)


def _una_linea(texto: str) -> str:
    return " ".join(texto.split())


def _corto(texto: str, maximo: int = MAX_LINEA) -> str:
    texto = _una_linea(texto)
    return texto if len(texto) <= maximo else texto[:maximo - 1].rstrip() + "…"


def _sin_parentesis(texto: str) -> str:
    return re.sub(r"\s*\(.*\)$", "", texto)


def _nombre(titulo: str) -> str:
    return "Clima" if titulo.startswith("Clima en ") else titulo


# ---- Resumen corto (v14) ---------------------------------------------------------------------

def resumen(secciones: list[Seccion], ahora: datetime, mail: bool = False, version: str = "",
            formato: Formato = WHATSAPP) -> str:
    """Un solo mensaje corto."""
    b, i, e = formato.negrita, formato.cursiva, formato.escapar
    por_titulo = {s.titulo: s for s in secciones}
    lineas = [f"{b('Informe diario')} · {render.fecha_larga(ahora)}"]

    destacados = [(s.titulo, it) for s in secciones for it in s.items if it.urgencia == "alta"]
    ya = {id(it) for _, it in destacados[:MAX_DESTACADOS]}
    if destacados:
        lineas += ["", b("Lo importante hoy")]
        lineas += [f"• {e(_nombre(t))}: {e(_corto(it.texto))}" for t, it in destacados[:MAX_DESTACADOS]]
        if len(destacados) > MAX_DESTACADOS:
            lineas.append(f"• y {len(destacados) - MAX_DESTACADOS} más en el informe completo.")
    lineas.append("")

    clima = next((s for s in secciones if s.titulo.startswith("Clima en ")), None)
    if clima and clima.estado == "ok":
        normal = next((it for it in clima.items if it.urgencia is None), None)
        if normal:
            lineas.append(f"{b('Clima:')} {e(_corto(normal.texto))}")
    elif clima and clima.estado == "error":
        lineas.append(f"{b('Clima:')} no se pudo consultar.")

    dolar = por_titulo.get("Dólar")
    if dolar and dolar.estado == "ok" and len(dolar.tabla) > 1:
        encabezado = dolar.tabla[0]
        col = encabezado.index("Venta") if "Venta" in encabezado else 2
        precios = [f"{_sin_parentesis(fila[0])} {fila[col]}" for fila in dolar.tabla[1:] if len(fila) > col]
        lineas.append(f"{b('Dólar (venta):')} " + e(" · ".join(precios)))
    elif dolar and dolar.estado == "error":
        lineas.append(f"{b('Dólar:')} no se pudo consultar.")

    transporte = [por_titulo[t] for t in bloques.TRANSPORTE if t in por_titulo]
    cortes = [it for s in transporte if s.estado == "ok" for it in s.items if id(it) not in ya]
    if transporte:
        lineas.append(b("Cortes y transporte:"))
        errores = [s.titulo for s in transporte if s.estado == "error"]
        if cortes:
            lineas += [f"• {e(_corto(it.texto))}" for it in cortes[:MAX_CORTES]]
        elif any(id(it) in ya for s in transporte for it in s.items):
            lineas.append("Ver arriba, en lo importante.")
        elif not errores:
            lineas.append(e(bloques.SIN_CORTES))
        if errores:
            lineas.append("(No se pudo consultar: " + e(", ".join(errores)) + ".)")
        programados = por_titulo.get("Cortes programados de hoy")
        if programados and programados.estado == "sin_novedades" and programados.nota:
            lineas.append(f"({e(_corto(programados.nota))})")

    caidas = render.fallas(secciones)
    if caidas:
        lineas += ["", f"⚠️ Fuentes caídas hoy: {len(caidas)}" + (" (detalle en el mail)." if mail else ".")]
    lineas += ["", "El informe completo te llegó al mail." if mail else "",
               i(e(version)) if version else ""]
    texto = "\n".join(lineas).strip()
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto if len(texto) <= MAX_TEXTO else texto[:MAX_TEXTO - 1].rstrip() + "…"


# ---- Informe completo (v15) ------------------------------------------------------------------

def _fila(encabezado: list[str], fila: list[str], formato: Formato) -> str:
    """Una fila de tabla en una línea: "Blue: Compra $1.480 · Venta $1.500 · Var. +0,7%"."""
    e = formato.escapar
    if len(fila) == 2:
        return f"• {e(fila[0])}: {e(fila[1])}"
    pares = [f"{h} {c}" if h else c for h, c in zip(encabezado[1:], fila[1:]) if c]
    return f"• {e(fila[0])}: " + e(" · ".join(pares))


def _links(links, formato: Formato) -> list[str]:
    return [f"   ↳ {formato.link(l.fuente, l.url)}" for l in links]


def _subseccion(s: Seccion, solo: bool, formato: Formato) -> list[str]:
    i, e = formato.cursiva, formato.escapar
    lineas = []
    if not solo:
        lineas.append(i(e(s.titulo)) + (" (no se pudo consultar)" if s.estado == "error" else ""))
    if s.tabla:
        lineas += [_fila(s.tabla[0], f, formato) for f in s.tabla[1:]]
    for it in s.items:
        lineas.append(("❗ " if it.urgencia == "alta" else "• ") + e(_una_linea(it.texto)))
        lineas += _links(it.links, formato)
    if not s.items and s.estado == "error":
        lineas.append("No se pudo consultar hoy.")
    pie = f"Fuente: {s.fuente or '—'}" + (f". {_una_linea(s.nota)}" if s.nota else "")
    lineas.append(i(e(pie)))
    return lineas


def _partes(secciones: list[Seccion], ahora: datetime, version: str, formato: Formato) -> list[str]:
    """El informe en partes que no conviene cortar (cada sección del informe es una parte)."""
    b, i, e = formato.negrita, formato.cursiva, formato.escapar
    destacados = [(s.titulo, it) for s in secciones for it in s.items if it.urgencia == "alta"]
    caidas = render.fallas(secciones)
    armados, dato, sueltas = bloques.armar(secciones)

    inicio = [f"{b('Informe diario')} · {render.fecha_larga(ahora)}"]
    if destacados or caidas:
        inicio += ["", b("Lo importante hoy")]
        inicio += [f"• {e(_nombre(t))}: {e(_una_linea(it.texto))}" for t, it in destacados]
        if caidas:
            inicio.append(f"• Fuentes caídas: {len(caidas)} (detalle al final).")
    partes = ["\n".join(inicio)]

    for bloque in armados:
        lineas = [b(e(f"{bloque.numero}. {bloque.titulo}"))]
        for s in bloque.secciones:
            lineas += _subseccion(s, bloque.unica, formato) + [""]
        if bloque.vacio:
            lineas.append(e(bloque.vacio))
        partes.append("\n".join(lineas).strip())
    for s in sueltas:
        partes.append("\n".join([b(e(s.titulo)), *_subseccion(s, True, formato)]))

    final = []
    if dato:
        if dato.items:
            final.append(f"{b('Dato del día:')} {e(_una_linea(dato.items[0].texto))}")
            final += _links(dato.items[0].links, formato)
        else:
            final.append(f"{b('Dato del día:')} {e(dato.nota or 'Dato no disponible aún.')}")
    if caidas:
        final += ["", f"⚠️ {b('Secciones caídas hoy')}"]
        final += [f"• {e(nombre)}: {e(por_que)}." for nombre, por_que in caidas]
        final.append("Si una sigue caída varios días seguidos, probablemente la fuente cambió su "
                     "dirección o su formato y hay que actualizar el código.")
    final += ["", i("Informe generado automáticamente. Los resúmenes pueden contener errores: ante algo "
                    "importante, abrí la fuente original.") + (f" {i(e(version))}" if version else "")]
    partes.append("\n".join(final).strip())
    return partes


def _juntar(trozos: list[str], maximo: int, separador: str, largo: Callable[[str], int]) -> list[str]:
    """Junta trozos seguidos mientras entren en `maximo`."""
    salida, actual = [], ""
    for trozo in trozos:
        if actual and largo(actual + separador + trozo) > maximo:
            salida.append(actual)
            actual = trozo
        else:
            actual = f"{actual}{separador}{trozo}" if actual else trozo
    return salida + ([actual] if actual else [])


def _cortar(texto: str, maximo: int, largo: Callable[[str], int]) -> list[str]:
    """Parte un texto demasiado largo: primero entre subsecciones, después entre renglones y,
    si un renglón solo ya no entra, por caracteres."""
    if largo(texto) <= maximo:
        return [texto]
    trozos = []
    for subseccion in texto.split("\n\n"):
        if largo(subseccion) <= maximo:
            trozos.append(subseccion)
            continue
        renglones = []
        for renglon in subseccion.split("\n"):
            while largo(renglon) > maximo:
                corte = maximo // 6  # peor caso: cada carácter ocupa 6 en la URL
                renglones.append(renglon[:corte])
                renglon = renglon[corte:]
            renglones.append(renglon)
        trozos += _juntar(renglones, maximo, "\n", largo)
    return _juntar(trozos, maximo, "\n\n", largo)


def completo(secciones: list[Seccion], ahora: datetime, version: str = "", maximo: int = 5000,
             formato: Formato = WHATSAPP) -> list[str]:
    """El informe entero en la menor cantidad de mensajes, numerados (1/N). `maximo` es el largo de
    cada mensaje, medido como dice el formato."""
    tope = maximo - 20  # lugar para el "(1/N)"
    trozos = [trozo for parte in _partes(secciones, ahora, version, formato)
              for trozo in _cortar(parte, tope, formato.largo)]
    mensajes = _juntar(trozos, tope, "\n\n", formato.largo)
    if len(mensajes) == 1:
        return mensajes
    return [f"({n}/{len(mensajes)})\n{m}" for n, m in enumerate(mensajes, 1)]
