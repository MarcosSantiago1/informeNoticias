"""Configuración del informe. Todo lo que quieras ajustar sin tocar el código está acá."""

ZONA_HORARIA = "America/Argentina/Buenos_Aires"

# Ubicación para el pronóstico (San Telmo, CABA). Cambiala si querés otro punto.
LATITUD = -34.621
LONGITUD = -58.372
NOMBRE_LUGAR = "San Telmo, CABA"

# Códigos del SMN para las alertas: localidad 4864 = Ciudad Autónoma de Buenos Aires
# (su área de alertas es la 762). Si cambiás de ciudad, buscá los códigos en smn.gob.ar.
SMN_LOCALIDAD = 4864
SMN_AREA = 762

# Modelo de Gemini para los resúmenes. Si Google lo da de baja, cambiá este nombre
# (o definí la variable de entorno GEMINI_MODEL) por el Flash-Lite vigente.
MODELO_GEMINI = "gemini-3.1-flash-lite"
PAUSA_ENTRE_LLAMADAS = 6  # segundos, para no pasarse del límite por minuto del plan gratuito

# Feeds RSS. Los de Clarín están verificados; los comentados son candidatos
# que tenés que confirmar abriendo la URL en el navegador antes de activarlos.
# Versión del proyecto: se muestra al pie del informe y en el nombre del zip.
VERSION = "v17"  # v17: noticias sin ediciones extranjeras y filtros locales más estrictos

# v15: True = el informe entero por WhatsApp, en varios mensajes; False = solo un resumen corto.
WHATSAPP_COMPLETO = True

# v16: Telegram (se activa con los secretos TELEGRAM_TOKEN y TELEGRAM_CHAT_ID).
# Texto: "completo" (todo el informe en varios mensajes), "resumen" (un mensaje corto) o "" (sin texto).
TELEGRAM_TEXTO = "completo"
TELEGRAM_ARCHIVO = True  # además, el informe en HTML como archivo, para verlo con el diseño del mail

FEEDS = {
    "Clarín (último momento)": "https://www.clarin.com/rss/lo-ultimo/",
    "Clarín (política)": "https://www.clarin.com/rss/politica/",
    "Clarín (economía)": "https://www.clarin.com/rss/economia/",
    "Infobae": "https://www.infobae.com/arc/outboundfeeds/rss/",  # verificado en nov. 2026
    # Notas de AlertasTransito (cortes, obras, transporte): feed de Blogger, redirige a FeedBurner.
    "AlertasTransito": "https://www.alertastransito.com/feeds/posts/default?alt=rss",
    # "La Nación": "https://www.lanacion.com.ar/arc/outboundfeeds/rss/?outputType=xml",  # en nov. 2026 venía con 2 días de atraso
    # "Página/12": "https://www.pagina12.com.ar/rss/portada",
}

# Noticias de clima global y ambiente (sección "Clima global y ambiente").
# Verificados en noviembre de 2026. The Guardian bloquea lectores automáticos: no lo agregues.
FEEDS_AMBIENTE = {
    "ONU Noticias (cambio climático)": "https://news.un.org/feed/subscribe/es/news/topic/climate-change/feed/rss.xml",
    "Mongabay Latam": "https://es.mongabay.com/feed/",
    "Inside Climate News": "https://insideclimatenews.org/feed/",
    "Carbon Brief": "https://www.carbonbrief.org/feed/",
}

# Salud pública internacional (además de los partes de brotes de la OMS, que van por API).
FEEDS_SALUD = {
    "OPS": "https://www.paho.org/es/rss.xml",
}
HORAS_VENTANA_SALUD = 36  # los partes de brotes salen pocas veces por semana

# Congreso: las agendas oficiales bloquean lectores automáticos; se usan medios parlamentarios.
FEEDS_CONGRESO = {
    "Parlamentario.com": "https://www.parlamentario.com/feed/",
    "Infobae (política)": "https://www.infobae.com/arc/outboundfeeds/rss/category/politica/",
}

# Economía: cierres de mercado, aumentos y vencimientos (verificados en nov. 2026).
# Ámbito no se usa: su RSS venía con un mes de atraso.
FEEDS_ECONOMIA = {
    "Infobae (economía)": "https://www.infobae.com/arc/outboundfeeds/rss/category/economia/",
    "Clarín (economía)": "https://www.clarin.com/rss/economia/",
}

# Tecnología e IA (The Verge y Ars Technica bloquean lectores automáticos).
# Pulso agro (sección 3). Bichos de Campo verificado en nov. 2026. La Bolsa de Comercio de Rosario
# y la Bolsa de Cereales no tienen un RSS legible.
FEEDS_AGRO = {
    "Bichos de Campo": "https://bichosdecampo.com/feed/",
}

FEEDS_TECNOLOGIA = {
    "TechCrunch (IA)": "https://techcrunch.com/category/artificial-intelligence/feed/",
    "The Record (ciberseguridad)": "https://therecord.media/feed/",
    "Infobae (tecno)": "https://www.infobae.com/arc/outboundfeeds/rss/category/tecno/",
}

# Geopolítica (France 24, El País y DW no se pudieron verificar).
FEEDS_GEOPOLITICA = {
    "BBC Mundo": "https://feeds.bbci.co.uk/mundo/rss.xml",
    "ONU Noticias": "https://news.un.org/feed/subscribe/es/news/all/rss.xml",
    "Infobae": "https://www.infobae.com/arc/outboundfeeds/rss/",
}

