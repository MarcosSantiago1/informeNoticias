"""Agrupa las secciones en los 9 bloques del informe y aplica la regla "Zero-Noise".

- Bloques 1, 2, 3, 5 y 9: siempre salen. Adentro, las subsecciones sin novedades se ocultan
  (si todas quedan vacías, el bloque lo dice en una línea).
- Bloques 4, 6, 7 y 8: si ninguna subsección tiene novedades, el bloque entero se omite.
- Una subsección que no se pudo consultar ("error") siempre se muestra: no es lo mismo
  "no pasó nada" que "no sabemos".
- La efeméride va aparte, como "Dato del día" al final.
"""

from dataclasses import dataclass, field, replace

from informe.modelo import Item, Seccion

LOGISTICA = ["Cortes programados de hoy", "Cortes y tránsito", "Transporte público", "Precios y vencimientos de hoy",
             "Clima y emergencias"]
TRANSPORTE = ["Cortes programados de hoy", "Cortes y tránsito", "Transporte público"]
MAX_ITEMS = {5: 3, 6: 2, 7: 2, 8: 2}  # bloque → tope de viñetas en total
SIN_CORTES = "Transporte operando con normalidad; sin cortes críticos reportados en los medios."


@dataclass
class Bloque:
    numero: int
    titulo: str
    omitible: bool
    secciones: list[Seccion] = field(default_factory=list)
    unica: bool = False  # el bloque tiene una sola fuente: no hace falta subtítulo
    vacio: str | None = None  # línea a mostrar si todas las subsecciones quedaron ocultas


# (número, título, omitible, títulos de las secciones que lo forman, en orden)
ESQUEMA = [
    (1, "Clima y logística urbana (CABA)", False, ["@clima", *LOGISTICA]),
    (2, "Dólar y termómetro financiero", False, ["Dólar", "Pulso de mercado"]),
    (3, "Economía real, agro e informes del día", False,
     ["Boletín Oficial / Regulación", "Datos y termómetros", "Pulso agro", "Granos (Bolsa de Cereales)",
      "Industria y energía"]),
    (4, "Agenda institucional (Congreso y ONU)", True,
     ["Congreso Nacional (agenda del día)", "Naciones Unidas (agenda del día)"]),
    (5, "Mundo: elecciones y geopolítica", False, ["Elecciones en el mundo", "Geopolítica express"]),
    (6, "Clima global y medioambiente", True, ["Clima global y ambiente"]),
    (7, "Salud pública", True, ["Salud pública", "Salud y hospitales"]),
    (8, "Radar IA y tecnología", True, ["Radar de IA y tecnología"]),
    (9, "Nuevos discos", False, ["Nuevos discos"]),
]
DATO_DEL_DIA = "Cierre rápido"


def _visible(s: Seccion) -> bool:
    return s.estado == "error" or (s.estado == "ok" and bool(s.items or s.tabla))


def _recortar(secciones: list[Seccion], maximo: int | None) -> list[Seccion]:
    """Reparte el tope de viñetas de a una por subsección, por turnos, para que ninguna se coma
    todo el bloque (p. ej. 3 elecciones + 2 geopolítica, tope 3 → 2 + 1)."""
    if maximo is None:
        return secciones
    cupo, quedan = [0] * len(secciones), maximo
    while quedan > 0 and any(cupo[i] < len(s.items) for i, s in enumerate(secciones)):
        for i, s in enumerate(secciones):
            if quedan > 0 and cupo[i] < len(s.items):
                cupo[i] += 1
                quedan -= 1
    return [replace(s, items=s.items[:cupo[i]]) for i, s in enumerate(secciones)
            if cupo[i] > 0 or s.estado == "error"]


def armar(secciones: list[Seccion]) -> tuple[list[Bloque], Seccion | None, list[Seccion]]:
    """Devuelve (bloques a mostrar, sección del dato del día, secciones que no entraron en ningún bloque)."""
    por_titulo = {s.titulo: s for s in secciones}
    usadas, bloques = set(), []
    for numero, titulo, omitible, titulos in ESQUEMA:
        propias = []
        for t in titulos:
            s = (next((x for x in secciones if x.titulo.startswith("Clima en ")), None)
                 if t == "@clima" else por_titulo.get(t))
            if s is not None:
                propias.append(s)
                usadas.add(id(s))
        visibles = _recortar([s for s in propias if _visible(s)], MAX_ITEMS.get(numero))
        if omitible and not visibles:
            continue
        bloque = Bloque(numero, titulo, omitible, visibles, unica=len(titulos) == 1)
        if numero == 1:
            logistica = [s for s in propias if s.titulo in TRANSPORTE]
            if logistica and not any(_visible(s) for s in logistica):
                bloque.secciones.append(Seccion("Transporte y calle", "ok", [Item(SIN_CORTES)],
                                                fuente="RSS"))
        if not bloque.secciones:
            bloque.vacio = (propias[0].nota if len(propias) == 1 and propias[0].nota
                            else "Sin novedades en las fuentes consultadas.")
        bloques.append(bloque)
    dato = por_titulo.get(DATO_DEL_DIA)
    if dato:
        usadas.add(id(dato))
    sueltas = [s for s in secciones if id(s) not in usadas]
    return bloques, dato, sueltas
