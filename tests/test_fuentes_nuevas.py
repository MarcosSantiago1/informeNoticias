"""Tests de las fuentes ONU, elecciones, discos y ambiente. Sin red ni modelo real.

Los archivos de tests/datos/ son extractos reales de Wikipedia (noviembre de 2026), para que
los parsers se prueben contra el formato verdadero y no solo contra los ejemplos del demo.
"""

import json
import re
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import config  # noqa: E402
from informe import red  # noqa: E402
from informe import resumen_llm  # noqa: E402
from informe import bloques  # noqa: E402
from informe.modelo import Item, Seccion  # noqa: E402
import tempfile  # noqa: E402
from informe.fuentes import boletin, cammesa, economia_real, referencia  # noqa: E402
from informe.fuentes import (ambiente, bcra, clima, congreso, discos, dolar, efemeride,  # noqa: E402
                             elecciones, feeds_resumidos, geopolitica, mercados, onu, salud, smn,
                             tecnologia)
from informe.modelo import Noticia  # noqa: E402

DATOS = Path(__file__).resolve().parent / "datos"


class ConDemo(unittest.TestCase):
    """Activa el modo demo (lee ejemplos/ en vez de la red) y lo apaga al terminar."""

    def setUp(self):
        red.activar_demo(RAIZ / "ejemplos")
        self._feeds = {n: getattr(config, n) for n in self.FEEDS_DEMO}
        for nombre, url in self.FEEDS_DEMO.items():
            setattr(config, nombre, {"Medio de ejemplo": url})

    def tearDown(self):
        red._demo = None
        for nombre, valor in self._feeds.items():
            setattr(config, nombre, valor)

    FEEDS_DEMO = {"FEEDS_AMBIENTE": "demo://ambiente", "FEEDS_SALUD": "demo://salud",
                  "FEEDS_CONGRESO": "demo://congreso", "FEEDS_ECONOMIA": "demo://economia",
                  "FEEDS_TECNOLOGIA": "demo://tecnologia", "FEEDS_GEOPOLITICA": "demo://geopolitica",
                  "FEEDS_AGRO": "demo://agro"}


# ---- ONU -----------------------------------------------------------------------------------

AGENDA_REAL = (
    '<p class="indent0"><i class="fa fa-caret-right" aria-hidden="true"></i> Adoption of the agenda</p>'
    '<p class="indent0"><i class="fa fa-caret-right" aria-hidden="true"></i> Maintenance of international '
    "peace and security</p><p class='indent1'><i class=\"fa fa-circle\" aria-hidden=\"true\"></i> Conflict "
    "resolution in an era of rapid technological change -&nbsp;<a href='https://docs.un.org/en/S/2026/889"
    "?direct=true' target='_blank'>S/2026/889</a></p>"
)


class TestOnu(ConDemo):
    def test_orden_del_dia_real(self):
        self.assertEqual(onu.temas_del_orden_del_dia(AGENDA_REAL), [
            "Maintenance of international peace and security: Conflict resolution in an era of "
            "rapid technological change - S/2026/889"])

    def test_filtra_organos_y_convierte_hora(self):
        s = onu.obtener(date(2026, 11, 24))
        self.assertEqual(s.estado, "ok")
        self.assertEqual(len(s.items), 3)  # la ACABQ queda afuera
        self.assertTrue(s.items[0].texto.startswith("Consejo de Seguridad · 12:00"))  # 10:00 NY
        self.assertIn("(a puerta cerrada)", s.items[1].texto)
        self.assertNotIn("Adoption of the agenda", s.items[0].texto)

    def test_dia_sin_reuniones(self):
        red._demo = None
        original = red.get_json
        red.get_json = lambda url, params=None: {"officialMeetings": {"groups": []}}
        try:
            s = onu.obtener(date(2026, 11, 29))
        finally:
            red.get_json = original
        self.assertEqual(s.estado, "sin_novedades")


# ---- Elecciones ----------------------------------------------------------------------------

class TestElecciones(ConDemo):
    def setUp(self):
        super().setUp()
        self.real = elecciones.parsear_calendario(
            (DATOS / "calendario_real_2026.txt").read_text(encoding="utf-8"), 2026)

    def test_parsea_calendario_real(self):
        por_fecha = {(e.desde, e.pais) for e in self.real}
        self.assertIn((date(2026, 11, 15), "Cape Verde"), por_fecha)
        self.assertIn((date(2026, 11, 29), "Spain"), por_fecha)        # línea "**"
        self.assertIn((date(2026, 11, 29), "Switzerland"), por_fecha)
        self.assertIn((date(2026, 12, 6), "Northern Cyprus"), por_fecha)  # sin ":" tras la fecha
        self.assertNotIn("Iran", {e.pais for e in self.real})         # elecciones indirectas
        sark = next(e for e in self.real if e.pais == "Sark")
        self.assertTrue(sark.territorio)
        self.assertEqual(sark.articulo, "2026 Sark general election")

    def test_ref_no_ensucia_el_nombre(self):
        nz = next(e for e in self.real if e.pais == "New Zealand")
        self.assertEqual(nz.organo, "Parliament")

    def test_oracion_con_resultado(self):
        intro = ("Presidential elections were held in Cape Verde on 15 November 2026. Incumbent "
                 "president José Maria Neves won a second consecutive term against Joana Rosa.")
        self.assertIn("won a second consecutive term", elecciones.oracion_con_resultado(intro))
        futuro = ("A general election is to be held in Sark in 2026. Half of the elected "
                  "conseillers in the Chief Pleas will be elected, alongside a vacant seat.")
        self.assertIsNone(elecciones.oracion_con_resultado(futuro))

    def test_hoy_y_ayer_sin_modelo(self):
        s = elecciones.obtener(date(2026, 11, 24), usar_modelo=False)
        textos = [i.texto for i in s.items]
        self.assertEqual(s.estado, "ok")
        self.assertIn("Syldavia – Parliament: se vota hoy.", textos)
        self.assertTrue(any("Freedonia" in t and "54.2%" in t for t in textos))
        self.assertFalse(any("Elbonia" in t for t in textos))  # indirecta: no entra

    def test_resumen_con_cifra_inventada_se_descarta(self):
        respuesta = json.dumps({"resultados": [
            {"id": 0, "resumen": "Ganó Firefly con el 54.2% de los votos."},
            {"id": 1, "resumen": "Ganó el oficialismo con el 61% de los votos."},  # 61 no está
            {"id": 7, "resumen": "Una elección que no pedimos, con 50%."},
        ]})
        intros = {0: "Firefly won with 54.2% of the vote.", 1: "The ruling party won."}
        salida = elecciones.resumir_resultados(intros, llamar=lambda _: respuesta)
        self.assertEqual(salida, {0: "Ganó Firefly con el 54.2% de los votos."})

    def test_sin_elecciones(self):
        s = elecciones.obtener(date(2026, 11, 10), usar_modelo=False)
        self.assertEqual(s.estado, "sin_novedades")
        self.assertEqual(s.nota, elecciones.SIN_EVENTOS)


# ---- Discos --------------------------------------------------------------------------------

class TestDiscos(ConDemo):
    def test_fechas(self):
        self.assertEqual(discos.fechas_a_buscar(date(2026, 11, 20)), (date(2026, 11, 20), []))
        viernes, recientes = discos.fechas_a_buscar(date(2026, 11, 24))  # martes
        self.assertEqual(viernes, date(2026, 11, 20))
        self.assertEqual(recientes, [date(2026, 11, 24), date(2026, 11, 23), date(2026, 11, 22)])

    def test_parsea_tabla_real(self):
        filas = discos.parsear_mes((DATOS / "discos_real_2026_11.txt").read_text(encoding="utf-8"),
                                   2026, 11)
        del_20 = [f for f in filas if f["fecha"] == date(2026, 11, 20)]
        self.assertEqual(len(del_20), 5)  # el rowspan aplica la fecha a las filas siguientes
        bom = filas[0]
        self.assertEqual(bom["artista"], "BOM (Miranda! and Lali)")
        self.assertEqual(bom["genero"], "Italo disco, dance-pop, house")
        thanatos = next(f for f in filas if f["album"] == "Thanatos")
        self.assertEqual(thanatos["articulo"], "Thanatos (Atlas Sound album)")
        self.assertEqual(thanatos["sello"], "4AD")
        vega = next(f for f in filas if f["artista"] == "Alan Vega")
        self.assertEqual(vega["album"], "Live at Max's Kansas City")  # sin la <ref>

    def test_seccion_demo(self):
        s = discos.obtener(date(2026, 11, 24))
        self.assertEqual(s.estado, "ok")
        self.assertTrue(3 <= len(s.items) <= 5)
        self.assertFalse(any("Disco Anterior" in i.texto for i in s.items))  # 13/11: fuera
        self.assertTrue(any("Lanzamiento Sorpresa" in i.texto and "22/11" in i.texto
                            for i in s.items))