# v17: ediciones de otros países de medios argentinos. Infobae mezcla en su RSS general (y en el de
# política o economía) notas de sus ediciones de México, Colombia, Perú, Centroamérica, etc.; se
# reconocen por la primera carpeta de la dirección (infobae.com/mexico/...) y se descartan en todas
# las secciones. Las noticias internacionales de Infobae (infobae.com/america/...) se mantienen.
EDICIONES_EXTRANJERAS = {
    "infobae.com": [
        "mexico", "colombia", "peru", "venezuela", "chile", "uruguay", "paraguay", "bolivia", "ecuador",
        "panama", "costa-rica", "nicaragua", "honduras", "el-salvador", "guatemala",
        "republica-dominicana", "cuba", "puerto-rico", "espana", "estados-unidos",
    ],
}

# Datos de referencia (inflación, canastas, salario mínimo...): el último valor de cada uno se guarda
# acá y se repite hasta que sale uno nuevo. En GitHub Actions se conserva entre corridas con el caché.
ARCHIVO_REFERENCIA = "datos/referencia.json"

HORAS_VENTANA = 24  # solo noticias publicadas en las últimas N horas

# Categorías de noticias: palabras clave en minúsculas y sin tildes.
# Una noticia entra si su título o bajada contiene alguna.
CATEGORIAS = {
    # Solo palabras de impacto en la calle: "marcha" u "obras" solas traían noticias sociales.
    "Cortes y tránsito": [
        "corte", "cortes", "cortada", "cortado", "piquete", "desvio", "cerrad", "transito",
        "congestion", "embotellamiento", "colapso vial", "demoras en", "cierre de",
    ],
    "Transporte público": [
        "subte", "tren", "colectivo", "linea a", "linea b", "linea c", "linea d",
        "linea e", "linea h", "premetro", "emova", "sarmiento", "roca", "mitre",
        "belgrano", "san martin", "urquiza", "tarifa", "boleto", "paro de transporte",
        "paro de colectivos", "paro de trenes", "paro de subte", "uta", "la fraternidad", "metrodelegados",
    ],
    "Salud y hospitales": [
        "hospital", "guardia", "paro de medicos", "residentes", "brote", "dengue",
        "sarampion", "gripe", "anmat", "ministerio de salud", "vacuna", "epidemiolog",
    ],
    "Clima y emergencias": [
        "alerta", "tormenta", "temporal", "inundacion", "granizo", "ola de calor",
        "incendio", "evacuad", "smn", "emergencia",
    ],
}

# Además de una palabra de su categoría, la noticia tiene que cumplir su requisito.
# v17: lugares del AMBA, compartidos por varias categorías.
LUGARES_AMBA = [
    "caba", "ciudad de buenos aires", "buenos aires", "portena", "porteno", "amba", "conurbano",
    "microcentro", "gran buenos aires", "bonaerense",
]
REQUISITOS_CATEGORIA = {
    # Un lugar del AMBA o una vía.
    "Cortes y tránsito": LUGARES_AMBA + [
        "avenida", "autopista", "calle", "general paz", "panamericana", "acceso oeste",
        "acceso norte", "riccheri", "lugones", "cantilo", "dellepiane", "perito moreno",
        "9 de julio", "25 de mayo", "illia", "puente pueyrredon", "puente la noria", "obelisco",
        "plaza de mayo", "congreso", "corrientes", "rivadavia", "santa fe", "callao", "cabildo",
        "libertador", "juan b justo", "retiro", "palermo",
    ],
    # v17: un medio de transporte. "Sarmiento", "Mitre" o "tarifa" solos traían notas de cultura
    # o de tarifas de luz.
    "Transporte público": [
        "subte", "tren", "ferrocarril", "colectivo", "premetro", "boleto", "pasaje",
        "transporte publico", "emova",
    ],  # se comparan como comienzo de palabra: "tren" vale para "trenes", "pasaje" para "pasajeros"
    # v17: el AMBA o el SMN. "Alerta" o "emergencia" solas traían alertas de celulares o de otros países.
    "Clima y emergencias": LUGARES_AMBA + ["smn", "servicio meteorologico", "meteorolog"],
    # v17: una palabra de salud. "Guardia" o "residentes" solas traían notas de política.
    "Salud y hospitales": [
        "hospital", "salud", "medic", "paciente", "sanitari", "clinica", "enfermedad", "virus",
        "infeccion", "contagio", "internad", "anmat", "epidemiolog", "vacun",
    ],
}
# Noticias que se descartan aunque coincidan (falsos positivos conocidos).
EXCLUSIONES_CATEGORIA = {
    "Cortes y tránsito": [
        "corte suprema", "corte interamericana", "corte penal", "corte de luz", "cortes de luz",
        "corte de agua", "cortes de agua", "corte de pelo", "corte de carne", "cortes de carne",
        "transito intestinal", "en transito",
    ],
    # v17
    "Transporte público": ["tarifa de luz", "tarifas de luz", "tarifa electric", "tarifas electric",
                           "tarifa de gas", "tarifas de gas", "tren de vida", "tren inferior"],
    "Clima y emergencias": ["alerta sanitaria", "emergencia economica", "emergencia en discapacidad",
                            "emergencia alimentaria", "emergencia ferroviaria"],
}

# Umbral para considerar dos titulares como la misma noticia (0 a 1).
UMBRAL_DUPLICADO = 0.72

# Máximo de noticias por categoría que se mandan al modelo (controla costo y ruido).
MAX_NOTICIAS_POR_CATEGORIA = 25
