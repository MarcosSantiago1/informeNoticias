"""Genera el informe diario.

Uso:
    python main.py                 # informe real (envía mail si está configurado)
    python main.py --demo          # datos de ejemplo, sin red, para ver el formato
    python main.py --sin-modelo    # sin resumen automático: titulares agrupados
    python main.py --sin-envio     # genera el HTML pero no manda mail, WhatsApp ni Telegram (v16)
"""

import argparse
import traceback
from datetime import date, datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import config
from informe import enviar, red, render, telegram, whatsapp  # v14: suma whatsapp; v16: suma telegram
from informe.fuentes import (alertastransito, ambiente, boletin, clima, congreso, discos, dolar, economia_real,
                             efemeride, elecciones, geopolitica, granos, mercados, noticias, onu,
                             referencia, salud, tecnologia)
from informe.modelo import Seccion, describir

RAIZ = Path(__file__).resolve().parent

# En modo demo, las fuentes con fecha usan este día para que coincidan con los ejemplos.
FECHA_DEMO = date(2026, 11, 24)  # martes


def ejecutar(titulo: str, fuente: str, funcion: Callable[[], Seccion]) -> Seccion:
    """Corre una fuente y, si falla, devuelve una sección de error en vez de romper el informe."""
    try:
        return funcion()
    except Exception as e:
        traceback.print_exc()
        return Seccion(titulo, "error", fuente=fuente,
                       consultado=datetime.now(ZoneInfo(config.ZONA_HORARIA)),
                       nota=f"Error: {describir(e)}: {str(e)[:150]}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--sin-modelo", action="store_true")
    p.add_argument("--sin-envio", action="store_true")
    args = p.parse_args()

    if args.demo:
        red.activar_demo(RAIZ / "ejemplos")
        config.FEEDS = {"Medio de ejemplo": "demo://noticias"}
        config.FEEDS_AMBIENTE = {"Medio de ejemplo": "demo://ambiente"}
        config.FEEDS_SALUD = {"Medio de ejemplo": "demo://salud"}
        config.FEEDS_CONGRESO = {"Medio de ejemplo": "demo://congreso"}
        config.FEEDS_ECONOMIA = {"Medio de ejemplo": "demo://economia"}
        config.FEEDS_TECNOLOGIA = {"Medio de ejemplo": "demo://tecnologia"}
        config.FEEDS_GEOPOLITICA = {"Medio de ejemplo": "demo://geopolitica"}
        config.FEEDS_AGRO = {"Medio de ejemplo": "demo://agro"}
        config.ARCHIVO_REFERENCIA = str(RAIZ / "salida" / "referencia-demo.json")

    ahora = datetime.now(ZoneInfo(config.ZONA_HORARIA))
    hoy = FECHA_DEMO if args.demo else ahora.date()
    ahora_fuentes = (datetime.combine(FECHA_DEMO, datetime.min.time().replace(hour=7),
                                      tzinfo=ahora.tzinfo) if args.demo else ahora)
    secciones = [
        ejecutar(f"Clima en {config.NOMBRE_LUGAR}", "Open-Meteo + SMN", lambda: clima.obtener(hoy)),
    ]
    usar_modelo = not (args.sin_modelo or args.demo)
    secciones.append(ejecutar(alertastransito.TITULO, "AlertasTransito",
                              lambda: alertastransito.obtener(ahora=ahora_fuentes)))
    # Logística urbana: cortes y transporte (y las demás categorías locales). El orden final de
    # las 9 secciones lo arma informe/bloques.py.
    try:
        secciones += noticias.obtener(usar_modelo=usar_modelo)
    except Exception as e:
        traceback.print_exc()
        secciones += [Seccion(c, "error", fuente="RSS", nota=f"Error: {type(e).__name__}")
                      for c in config.CATEGORIAS]
    secciones += [
        ejecutar("Dólar", "DolarApi + ArgentinaDatos", dolar.obtener),
        ejecutar(mercados.TITULO, "ArgentinaDatos + BCRA + RSS",
                 lambda: mercados.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(mercados.TITULO_PRECIOS, "RSS de economía",
                 lambda: mercados.obtener_precios(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(boletin.TITULO, "Boletín Oficial",
                 lambda: boletin.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(economia_real.TITULO_DATOS, "INDEC + Fed + CAMMESA + RSS",
                 lambda: economia_real.obtener_datos(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(economia_real.TITULO_AGRO, "Bichos de Campo",
                 lambda: economia_real.obtener_agro(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(granos.TITULO, "Bolsa de Cereales", lambda: granos.obtener(ahora=ahora_fuentes)),
        ejecutar(economia_real.TITULO_INDUSTRIA, "RSS de economía",
                 lambda: economia_real.obtener_industria(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
    ]

    secciones += [
        ejecutar(ambiente.TITULO, "GDACS + RSS",
                 lambda: ambiente.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(salud.TITULO, "OMS + OPS",
                 lambda: salud.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(congreso.TITULO, "RSS parlamentarios",
                 lambda: congreso.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(onu.TITULO, "UN Journal", lambda: onu.obtener(hoy)),
        ejecutar(geopolitica.TITULO, "RSS internacionales",
                 lambda: geopolitica.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(elecciones.TITULO, "Wikipedia",
                 lambda: elecciones.obtener(hoy, usar_modelo=usar_modelo)),
        ejecutar(tecnologia.TITULO, "RSS de tecnología",
                 lambda: tecnologia.obtener(usar_modelo=usar_modelo, ahora=ahora_fuentes)),
        ejecutar(discos.TITULO, "Wikipedia", lambda: discos.obtener(hoy)),
        ejecutar(referencia.TITULO, "datos.gob.ar",
                 lambda: referencia.obtener(ahora=ahora_fuentes)),
        ejecutar(efemeride.TITULO, "Wikipedia", lambda: efemeride.obtener(hoy)),
    ]

    html = render.generar_html(secciones, ahora, demo=args.demo)
    salida = RAIZ / "salida"
    salida.mkdir(exist_ok=True)
    archivo = salida / f"informe-{ahora:%Y-%m-%d}{'-demo' if args.demo else ''}.html"
    archivo.write_text(html, encoding="utf-8")
    print(f"Informe guardado en {archivo}")

    for s in secciones:
        print(f"  [{s.estado:>13}] {s.titulo}: {len(s.items)} ítems")

    # v14: el mail y el WhatsApp se mandan por separado: si falla uno, el otro sale igual.
    enviar_ahora = not args.sin_envio and not args.demo
    mail_ok, error_mail = False, None
    if enviar_ahora and enviar.configurado():
        try:
            enviar.enviar(f"Informe diario · {render.fecha_larga(ahora)}", html)
            mail_ok = True
            print("Mail enviado.")
        except Exception as e:
            traceback.print_exc()
            error_mail = e

    # v14: informe para WhatsApp. Siempre se guarda en salida/ para ver cómo queda.
    # v15: por defecto va completo, en varios mensajes; con WHATSAPP_COMPLETO = False, solo el resumen.
    if config.WHATSAPP_COMPLETO:
        mensajes = whatsapp.completo(secciones, ahora, version=config.VERSION)
    else:
        mensajes = [whatsapp.resumen(secciones, ahora, mail=mail_ok or args.demo, version=config.VERSION)]
    (salida / f"whatsapp-{ahora:%Y-%m-%d}{'-demo' if args.demo else ''}.txt").write_text(
        "\n\n---------\n\n".join(mensajes), encoding="utf-8")
    if enviar_ahora and whatsapp.configurado():
        try:
            whatsapp.enviar_varios(mensajes)
            print(f"WhatsApp enviado ({len(mensajes)} mensajes).")
        except Exception as e:
            print(f"No se pudo mandar el WhatsApp: {e}")

    # v16: Telegram. Manda el texto (completo o resumen, según config) y el HTML como archivo.
    textos_tg = telegram.mensajes(secciones, ahora, config.TELEGRAM_TEXTO, version=config.VERSION)
    (salida / f"telegram-{ahora:%Y-%m-%d}{'-demo' if args.demo else ''}.txt").write_text(
        "\n\n---------\n\n".join(textos_tg), encoding="utf-8")
    if enviar_ahora and telegram.configurado():
        adjunto = ((html, archivo.name, f"Informe diario · {render.fecha_larga(ahora)}. "
                    "Abrilo para verlo con el diseño completo.") if config.TELEGRAM_ARCHIVO else None)
        try:
            telegram.enviar_todo(textos_tg, adjunto)
            print(f"Telegram enviado ({len(textos_tg)} mensajes{' y el archivo' if adjunto else ''}).")
        except Exception as e:
            print(f"No se pudo mandar por Telegram: {e}")
    elif enviar_ahora:
        ayuda = telegram.ayuda_chat_id()  # solo si está el token pero falta el número de chat
        if ayuda:
            print(ayuda)

    if error_mail:  # v14: el workflow sigue marcando error si el mail falló
        raise SystemExit(f"No se pudo mandar el mail: {describir(error_mail)}")


if __name__ == "__main__":
    main()