# ---- Ambiente ------------------------------------------------------------------------------

class TestAmbiente(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_gdacs_solo_naranja_y_roja_recientes_sin_sequias(self):
        xml = (RAIZ / "ejemplos" / "gdacs.xml").read_text(encoding="utf-8")
        alertas = ambiente.alertas_gdacs(xml, datetime(2026, 11, 23, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(len(alertas), 2)
        self.assertTrue(alertas[0].texto.startswith("Alerta roja"))
        self.assertEqual(alertas[0].urgencia, "alta")
        self.assertFalse(any("Borduria" in a.texto for a in alertas))  # sequía
        self.assertTrue(alertas[0].links[0].url.startswith("https://"))

    def test_seccion_sin_modelo_descarta_viejas(self):
        s = ambiente.obtener(usar_modelo=False, ahora=self.AHORA)
        textos = " ".join(i.texto for i in s.items)
        self.assertEqual(s.estado, "ok")
        self.assertNotIn("Noticia vieja", textos)
        self.assertLessEqual(len([i for i in s.items if "GDACS" not in i.texto]), 2)

    def test_todas_las_fuentes_caidas(self):
        red._demo = []  # modo demo sin archivos: toda URL falla
        s = ambiente.obtener(usar_modelo=False, ahora=self.AHORA)
        self.assertEqual(s.estado, "error")



# ---- SMN -----------------------------------------------------------------------------------

# Respuesta real de /v1/warning/alert/location/4864 (24/11/2026, recortada): todo en nivel 1.
SMN_REAL_SIN_ALERTA = {"area_id": 762, "updated": "2026-11-24T17:30:12-03:00", "warnings": [
    {"date": "2026-11-24", "max_level": 1, "events": [
        {"id": 37, "max_level": 1, "levels": {"early_morning": None, "morning": None,
                                              "afternoon": None, "night": 1}},
        {"id": 41, "max_level": 1, "levels": {"early_morning": None, "morning": None,
                                              "afternoon": None, "night": 1}}]}]}


class TestSmn(ConDemo):
    def test_nivel_1_no_es_alerta(self):
        self.assertEqual(smn.interpretar_alertas(SMN_REAL_SIN_ALERTA, date(2026, 11, 24)), [])

    def test_alerta_con_franjas_y_orden(self):
        datos = json.loads((RAIZ / "ejemplos" / "smn_alertas.json").read_text(encoding="utf-8"))
        alertas = smn.interpretar_alertas(datos, date(2026, 11, 24))
        self.assertEqual(alertas[0], (3, "Alerta amarilla por tormenta (tarde, noche)"))
        self.assertEqual(alertas[1], (2, "Advertencia por viento (tarde)"))

    def test_otro_dia_sin_datos(self):
        self.assertEqual(smn.interpretar_alertas(SMN_REAL_SIN_ALERTA, date(2026, 11, 30)), [])

    def test_clima_sigue_si_el_smn_falla(self):
        red._demo = [k for k in red._demo if "smn.gob.ar" not in k[0]]
        s = clima.obtener(date(2026, 11, 24))
        self.assertEqual(s.estado, "ok")
        self.assertIn("dato aún no disponible", s.items[0].texto)
        self.assertIn("No se pudo consultar del SMN", s.nota)

    def test_clima_con_alerta_arriba(self):
        s = clima.obtener(date(2026, 11, 24))
        self.assertTrue(s.items[0].texto.startswith("SMN: Alerta amarilla"))
        self.assertEqual(s.items[0].urgencia, "alta")


# ---- Dólar ---------------------------------------------------------------------------------

class TestDolar(ConDemo):
    def test_variacion_contra_el_dia_anterior(self):
        historico = [{"venta": 1600, "fecha": "2026-11-20"}, {"venta": 1650, "fecha": "2026-11-23"},
                     {"venta": 1700, "fecha": "2026-11-24"}]  # el del mismo día no cuenta
        var, ref = dolar.variacion(1683.0, historico, date(2026, 11, 24))
        self.assertAlmostEqual(var, 2.0)
        self.assertEqual(ref, date(2026, 11, 23))

    def test_sin_historico(self):
        self.assertIsNone(dolar.variacion(1500, [], date(2026, 11, 24)))

    def test_tabla_con_los_cuatro_tipos_y_variacion(self):
        s = dolar.obtener()
        self.assertEqual(s.tabla[0], ["Tipo", "Compra", "Venta", "Var."])
        self.assertEqual([f[0] for f in s.tabla[1:]], ["Oficial (BNA)", "Blue", "MEP", "CCL"])
        for fila in s.tabla[1:]:
            self.assertRegex(fila[3], r"^[+-]\d+,\d%$")
        self.assertIn("3/11", s.nota)
        self.assertTrue(any(i.texto.startswith("Brecha") for i in s.items))

    def test_si_argentinadatos_falla_sale_sd(self):
        red._demo = [k for k in red._demo if "argentinadatos" not in k[0]]
        s = dolar.obtener()
        self.assertEqual(s.estado, "ok")
        self.assertTrue(all(f[3] == "s/d" for f in s.tabla[1:]))
        self.assertIn("Sin variación para", s.nota)


# ---- Salud ---------------------------------------------------------------------------------

class TestSalud(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_partes_oms_ventana(self):
        datos = json.loads((RAIZ / "ejemplos" / "oms_brotes.json").read_text(encoding="utf-8"))
        partes = salud.partes_oms(datos, datetime(2026, 11, 22, 22, 0, tzinfo=timezone.utc))
        self.assertEqual(len(partes), 1)
        self.assertTrue(partes[0]["link"].endswith("/item/2026-DON000"))
        self.assertNotIn("<p>", partes[0]["bajada"])

    def test_seccion_sin_modelo(self):
        s = salud.obtener(usar_modelo=False, ahora=self.AHORA)
        textos = " ".join(i.texto for i in s.items)
        self.assertEqual(s.estado, "ok")
        self.assertLessEqual(len(s.items), 2)
        self.assertIn("Syldavia", textos)
        self.assertNotIn("vieja", textos)


# ---- Congreso ------------------------------------------------------------------------------

class TestCongreso(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_filtra_noticias_legislativas_y_agrega_agendas(self):
        s = congreso.obtener(usar_modelo=False, ahora=self.AHORA)
        textos = " ".join(i.texto for i in s.items)
        self.assertNotIn("gobernador", textos.lower())
        fuentes = [l.fuente for l in s.items[-1].links]
        self.assertIn("Agenda Senado", fuentes)
        self.assertIn("24,11,2026", s.items[-1].links[-1].url)

    def test_modelo_sin_nada_para_hoy(self):
        from informe import resumen_llm
        original = resumen_llm.resumir
        resumen_llm.resumir = lambda *a, **k: resumen_llm.validar('{"puntos": []}', [])
        try:
            s = congreso.obtener(usar_modelo=True, ahora=self.AHORA)
        finally:
            resumen_llm.resumir = original
        self.assertEqual(s.estado, "sin_novedades")
        self.assertEqual(s.items[0].texto, congreso.SIN_ACTIVIDAD)



# ---- Mercados y precios --------------------------------------------------------------------

# Fragmento real del calendario del INDEC (25/11/2026).
INDEC_REAL = """<div class="col-xl-9"><div class="row"><div class="col-xl-10"><a >
 <div class="row " style="color:#2a2a2a;"><div class="col-xl-8">
 <div class="cal-content text-calendario">
     Encuesta de supermercados. Septiembre de 2026
 </div></div><div class="col-xl-2 col-6">
 <div class="cal-content text-calendario text-center">

     16:00hs
 </div>"""

FED_REAL = """<h4><a>2026 FOMC Meetings</a></h4></div> <div class="row fomc-meeting">
<div class="fomc-meeting__month col-xs-5 col-sm-3 col-md-2"><strong>January</strong></div>
<div class="fomc-meeting__date col-xs-4 col-sm-9 col-md-10 col-lg-1">27-28</div> ...
<div class="fomc-meeting__month col-xs-5"><strong>December</strong></div>
<div class="fomc-meeting__date col-xs-4">8-9*</div></div>
<h4><a>2025 FOMC Meetings</a></h4>
<div class="fomc-meeting__month"><strong>August</strong></div><div class="fomc-meeting__date">22 (notation vote)</div>
<h4><a>2024 FOMC Meetings</a></h4>
<div class="fomc-meeting__month"><strong>Apr/May</strong></div><div class="fomc-meeting__date">30-1</div>"""


class TestMercados(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_bcra_con_valores_reales(self):
        # Valores reales de /estadisticas/v4.0/monetarias (24/11/2026).
        variables = [
            {"idVariable": 1, "ultFechaInformada": "2026-11-19", "ultValorInformado": 49442},
            {"idVariable": 5, "ultFechaInformada": "2026-11-24", "ultValorInformado": 1592.0227},
            {"idVariable": 7, "ultFechaInformada": "2026-11-20", "ultValorInformado": 22.5},
            {"idVariable": 44, "ultFechaInformada": "2026-11-20", "ultValorInformado": 23.75},
            {"idVariable": 27, "ultFechaInformada": "2026-10-31", "ultValorInformado": 2.2}]
        serie = [{"fecha": "2026-11-19", "valor": 49442.0}, {"fecha": "2026-11-18", "valor": 49553.0}]
        (item,) = bcra.items_bcra(variables, serie)
        self.assertEqual(item.texto, "BCRA: reservas USD 49.442 M (19/11, -111 M); mayorista "
                                     "$1.592,02 (24/11); tasas BADLAR 22,50%, TAMAR 23,75% TNA; "
                                     "inflación de 10/2026: 2,2%.")

    def test_bcra_caido_no_rompe_la_seccion(self):
        red._demo = [k for k in red._demo if "bcra" not in k[0]]
        s = mercados.obtener(usar_modelo=False, ahora=self.AHORA)
        self.assertIn("BCRA: dato aún no disponible.", [i.texto for i in s.items])
        self.assertIn("BCRA", s.nota)

    def test_indec_real(self):
        self.assertEqual(mercados.agenda_indec(INDEC_REAL),
                         [("Encuesta de supermercados. Septiembre de 2026", "16:00hs")])

    def test_fed_real(self):
        self.assertEqual(mercados.decisiones_fed(FED_REAL, 2026), [date(2026, 1, 28), date(2026, 12, 9)])
        self.assertEqual(mercados.decisiones_fed(FED_REAL, 2025), [])  # voto por escrito: no
        self.assertEqual(mercados.decisiones_fed(FED_REAL, 2024), [date(2024, 5, 1)])

    def test_riesgo_pais(self):
        it = mercados.riesgo_pais([{"valor": 1050, "fecha": "2026-11-20"},
                                   {"valor": 1035, "fecha": "2026-11-23"}])
        self.assertEqual(it.texto, "Riesgo país: 1035 puntos (23/11), -15 contra el registro anterior.")

    def test_seccion_sin_modelo_no_inventa_cierres(self):
        s = mercados.obtener(usar_modelo=False, ahora=self.AHORA)
        textos = [i.texto for i in s.items]
        self.assertTrue(any("Merval y S&P 500: dato aún no disponible" in t for t in textos))
        self.assertTrue(any(t.startswith("Última rueda informada por el BCRA") for t in textos))
        self.assertFalse(any("INDEC" in t for t in textos))  # ahora va en "Datos y termómetros"

    def test_cifra_inventada_se_descarta(self):
        ns = [Noticia(0, "El Merval subió 2,1%", "El S&P 500 bajó 0,4%.", "https://e.com/0", "M", None)]
        respuesta = json.dumps({"puntos": [
            {"resumen": "El Merval subió 2.1% y el S&P 500 bajó 0,4%.", "ids": [0], "urgencia": "baja"},
            {"resumen": "El Merval subió 3,5% en la última rueda.", "ids": [0], "urgencia": "baja"}]})
        items = resumen_llm.resumir("M", ns, llamar=lambda _: respuesta, validar_cifras=True)
        self.assertEqual([i.texto for i in items], ["El Merval subió 2.1% y el S&P 500 bajó 0,4%."])

    def test_precios_filtra_por_claves(self):
        s = mercados.obtener_precios(usar_modelo=False, ahora=self.AHORA)
        textos = " ".join(i.texto for i in s.items)
        self.assertIn("boleto", textos)
        self.assertNotIn("balance", textos)


# ---- Tecnología, geopolítica, efeméride -----------------------------------------------------

class TestOtrasSecciones(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_claves_cortas_son_palabra_entera(self):
        self.assertIsNone(re.search(feeds_resumidos._patron("ai"), "calidad del aire"))
        self.assertIsNotNone(re.search(feeds_resumidos._patron("ia"), "un modelo de ia abierto"))
        self.assertIsNotNone(re.search(feeds_resumidos._patron("ciberataque"), "ciberataques masivos"))

    def test_tecnologia(self):
        s = tecnologia.obtener(usar_modelo=False, ahora=self.AHORA)
        self.assertEqual(len(s.items), 2)
        self.assertNotIn("auricular", " ".join(i.texto for i in s.items))

    def test_geopolitica(self):
        s = geopolitica.obtener(usar_modelo=False, ahora=self.AHORA)
        self.assertNotIn("festival", " ".join(i.texto for i in s.items))

    def test_efemeride_prefiere_argentina(self):
        s = efemeride.obtener(date(2026, 11, 24))
        self.assertIn("Buenos Aires", s.items[0].texto)
        self.assertIn("hace 125 años", s.items[0].texto)

    def test_efemeride_vacia(self):
        self.assertIsNone(efemeride.elegir([]))


if __name__ == "__main__":
    unittest.main()


# ---- Fase 5: BCRA MULC, Boletín Oficial, CAMMESA, economía real y bloques ------------------

class TestMulc(unittest.TestCase):
    def test_compra_y_venta(self):
        compra = bcra.items_bcra([{"idVariable": 78, "ultFechaInformada": "2026-11-20",
                                   "ultValorInformado": 125.0}], None)
        self.assertEqual(compra[0].texto, "Última rueda informada por el BCRA (20/11): compró US$ 125 M "
                                          "en el mercado de cambios.")
        venta = bcra.items_bcra([{"idVariable": 78, "ultFechaInformada": "2026-11-20",
                                  "ultValorInformado": -40.0}], None)
        self.assertIn("vendió US$ 40 M", venta[0].texto)


# Estructura de un aviso real de boletinoficial.gob.ar/seccion/primera (nov. 2026), con textos acortados.
BOLETIN_REAL = (
    '<h5 class="seccion-rubro">RESOLUCIONES</h5>'
    '<a href="/detalleAviso/primera/335512/20261124" onclick="x()"><div class="linea-aviso">'
    '<p class="item">SECRETARÍA DE ENERGÍA</p>'
    '<p class="item-detalle" ><small>Resolución 460/2026</small></p>'
    '<p class="item-detalle" ><small>RESOL-2026-460-APN-SE#MEC</small></p></div></a>'
)


class TestBoletin(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_parsea_estructura_real(self):
        (n,) = boletin.parsear(BOLETIN_REAL)
        self.assertEqual((n["rubro"], n["organismo"], n["norma"]),
                         ("RESOLUCIONES", "SECRETARÍA DE ENERGÍA", "Resolución 460/2026"))
        self.assertEqual(n["fecha"], date(2026, 11, 24))
        self.assertTrue(n["link"].startswith("https://www.boletinoficial.gob.ar/detalleAviso/primera/335512/"))

    def test_sin_modelo_descarta_rutina_y_normas_de_otro_dia(self):
        s = boletin.obtener(usar_modelo=False, ahora=self.AHORA)
        textos = " ".join(i.texto for i in s.items)
        self.assertIn("Decreto 900/2026", textos)
        self.assertIn("Resolución 50/2026", textos)
        self.assertNotIn("Desígnase", textos)
        self.assertNotIn("Norma de ayer", textos)

    def test_boletin_sin_publicar(self):
        s = boletin.obtener(usar_modelo=False, ahora=datetime(2026, 11, 25, 10, 0, tzinfo=timezone.utc))
        self.assertEqual(s.estado, "sin_novedades")


class TestCammesa(unittest.TestCase):
    @staticmethod
    def curva(pico_ayer, pico_semana, puntos=288):
        return [{"demAyer": pico_ayer if i == 150 else 12000, "demSemanaAnt": pico_semana if i == 160 else 12000}
                for i in range(puntos)]

    def test_pico_con_valores_reales(self):
        # Picos reales de la curva del SADI del 23/11/2026: ayer 19.056 MW, semana anterior 21.203 MW.
        it = cammesa.pico_de_ayer(self.curva(19056, 21203))
        self.assertEqual(it.texto, "Demanda eléctrica (CAMMESA): pico de ayer 19.056 MW, -10,1% contra "
                                   "el mismo día de la semana pasada.")

    def test_curva_incompleta_no_informa(self):
        self.assertIsNone(cammesa.pico_de_ayer(self.curva(19056, 21203, puntos=80)))


class TestEconomiaReal(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def test_datos_sin_modelo(self):
        s = economia_real.obtener_datos(usar_modelo=False, ahora=self.AHORA)
        textos = [i.texto for i in s.items]
        self.assertTrue(any(t.startswith("INDEC publica hoy") for t in textos))
        self.assertTrue(any("Reserva Federal" in t for t in textos))
        self.assertTrue(any(t.startswith("Demanda eléctrica (CAMMESA)") for t in textos))
        self.assertIn("consultoras requieren el resumen", s.nota)

    def test_todo_caido_es_error(self):
        red._demo = [k for k in red._demo if not any(x in k[0] for x in ("indec", "federal", "cammesa"))]
        s = economia_real.obtener_datos(usar_modelo=False, ahora=self.AHORA)
        self.assertEqual(s.estado, "error")

    def test_agro_e_industria(self):
        agro = economia_real.obtener_agro(usar_modelo=False, ahora=self.AHORA)
        self.assertIn("trigo", agro.items[0].texto)
        industria = economia_real.obtener_industria(usar_modelo=False, ahora=self.AHORA)
        self.assertEqual(len(industria.items), 1)
        self.assertIn("UIA", industria.items[0].texto)


class TestBloques(unittest.TestCase):
    @staticmethod
    def sec(titulo, n=1, estado=None):
        items = [Item(f"{titulo} {i}") for i in range(n)]
        return Seccion(titulo, estado or ("ok" if n else "sin_novedades"), items)

    def base(self, **cambios):
        titulos = ["Clima en CABA", "Cortes y tránsito", "Transporte público", "Dólar", "Pulso de mercado",
                   "Boletín Oficial / Regulación", "Datos y termómetros", "Pulso agro",
                   "Congreso Nacional (agenda del día)", "Naciones Unidas (agenda del día)",
                   "Elecciones en el mundo", "Geopolítica express", "Clima global y ambiente",
                   "Salud pública", "Radar de IA y tecnología", "Nuevos discos", "Cierre rápido"]
        return [self.sec(t, cambios.get(t, 1)) for t in titulos]

    def test_orden_y_dato_del_dia(self):
        bs, dato, sueltas = bloques.armar(self.base())
        self.assertEqual([b.numero for b in bs], list(range(1, 10)))
        self.assertEqual(dato.titulo, "Cierre rápido")
        self.assertEqual(sueltas, [])

    def test_zero_noise_omite_4_6_7_8(self):
        vacias = {t: 0 for t in ["Congreso Nacional (agenda del día)", "Naciones Unidas (agenda del día)",
                                 "Clima global y ambiente", "Salud pública", "Radar de IA y tecnología",
                                 "Elecciones en el mundo", "Geopolítica express", "Nuevos discos"]}
        bs, _, _ = bloques.armar(self.base(**vacias))
        self.assertEqual([b.numero for b in bs], [1, 2, 3, 5, 9])
        self.assertTrue(all(b.vacio for b in bs if b.numero in (5, 9)))

    def test_error_no_se_oculta(self):
        secs = self.base(**{"Salud pública": 0})
        secs[13] = Seccion("Salud pública", "error")
        bs, _, _ = bloques.armar(secs)
        self.assertIn(7, [b.numero for b in bs])

    def test_subitems_vacios_de_la_seccion_3_se_omiten(self):
        bs, _, _ = bloques.armar(self.base(**{"Pulso agro": 0}))
        b3 = next(b for b in bs if b.numero == 3)
        self.assertNotIn("Pulso agro", [s.titulo for s in b3.secciones])

    def test_transporte_normal(self):
        bs, _, _ = bloques.armar(self.base(**{"Cortes y tránsito": 0, "Transporte público": 0}))
        textos = [i.texto for s in bs[0].secciones for i in s.items]
        self.assertIn(bloques.SIN_CORTES, textos)

    def test_tope_de_tres_en_mundo_repartido(self):
        bs, _, _ = bloques.armar(self.base(**{"Elecciones en el mundo": 3, "Geopolítica express": 2}))
        b5 = next(b for b in bs if b.numero == 5)
        self.assertEqual([len(s.items) for s in b5.secciones], [2, 1])


class TestReferencia(ConDemo):
    AHORA = datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc)

    def setUp(self):
        super().setUp()
        self.archivo = Path(tempfile.mkdtemp()) / "referencia.json"

    def filas(self, s):
        salida = {}
        for nombre, valor in s.tabla[1:]:
            nombre, _, periodo = nombre.replace(" ● nuevo", "").partition(" · ")
            salida[nombre] = [nombre, valor, periodo]
        return salida

    def test_valores_reales(self):
        s = referencia.obtener(self.AHORA, self.archivo)
        f = self.filas(s)
        # IPC real de oct. 2026 (12785,9321) contra sep. (12514,1508) y oct. 2025 (9603,8623).
        self.assertEqual(f["Inflación (INDEC)"][1:], ["2,2% mensual · 33,1% interanual", "oct 2026"])
        self.assertEqual(f["Desempleo (EPH)"][1:], ["7,9%", "2º trim. 2026"])
        self.assertEqual(f["Canasta básica total (hogar de 4)"][1], "$1.632.505")

    def test_salario_minimo_ignora_meses_futuros(self):
        f = self.filas(referencia.obtener(self.AHORA, self.archivo))
        self.assertEqual(f["Salario mínimo"][1:], ["$385.000", "nov 2026"])

    def test_marca_nuevo_cuando_cambia_el_periodo(self):
        self.archivo.write_text(json.dumps({"inflacion": {"periodo": "sep 2026", "valor": "x",
                                                          "consultado": "2026-10-20"}}))
        s = referencia.obtener(self.AHORA, self.archivo)
        self.assertTrue(s.tabla[1][0].endswith("● nuevo"))
        self.assertIn("Inflación", s.items[0].texto)
        self.assertEqual(json.loads(self.archivo.read_text())["inflacion"]["periodo"], "oct 2026")

    def test_sin_red_usa_lo_guardado(self):
        referencia.obtener(self.AHORA, self.archivo)
        red._demo = [k for k in red._demo if "_" not in k[0] or "dolar" in k[0]]
        s = referencia.obtener(self.AHORA, self.archivo)
        self.assertEqual(self.filas(s)["Desempleo (EPH)"][1], "7,9%")
        self.assertIn("último valor guardado", s.nota)

    def test_sin_red_ni_guardado_no_inventa(self):
        red._demo = []
        s = referencia.obtener(self.AHORA, self.archivo)
        self.assertEqual(s.estado, "error")


class TestGranos(ConDemo):
    def test_valores_reales_del_flash(self):
        from informe.fuentes import granos
        s = granos.obtener()
        self.assertEqual(s.tabla[1:], [["Trigo", "$298.490", "US$221"], ["Maíz", "$270.212", "US$198"],
                                       ["Soja", "$560.000", "US$482"], ["Girasol", "s/d", "US$593"]])
        self.assertIn("24/11", s.nota)

    def test_girasol_no_confunde_monedas(self):
        # En la web real, la fila "Disponible US$/t" del girasol trae 750000 (un valor en pesos).
        from informe.fuentes import granos
        self.assertNotIn("$750.000", str(granos.obtener().tabla))

    def test_pagina_sin_flash(self):
        from informe.fuentes import granos
        red._demo = [k for k in red._demo if "bolsadecereales" not in k[0]] + [
            ("bolsadecereales.com", RAIZ / "ejemplos" / "agro.xml")]
        from informe.modelo import FormatoCambiado
        with self.assertRaises(FormatoCambiado):
            granos.obtener()


class TestCammesaIndustria(ConDemo):
    def test_coincide_con_los_indicadores_de_cammesa(self):
        # En el Excel real del 24/11/2026, CAMMESA calcula para INDUSTRIAS: nov. 2026 1193,60 MW,
        # +0,13% contra nov. 2025 y -2,22% contra oct. 2026. El ejemplo reproduce esos promedios.
        it = cammesa.obtener_item_industria()
        self.assertEqual(it.texto, "Demanda eléctrica de la industria (grandes usuarios, CAMMESA): 1.194 MW "
                                   "de promedio en los días hábiles de noviembre hasta el 18/11, +0,1% "
                                   "interanual y -2,2% contra octubre (dato semanal, provisorio).")

    def test_sin_columna_industrias_falla_claro(self):
        with self.assertRaises(ValueError):
            cammesa.serie_industria([{"A": "46344", "F": "Hábil", "N": "1000"}])

    def test_zip_caido_no_rompe_datos(self):
        red._demo = [k for k in red._demo if "microfe" not in k[0]]
        s = economia_real.obtener_datos(usar_modelo=False, ahora=datetime(2026, 11, 24, 10, 0, tzinfo=timezone.utc))
        self.assertIn("CAMMESA grandes usuarios", s.nota)
        self.assertEqual(s.estado, "ok")


class TestFiltroCortes(unittest.TestCase):
    def clasificar(self, *titulos):
        from informe.fuentes import noticias
        notas = [Noticia(i, t, "", f"https://example.com/{i}", "Medio", None) for i, t in enumerate(titulos)]
        return [n.titulo for n in noticias.clasificar(notas)["Cortes y tránsito"]]

    def test_deja_cortes_reales(self):
        self.assertEqual(self.clasificar(
            "Corte total en la Avenida 9 de Julio por una manifestación",
            "Cierran la autopista Dellepiane por obras: los desvíos",
            "Piquete en el Puente Pueyrredón: demoras para entrar a la Ciudad"), [
            "Corte total en la Avenida 9 de Julio por una manifestación",
            "Cierran la autopista Dellepiane por obras: los desvíos",
            "Piquete en el Puente Pueyrredón: demoras para entrar a la Ciudad"])

    def test_descarta_noticias_sociales(self):
        self.assertEqual(self.clasificar(
            "Marcha del orgullo: miles de personas en todo el país",
            "Movilización de jubilados: reclamo por los haberes",
            "La Corte Suprema falló a favor de los docentes porteños",
            "Obras de arte robadas en Palermo",
            "Cortes de luz en el AMBA: miles de usuarios sin servicio"), [])


class TestAlertasTransito(ConDemo):
    def obtener(self, dia):
        from informe.fuentes import alertastransito
        return alertastransito.obtener(datetime(2026, 11, dia, 7, 0, tzinfo=timezone.utc))

    def test_sabado_solo_cortes_del_sabado(self):
        textos = " ".join(i.texto for i in self.obtener(28).items)
        self.assertIn("Evento de Veleros", textos)
        self.assertIn("15K Under Armour", textos)   # "viernes, sábado y domingo"
        self.assertNotIn("Boedo", textos)            # solo domingos
        self.assertNotIn("Curapaligüe", textos)      # solo viernes
        self.assertNotIn("García Lorca", textos)     # lista de obras, después del separador

    def test_domingo(self):
        textos = " ".join(i.texto for i in self.obtener(29).items)
        self.assertIn("Boedo", textos)
        self.assertNotIn("Veleros", textos)

    def test_dia_sin_publicar_no_muestra_otro_dia(self):
        s = self.obtener(30)
        self.assertEqual(s.estado, "sin_novedades")
        self.assertIn("todavía no publicó", s.nota)

    def test_lineas_resuelve_entidades_y_divs(self):
        from informe.fuentes import alertastransito
        self.assertEqual(alertastransito.lineas('<div class="post-body"><div>&#10060;Corte total de X.</div>'
                                                '<div>Horario: Sábado de 9 a 12 h.</div></div>'),
                         ["❌Corte total de X.", "Horario: Sábado de 9 a 12 h."])


class TestCartelDeCaidas(unittest.TestCase):
    def test_fallas_enteras_y_parciales(self):
        from informe import render
        secciones = [
            Seccion("Granos (Bolsa de Cereales)", "error",
                    nota="Error: FormatoCambiado: no se encontró el Flash de Cotizaciones en la página"),
            Seccion("Dólar", "error", nota="Error: HTTPError 404: 404 Client Error: Not Found for url"),
            Seccion("Datos y termómetros", "ok", [Item("x")],
                    nota="INDEC, Fed y CAMMESA: fuentes oficiales. No se pudo consultar: CAMMESA (ReadTimeout), "
                         "calendario INDEC (HTTPError 410)."),
            Seccion("Pulso agro", "ok", [Item("y")]),
        ]
        self.assertEqual(render.fallas(secciones), [
            ("Granos (Bolsa de Cereales)", "la página cambió de formato"),
            ("Dólar", "la dirección (endpoint) cambió o ya no existe"),
            ("Datos y termómetros → CAMMESA", "la fuente no respondió"),
            ("Datos y termómetros → calendario INDEC", "la dirección (endpoint) cambió o ya no existe"),
        ])

    def test_cartel_al_final(self):
        from informe import render
        html = render.generar_html([Seccion("Dólar", "error", nota="Error: HTTPError 404: x")],
                                   datetime(2026, 11, 28, 7, 0, tzinfo=timezone.utc))
        self.assertIn("Secciones caídas hoy", html)
        self.assertLess(html.index("Secciones caídas hoy"), html.index("<footer>"))
        self.assertGreater(html.index("Secciones caídas hoy"), html.index("Dólar y termómetro"))


# v14: tests nuevos del resumen por WhatsApp.
class TestWhatsapp(unittest.TestCase):
    AHORA = datetime(2026, 11, 28, 6, 40, tzinfo=timezone.utc)

    def secciones(self, cortes_estado="ok"):
        return [
            Seccion("Clima en San Telmo, CABA", "ok", [
                Item("SMN: Alerta amarilla por tormenta (tarde).", urgencia="alta"),
                Item("Lluvia débil. Mínima 18 °C, máxima 27 °C."),
                Item("Índice UV máximo: 8."),
            ]),
            Seccion("Cortes programados de hoy", cortes_estado,
                    [Item("Marcha de jubilados al Congreso. Horario: 17 h")] if cortes_estado == "ok" else [],
                    nota=None if cortes_estado == "ok" else "AlertasTransito todavía no publicó el pronóstico de hoy."),
            Seccion("Dólar", "ok", [Item("Brecha blue / oficial: 3,4%")], tabla=[
                ["Tipo", "Compra", "Venta", "Var."],
                ["Oficial (BNA)", "$1.400,00", "$1.450,00", "+0,3%"],
                ["Blue", "$1.480,00", "$1.500,00", "+0,7%"],
            ]),
            Seccion("Granos (Bolsa de Cereales)", "error", nota="Error: FormatoCambiado: x"),
        ]

    def test_resumen(self):
        from informe import whatsapp
        texto = whatsapp.resumen(self.secciones(), self.AHORA, mail=True, version="v14")
        self.assertTrue(texto.startswith("*Informe diario* · sábado 28 de noviembre de 2026"))
        self.assertIn("• Clima: SMN: Alerta amarilla por tormenta (tarde).", texto)
        self.assertIn("*Clima:* Lluvia débil. Mínima 18 °C, máxima 27 °C.", texto)
        self.assertIn("*Dólar (venta):* Oficial $1.450,00 · Blue $1.500,00", texto)
        self.assertIn("• Marcha de jubilados al Congreso. Horario: 17 h", texto)
        self.assertIn("⚠️ Fuentes caídas hoy: 1 (detalle en el mail).", texto)
        self.assertIn("El informe completo te llegó al mail.", texto)
        self.assertTrue(texto.endswith("_v14_"))

    def test_sin_mail_no_promete_mail(self):
        from informe import whatsapp
        texto = whatsapp.resumen(self.secciones(), self.AHORA, mail=False)
        self.assertNotIn("mail", texto)

    def test_sin_datos_no_inventa(self):
        from informe import whatsapp
        texto = whatsapp.resumen([], self.AHORA)
        self.assertEqual(texto, "*Informe diario* · sábado 28 de noviembre de 2026")

    def test_sin_cortes_publicados(self):
        from informe import whatsapp
        texto = whatsapp.resumen(self.secciones("sin_novedades"), self.AHORA)
        self.assertIn(bloques.SIN_CORTES, texto)
        self.assertIn("(AlertasTransito todavía no publicó el pronóstico de hoy.)", texto)

    def test_cortes_caidos_no_dice_que_no_hay(self):
        from informe import whatsapp
        secciones = [Seccion("Cortes programados de hoy", "error", nota="Error: Timeout")]
        texto = whatsapp.resumen(secciones, self.AHORA)
        self.assertNotIn(bloques.SIN_CORTES, texto)
        self.assertIn("(No se pudo consultar: Cortes programados de hoy.)", texto)

    def test_largo_maximo(self):
        from informe import whatsapp
        muchas = [Seccion(f"Sección {i}", "ok", [Item("x" * 500, urgencia="alta")]) for i in range(20)]
        texto = whatsapp.resumen(muchas, self.AHORA)
        self.assertLessEqual(len(texto), whatsapp.MAX_TEXTO)
        self.assertIn(f"• y {20 - whatsapp.MAX_DESTACADOS} más en el informe completo.", texto)

    def test_configurado(self):
        import os
        from unittest import mock
        from informe import whatsapp
        with mock.patch.dict(os.environ, {"WHATSAPP_TELEFONO": "", "CALLMEBOT_APIKEY": "123"}):
            self.assertFalse(whatsapp.configurado())
        with mock.patch.dict(os.environ, {"WHATSAPP_TELEFONO": "+5491100000000", "CALLMEBOT_APIKEY": "123"}):
            self.assertTrue(whatsapp.configurado())

    def test_enviar(self):
        import os
        from unittest import mock
        from informe import whatsapp
        respuesta = mock.Mock(status_code=200, text="Message queued.")
        with mock.patch.dict(os.environ, {"WHATSAPP_TELEFONO": "54 9 11 0000-0000", "CALLMEBOT_APIKEY": "123456"}), \
                mock.patch("informe.whatsapp.requests.get", return_value=respuesta) as get:
            whatsapp.enviar("hola")
        self.assertEqual(get.call_args.args[0], "https://api.callmebot.com/whatsapp.php")
        self.assertEqual(get.call_args.kwargs["params"],
                         {"phone": "+5491100000000", "text": "hola", "apikey": "123456"})

    def test_errores_no_muestran_la_clave(self):
        import os
        import requests
        from unittest import mock
        from informe import whatsapp
        entorno = {"WHATSAPP_TELEFONO": "+5491100000000", "CALLMEBOT_APIKEY": "987654"}
        caida = requests.ConnectionError("Max retries ... url: /whatsapp.php?phone=%2B5491100000000&apikey=987654")
        with mock.patch.dict(os.environ, entorno), mock.patch("informe.whatsapp.requests.get", side_effect=caida):
            with self.assertRaises(RuntimeError) as e:
                whatsapp.enviar("hola")
        self.assertNotIn("987654", str(e.exception))
        self.assertIsNone(e.exception.__cause__)
        mala = mock.Mock(status_code=400, text="<b>APIKey 987654 is invalid for +5491100000000</b>")
        with mock.patch.dict(os.environ, entorno), mock.patch("informe.whatsapp.requests.get", return_value=mala):
            with self.assertRaises(RuntimeError) as e:
                whatsapp.enviar("hola")
        self.assertIn("400", str(e.exception))
        self.assertNotIn("987654", str(e.exception))
        self.assertNotIn("5491100000000", str(e.exception))


# v15: tests del informe completo por WhatsApp.
class TestWhatsappCompleto(unittest.TestCase):
    AHORA = datetime(2026, 11, 29, 6, 40, tzinfo=timezone.utc)

    def secciones(self):
        from informe.modelo import Link
        return [
            Seccion("Clima en San Telmo, CABA", "ok", [
                Item("SMN: Alerta amarilla por tormenta (tarde).", [Link("SMN", "https://www.smn.gob.ar/")],
                     urgencia="alta"),
                Item("Lluvia débil. Mínima 18 °C, máxima 27 °C."),
            ], fuente="Open-Meteo + SMN"),
            Seccion("Cortes programados de hoy", "error", fuente="AlertasTransito", nota="Error: ReadTimeout: x"),
            Seccion("Dólar", "ok", [Item("Brecha blue / oficial: 3,4%")], fuente="DolarApi", tabla=[
                ["Tipo", "Compra", "Venta", "Var."],
                ["Blue", "$1.480,00", "$1.500,00", "+0,7%"],
            ]),
            Seccion("Nuevos discos", "ok", [Item("Los Ejemplares – «Disco de Prueba»")], fuente="Wikipedia"),
            Seccion("Datos de referencia", "ok", [Item("Datos oficiales que cambian poco.")],
                    fuente="datos.gob.ar", tabla=[["Indicador", "Valor"], ["Salario mínimo · nov 2026", "$385.000"]]),
            Seccion("Cierre rápido", "ok", [Item("Un 29/11 de 1901 pasó algo.")], fuente="Wikipedia"),
        ]

    def test_trae_todo_en_orden(self):
        from informe import whatsapp
        mensajes = whatsapp.completo(self.secciones(), self.AHORA, version="v15")
        self.assertEqual(len(mensajes), 1)
        texto = mensajes[0]
        esperado = [
            "*Informe diario* · domingo 29 de noviembre de 2026",
            "*Lo importante hoy*",
            "• Fuentes caídas: 1 (detalle al final).",
            "*1. Clima y logística urbana (CABA)*",
            "❗ SMN: Alerta amarilla por tormenta (tarde).",
            "   ↳ SMN: https://www.smn.gob.ar/",
            "• Lluvia débil. Mínima 18 °C, máxima 27 °C.",
            "_Cortes programados de hoy_ (no se pudo consultar)",
            "*2. Dólar y termómetro financiero*",
            "• Blue: Compra $1.480,00 · Venta $1.500,00 · Var. +0,7%",
            "*9. Nuevos discos*",
            "*Datos de referencia*",
            "• Salario mínimo · nov 2026: $385.000",
            "*Dato del día:* Un 29/11 de 1901 pasó algo.",
            "⚠️ *Secciones caídas hoy*",
            "• Cortes programados de hoy: la fuente no respondió.",
            "_v15_",
        ]
        posiciones = [texto.index(e) for e in esperado]
        self.assertEqual(posiciones, sorted(posiciones))
        # Sin novedades no se inventan bloques omitibles (4, 6, 7, 8).
        self.assertNotIn("*4. ", texto)

    def test_partido_y_numerado(self):
        from informe import whatsapp
        secciones = self.secciones() + [
            Seccion("Sección fuera de los bloques", "ok",
                    [Item(f"Noticia {i} " + "texto largo " * 20) for i in range(15)])]
        mensajes = whatsapp.completo(secciones, self.AHORA, maximo=800)
        self.assertGreater(len(mensajes), 3)
        for i, m in enumerate(mensajes, 1):
            self.assertTrue(m.startswith(f"({i}/{len(mensajes)})\n"))
            self.assertLessEqual(whatsapp._largo(m), 800)
        unido = "\n".join(m.split("\n", 1)[1] for m in mensajes)
        posiciones = [unido.index(f"• Noticia {i} ") for i in range(15)]
        self.assertEqual(posiciones, sorted(posiciones))

    def test_renglon_larguisimo(self):
        from informe import whatsapp
        secciones = [Seccion("Nuevos discos", "ok", [Item("ñ" * 3000)])]
        mensajes = whatsapp.completo(secciones, self.AHORA, maximo=600)
        self.assertTrue(all(whatsapp._largo(m) <= 600 for m in mensajes))
        self.assertEqual(sum(m.count("ñ") for m in mensajes), 3000)

    def test_enviar_varios_sigue_si_uno_falla(self):
        from unittest import mock
        from informe import whatsapp
        respuestas = [None, RuntimeError("CallMeBot respondió 500: x"), None]
        with mock.patch("informe.whatsapp.enviar", side_effect=respuestas) as enviar, \
                mock.patch("informe.whatsapp.time.sleep") as pausa:
            with self.assertRaises(RuntimeError) as e:
                whatsapp.enviar_varios(["a", "b", "c"])
        self.assertEqual([c.args[0] for c in enviar.call_args_list], ["a", "b", "c"])
        self.assertEqual(pausa.call_count, 2)
        self.assertIn("no salieron 1 de 3 mensajes: 2 (CallMeBot respondió 500: x)", str(e.exception))

    def test_completo_por_defecto(self):
        self.assertTrue(config.WHATSAPP_COMPLETO)


# v16: tests del informe por Telegram.
class TestTelegram(unittest.TestCase):
    AHORA = datetime(2026, 12, 2, 6, 40, tzinfo=timezone.utc)
    ENTORNO = {"TELEGRAM_TOKEN": "123456:SECRETO-del-bot", "TELEGRAM_CHAT_ID": "987654321"}

    @staticmethod
    def respuesta(codigo=200, datos=None):
        from unittest import mock
        datos = {"ok": True, "result": {}} if datos is None else datos
        return mock.Mock(status_code=codigo, json=lambda: datos, text=json.dumps(datos))

    @staticmethod
    def balanceado(texto):
        from html.parser import HTMLParser

        class Revisor(HTMLParser):
            def __init__(self):
                super().__init__()
                self.pila, self.mal = [], False

            def handle_starttag(self, tag, attrs):
                self.mal |= tag not in ("b", "i", "a")
                self.pila.append(tag)

            def handle_endtag(self, tag):
                self.mal |= not self.pila or self.pila.pop() != tag

        r = Revisor()
        r.feed(texto)
        r.close()
        return not r.mal and not r.pila

    def test_escapa_los_datos(self):
        from informe import telegram
        from informe.modelo import Link
        secciones = [Seccion("Nuevos discos", "ok", [Item("A&B – «<Disco>»", [Link("Wiki", "https://x.org/?a=1&b=2")])])]
        texto = telegram.mensajes(secciones, self.AHORA, "completo")[0]
        self.assertIn("• A&amp;B – «&lt;Disco&gt;»", texto)
        self.assertIn('↳ <a href="https://x.org/?a=1&amp;b=2">Wiki</a>', texto)
        self.assertIn("<b>9. Nuevos discos</b>", texto)
        self.assertTrue(self.balanceado(texto))

    def test_partido_respeta_tope_y_etiquetas(self):
        from informe import mensajeria
        secciones = [Seccion("Sección suelta", "ok", [Item(f"Noticia {n} " + "con <signos> & texto " * 15)
                                                       for n in range(20)])]
        mensajes = mensajeria.completo(secciones, self.AHORA, maximo=900, formato=mensajeria.TELEGRAM)
        self.assertGreater(len(mensajes), 3)
        for n, m in enumerate(mensajes, 1):
            self.assertTrue(m.startswith(f"({n}/{len(mensajes)})\n"))
            self.assertLessEqual(len(m), 900)
            self.assertTrue(self.balanceado(m))

    def test_modos(self):
        from informe import telegram
        secciones = [Seccion("Dólar", "ok", tabla=[["Tipo", "Compra", "Venta"], ["Blue", "$1", "$2"]])]
        resumen = telegram.mensajes(secciones, self.AHORA, "resumen", version="v16")
        self.assertEqual(len(resumen), 1)
        self.assertIn("<b>Dólar (venta):</b> Blue $2", resumen[0])
        self.assertTrue(resumen[0].endswith("<i>v16</i>"))
        self.assertEqual(telegram.mensajes(secciones, self.AHORA, ""), [])
        self.assertEqual(config.TELEGRAM_TEXTO, "completo")
        self.assertTrue(config.TELEGRAM_ARCHIVO)

    def test_enviar_texto(self):
        import os
        from unittest import mock
        from informe import telegram
        with mock.patch.dict(os.environ, self.ENTORNO), \
                mock.patch("informe.telegram.requests.post", return_value=self.respuesta()) as post:
            telegram.enviar_texto("<b>hola</b>")
        self.assertEqual(post.call_args.args[0], "https://api.telegram.org/bot123456:SECRETO-del-bot/sendMessage")
        self.assertEqual(post.call_args.kwargs["json"], {
            "chat_id": "987654321", "text": "<b>hola</b>", "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True}})

    def test_si_no_entiende_el_formato_manda_texto_plano(self):
        import os
        from unittest import mock
        from informe import telegram
        mal = self.respuesta(400, {"ok": False, "error_code": 400,
                                   "description": "Bad Request: can't parse entities: unexpected end tag"})
        with mock.patch.dict(os.environ, self.ENTORNO), \
                mock.patch("informe.telegram.requests.post", side_effect=[mal, self.respuesta()]) as post:
            telegram.enviar_texto('<b>A &amp; B</b>\n   ↳ <a href="https://x.org/?a=1&amp;b=2">Wiki</a>')
        segundo = post.call_args_list[1].kwargs["json"]
        self.assertNotIn("parse_mode", segundo)
        self.assertEqual(segundo["text"], "A & B\n   ↳ Wiki: https://x.org/?a=1&b=2")

    def test_espera_si_telegram_lo_pide(self):
        import os
        from unittest import mock
        from informe import telegram
        lleno = self.respuesta(429, {"ok": False, "error_code": 429, "description": "Too Many Requests",
                                     "parameters": {"retry_after": 2}})
        with mock.patch.dict(os.environ, self.ENTORNO), \
                mock.patch("informe.telegram.requests.post", side_effect=[lleno, self.respuesta()]) as post, \
                mock.patch("informe.telegram.time.sleep") as pausa:
            telegram.enviar_texto("hola")
        pausa.assert_called_once_with(2)
        self.assertEqual(post.call_count, 2)

    def test_errores_no_muestran_el_token(self):
        import os
        import requests
        from unittest import mock
        from informe import telegram
        caida = requests.ConnectionError("HTTPSConnectionPool url: /bot123456:SECRETO-del-bot/sendMessage")
        with mock.patch.dict(os.environ, self.ENTORNO), \
                mock.patch("informe.telegram.requests.post", side_effect=caida):
            with self.assertRaises(RuntimeError) as e:
                telegram.enviar_texto("hola")
        self.assertNotIn("SECRETO", str(e.exception))
        self.assertIsNone(e.exception.__cause__)
        raro = self.respuesta(401, {"ok": False, "error_code": 401,
                                    "description": "Unauthorized for 123456:SECRETO-del-bot"})
        with mock.patch.dict(os.environ, self.ENTORNO), mock.patch("informe.telegram.requests.post", return_value=raro):
            with self.assertRaises(RuntimeError) as e:
                telegram.enviar_texto("hola")
        self.assertIn("401", str(e.exception))
        self.assertNotIn("SECRETO", str(e.exception))

    def test_enviar_archivo(self):
        import os
        from unittest import mock
        from informe import telegram
        with mock.patch.dict(os.environ, self.ENTORNO), \
                mock.patch("informe.telegram.requests.post", return_value=self.respuesta()) as post:
            telegram.enviar_archivo("<html>ñ</html>", "informe-2026-12-02.html", "x" * 2000)
        self.assertTrue(post.call_args.args[0].endswith("/sendDocument"))
        self.assertEqual(post.call_args.kwargs["data"], {"chat_id": "987654321", "caption": "x" * 1024})
        self.assertEqual(post.call_args.kwargs["files"]["document"],
                         ("informe-2026-12-02.html", "<html>ñ</html>".encode("utf-8"), "text/html"))

    def test_enviar_todo_sigue_si_algo_falla(self):
        from unittest import mock
        from informe import telegram
        with mock.patch("informe.telegram.enviar_texto", side_effect=[None, RuntimeError("Telegram respondió 500: x")]) as texto, \
                mock.patch("informe.telegram.enviar_archivo") as archivo, \
                mock.patch("informe.telegram.time.sleep") as pausa:
            with self.assertRaises(RuntimeError) as e:
                telegram.enviar_todo(["a", "b"], ("<html></html>", "i.html", "leyenda"))
        self.assertEqual([c.args[0] for c in texto.call_args_list], ["a", "b"])
        archivo.assert_called_once_with("<html></html>", "i.html", "leyenda")
        self.assertEqual(pausa.call_count, 2)
        self.assertIn("no salieron 1 de 3 envíos: mensaje 2 (Telegram respondió 500: x)", str(e.exception))

    def test_ayuda_para_el_numero_de_chat(self):
        import os
        from unittest import mock
        from informe import telegram
        solo_token = {"TELEGRAM_TOKEN": "123456:SECRETO-del-bot", "TELEGRAM_CHAT_ID": ""}
        novedades = self.respuesta(datos={"ok": True, "result": [
            {"update_id": 1, "message": {"chat": {"id": 987654321, "first_name": "Ale", "type": "private"}}}]})
        with mock.patch.dict(os.environ, solo_token), \
                mock.patch("informe.telegram.requests.post", return_value=novedades) as post:
            ayuda = telegram.ayuda_chat_id()
        self.assertTrue(post.call_args.args[0].endswith("/getUpdates"))
        self.assertIn("Ale → 987654321", ayuda)
        vacio = self.respuesta(datos={"ok": True, "result": []})
        with mock.patch.dict(os.environ, solo_token), mock.patch("informe.telegram.requests.post", return_value=vacio):
            self.assertIn("Mandale un mensaje a tu bot", telegram.ayuda_chat_id())
        with mock.patch.dict(os.environ, self.ENTORNO):
            self.assertIsNone(telegram.ayuda_chat_id())
        with mock.patch.dict(os.environ, {"TELEGRAM_TOKEN": "", "TELEGRAM_CHAT_ID": ""}):
            self.assertIsNone(telegram.ayuda_chat_id())


# v17: filtro de ediciones extranjeras y categorías locales más estrictas.
# Titulares y links reales del informe del 4/12/2026, que se habían colado en las secciones locales.
class TestOrigenDeLasNoticias(unittest.TestCase):
    COLADAS = [
        ("Qué leer esta semana: de los dragones a Sarmiento, todo empieza en la naturaleza",
         "https://www.infobae.com/cultura/2026/12/04/que-leer-esta-semana-de-los-dragones-a-sarmiento/"),
        ("Honduras: Finanzas advierte que congelamiento de tarifas eléctricas representa un costo de USD 445 millones",
         "https://www.infobae.com/honduras/2026/12/04/honduras-finanzas-advierte/"),
        ("Así avanza el Aerocable de El Salvador: instalan la primera estación del transporte aéreo urbano",
         "https://www.infobae.com/el-salvador/2026/12/04/asi-avanza-el-aerocable/"),
        ("ANDEG pide gradualidad en impuesto al carbono y alerta por posible presión sobre tarifas de energía",
         "https://www.infobae.com/colombia/2026/12/04/andeg-pide-gradualidad/"),
        ("Alerta para usuarios Galaxy: Samsung corrige fallo crítico en sus módems",
         "https://www.infobae.com/tecno/2026/12/04/alerta-para-usuarios-galaxy/"),
        ("Accidente de avioneta en Loreto: seis pasajeros fueron evacuados",
         "https://www.infobae.com/peru/2026/12/04/accidente-de-avioneta-en-loreto/"),
        ("Quién es Velia Rebeca Reyes, quien asume el poder temporal en Valle de Bravo",
         "https://www.infobae.com/mexico/2026/12/04/quien-es-velia-rebeca-reyes/"),
        ("El dengue se mantiene fuera de temporada en El Salvador y eleva la alerta sanitaria",
         "https://www.infobae.com/el-salvador/2026/12/04/el-dengue-se-mantiene/"),
        ("El Senado comenzó a tratar el acuerdo comercial con EE.UU. bajo críticas de la oposición",
         "https://www.clarin.com/politica/senado-comenzo-tratar-acuerdo-comercial.html"),
    ]
    LOCALES = [
        ("Paro en la línea Sarmiento: cómo funcionan los trenes hoy", "Transporte público"),
        ("Aumenta el boleto de colectivo en el AMBA desde el lunes", "Transporte público"),
        ("Alerta amarilla por tormentas en la Ciudad de Buenos Aires", "Clima y emergencias"),
        ("Paro de residentes en hospitales porteños: atienden solo guardias", "Salud y hospitales"),
        ("Corte total en la Avenida 9 de Julio por una manifestación", "Cortes y tránsito"),
    ]

    @staticmethod
    def noticias(pares):
        return [Noticia(id=i, titulo=t, bajada="", link=l, fuente="x", fecha=None) for i, (t, l) in enumerate(pares)]

    def test_reconoce_ediciones_extranjeras(self):
        from informe.fuentes.noticias import edicion_extranjera
        self.assertTrue(edicion_extranjera("https://www.infobae.com/mexico/2026/12/04/nota/"))
        self.assertTrue(edicion_extranjera("https://infobae.com/el-salvador/2026/12/04/nota/"))
        self.assertFalse(edicion_extranjera("https://www.infobae.com/economia/2026/12/04/nota/"))
        self.assertFalse(edicion_extranjera("https://www.infobae.com/america/agencias/2026/12/04/nota/"))
        self.assertFalse(edicion_extranjera("https://www.clarin.com/mexico/nota.html"))  # solo Infobae
        self.assertFalse(edicion_extranjera(""))

    def test_leer_feed_descarta_ediciones_extranjeras(self):
        from unittest import mock
        from informe.fuentes import noticias
        rss = ("<rss><channel>"
               "<item><title>Nota de México</title><link>https://www.infobae.com/mexico/2026/12/04/a/</link></item>"
               "<item><title>Nota argentina</title><link>https://www.infobae.com/sociedad/2026/12/04/b/</link></item>"
               "</channel></rss>")
        with mock.patch("informe.fuentes.noticias.red.get_texto", return_value=rss):
            leidas = noticias.leer_feed("Infobae", "https://www.infobae.com/arc/outboundfeeds/rss/")
        self.assertEqual([n["titulo"] for n in leidas], ["Nota argentina"])

    def test_las_coladas_del_4_12_ya_no_entran(self):
        from informe.fuentes import noticias
        coladas = [n for n in self.noticias(self.COLADAS) if not noticias.edicion_extranjera(n.link)]
        por_categoria = noticias.clasificar(coladas)
        self.assertEqual({c: [n.titulo for n in ns] for c, ns in por_categoria.items() if ns}, {})

    def test_las_noticias_locales_siguen_entrando(self):
        from informe.fuentes import noticias
        pares = [(t, f"https://www.infobae.com/sociedad/2026/12/04/{i}/") for i, (t, _) in enumerate(self.LOCALES)]
        por_categoria = noticias.clasificar(self.noticias(pares))
        for titulo, categoria in self.LOCALES:
            self.assertIn(titulo, [n.titulo for n in por_categoria[categoria]], categoria)

    def test_cartel_explica_el_429(self):
        from informe import render
        self.assertEqual(render.motivo("Error: HTTPError 429: 429 Client Error: Too Many Requests for url"),
                         "la fuente frenó las consultas (demasiados pedidos seguidos)")
