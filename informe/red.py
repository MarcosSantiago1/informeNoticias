"""Acceso a la red en un solo lugar, para poder simularlo en modo demo y en los tests."""

import os
from pathlib import Path
from urllib.parse import urlencode

import requests

# Wikipedia pide un User-Agent que identifique al cliente y, si se puede, un contacto.
# Definí INFORME_CONTACTO (un mail o la URL de tu repo) para sumarlo.
AGENTE = "informe-diario/0.2 (uso personal" + (
    f"; {os.environ['INFORME_CONTACTO']}" if os.environ.get("INFORME_CONTACTO") else "") + ")"
TIMEOUT = 20

# En modo demo, cada URL (con sus parámetros) que contenga una de estas claves se lee de
# un archivo local. Se prueban en orden: poné primero las claves más específicas.
_demo: list[tuple[str, Path]] | None = None


def activar_demo(carpeta: Path) -> None:
    global _demo
    _demo = [
        ("148.3_INIVELNAL", carpeta / "referencia_ipc.json"),
        ("150.1_LA_POBREZA", carpeta / "referencia_cbt.json"),
        ("150.1_LA_INDICIA", carpeta / "referencia_cba.json"),
        ("57.1_SMVMM", carpeta / "referencia_smvm.json"),
        ("58.1_MP_0_M", carpeta / "referencia_jubilacion.json"),
        ("45.2_ECTDT_0_T", carpeta / "referencia_desempleo.json"),
        ("open-meteo", carpeta / "clima.json"),
        ("dolarapi", carpeta / "dolar.json"),
        *[(f"argentinadatos.com/v1/cotizaciones/dolares/{casa}", carpeta / f"dolar_historico_{casa}.json")
          for casa in ("oficial", "blue", "bolsa", "contadoconliqui")],
        ("smn.gob.ar/v1/warning/alert", carpeta / "smn_alertas.json"),
        ("smn.gob.ar/v1/warning/heat", carpeta / "smn_calor.json"),
        ("smn.gob.ar/v1/warning/shortterm", carpeta / "smn_corto_plazo.json"),
        ("who.int/api/news/diseaseoutbreaknews", carpeta / "oms_brotes.json"),
        ("demo://salud", carpeta / "salud.xml"),
        ("demo://congreso", carpeta / "congreso.xml"),
        ("demo://noticias", carpeta / "noticias.xml"),
        ("demo://economia", carpeta / "economia.xml"),
        ("demo://tecnologia", carpeta / "tecnologia.xml"),
        ("demo://geopolitica", carpeta / "geopolitica.xml"),
        ("riesgo-pais", carpeta / "riesgo_pais.json"),
        ("api.bcra.gob.ar/estadisticas/v4.0/monetarias/1?", carpeta / "bcra_reservas.json"),
        ("api.bcra.gob.ar/estadisticas/v4.0/monetarias", carpeta / "bcra_variables.json"),
        ("indec.gob.ar/Calendario", carpeta / "indec_calendario.html"),
        ("federalreserve.gov", carpeta / "fed_calendario.html"),
        ("onthisday", carpeta / "efemerides.json"),
        ("journal-api.un.org/api/v2/meetings/all", carpeta / "onu_reuniones.json"),
        ("journal-api.un.org/api/v2/meetings/official", carpeta / "onu_detalle.json"),
        ("electoral_calendar", carpeta / "elecciones_calendario.json"),
        ("prop=extracts", carpeta / "elecciones_extractos.json"),
        ("albums", carpeta / "discos.json"),
        ("gdacs", carpeta / "gdacs.xml"),
        ("demo://ambiente", carpeta / "ambiente.xml"),
        ("demo://agro", carpeta / "agro.xml"),
        ("alertastransito.com", carpeta / "alertastransito.html"),
        ("bolsadecereales.com", carpeta / "bolsa_cereales.html"),
        ("boletinoficial.gob.ar", carpeta / "boletin_primera.html"),
        ("microfe.cammesa.com", carpeta / "cammesa_gu_semanal.zip"),
        ("api.cammesa.com", carpeta / "cammesa_demanda.json"),
    ]


def demo_activo() -> bool:
    return _demo is not None


def _archivo_demo(url: str, params: dict | None) -> Path:
    completa = url + ("?" + urlencode(params) if params else "")
    for clave, archivo in _demo or []:
        if clave in completa:
            return archivo
    raise ConnectionError(f"Sin datos de ejemplo para {completa}")


def _leer_demo(url: str, params: dict | None) -> str:
    return _archivo_demo(url, params).read_text(encoding="utf-8")


def get_bytes(url: str, params: dict | None = None, timeout: int | None = None) -> bytes:
    """Para archivos (zip, xlsx). Usa un timeout más largo porque pueden pesar algunos MB."""
    if _demo is not None:
        return _archivo_demo(url, params).read_bytes()
    r = requests.get(url, params=params, timeout=timeout or TIMEOUT * 3, headers={"User-Agent": AGENTE})
    r.raise_for_status()
    return r.content


def get_texto(url: str, params: dict | None = None) -> str:
    if _demo is not None:
        return _leer_demo(url, params)
    r = requests.get(url, params=params, timeout=TIMEOUT, headers={"User-Agent": AGENTE})
    r.raise_for_status()
    return r.text


def get_json(url: str, params: dict | None = None):
    if _demo is not None:
        import json
        return json.loads(_leer_demo(url, params))
    r = requests.get(url, params=params, timeout=TIMEOUT, headers={"User-Agent": AGENTE})
    r.raise_for_status()
    return r.json()
