# Informe diario de Buenos Aires

<!-- v16: también por Telegram y WhatsApp -->
Genera cada mañana un informe en HTML y lo manda por mail (y, si querés, por Telegram o WhatsApp). Tiene 9 secciones fijas, en este orden:

1. **Clima y logística urbana (CABA)**: pronóstico, alertas del SMN, cortes, transporte, precios y
   vencimientos de hoy. Si no hay problemas de transporte: "Transporte operando con normalidad".
2. **Dólar y termómetro financiero**: tabla Tipo / Compra / Venta / Var. (oficial, blue, MEP, CCL)
   y "Pulso de mercado" (riesgo país, Merval, S&P 500, última rueda del BCRA en el mercado de
   cambios, reservas y tasas).
3. **Economía real, agro e informes del día**: Boletín Oficial, datos y termómetros (INDEC,
   Fed, CAMMESA, consultoras), pulso agro e industria y energía.
4. **Agenda institucional** (Congreso y ONU).
5. **Mundo: elecciones y geopolítica** (máximo 3 viñetas, repartidas entre las dos).
6. **Clima global y medioambiente** (máximo 2).
7. **Salud pública** (máximo 2: global y local).
8. **Radar IA y tecnología** (máximo 2).
9. **Nuevos discos**.

Después de las 9 secciones va **Datos de referencia**: una tabla con inflación mensual e
interanual, canastas básicas total y alimentaria (hogar de 4 personas), salario mínimo, haber
mínimo jubilatorio y desempleo. Son datos que cambian poco: se repiten cada día hasta que sale
el nuevo, y ese día se marcan con "● nuevo". Cierra con un **Dato del día** (efeméride).

**Regla "Zero-Noise"** (`informe/bloques.py`): las secciones 1, 2, 3, 5 y 9 salen siempre; la 4,
6, 7 y 8 se omiten enteras si no tienen novedades. Dentro de cada sección, las partes vacías
también se ocultan. Lo que no se pudo consultar nunca se oculta: no es lo mismo "no pasó nada"
que "no sabemos".
Corre gratis en GitHub Actions, aunque tu compu esté apagada.

## Cómo funciona

1. **Fuentes locales** (`informe/fuentes/`): APIs gratuitas sin clave.
   - `clima.py` + `smn.py`: pronóstico de Open-Meteo y, arriba, las alertas oficiales del SMN para
     CABA (tormenta, lluvia, viento, calor extremo, avisos a muy corto plazo). Si el SMN no
     responde, el pronóstico sale igual con "dato aún no disponible".
   - `dolar.py`: cotizaciones de DolarApi y variación de la venta contra el cierre anterior
     registrado en ArgentinaDatos (la nota dice contra qué fecha).
   - `congreso.py`: las agendas oficiales de Diputados y el Senado bloquean lectores automáticos,
     así que la sección se arma con Parlamentario.com e Infobae Política. Con Gemini se queda solo
     con lo agendado para hoy; sin Gemini muestra los titulares legislativos. Siempre incluye los
     links a las agendas oficiales.
   - `mercados.py` + `bcra.py`: compra o venta de divisas del BCRA en la última rueda informada
     (variable 78, que el BCRA publica con unos días de demora: la fecha se muestra), reservas,
     dólar mayorista, tasas BADLAR y TAMAR e inflación desde la API oficial de estadísticas del
     BCRA; riesgo país de ArgentinaDatos. El cierre del Merval y del S&P 500 sale de las noticias
     económicas con Gemini, y se descarta cualquier punto con una cifra que no esté en la nota
     (no hay una fuente gratuita que permita lectores automáticos: Yahoo y Stooq lo prohíben).
     Sin Gemini dice "dato aún no disponible". La sección "Precios y vencimientos de hoy" sale de
     las mismas noticias, con la misma validación de cifras.
   - `referencia.py`: API de Series de Tiempo de datos.gob.ar (datos oficiales del INDEC y de los
     ministerios). Guarda el último valor de cada indicador en `datos/referencia.json` (en GitHub
     Actions se conserva entre corridas con el caché). Si la API no responde, muestra el último
     valor guardado y lo aclara; si nunca se consultó, dice "Dato no disponible aún".
   - `boletin.py`: normas de hoy de la primera sección del Boletín Oficial. Con Gemini elige las
     de alto impacto económico, agro o regulatorio; sin Gemini descarta designaciones y trámites y
     muestra las de organismos económicos.
   - `economia_real.py`: "Datos y termómetros" (publicaciones de hoy del INDEC, decisión de la
     Fed, pico de demanda eléctrica de ayer de CAMMESA y relevamientos de consultoras en las
     noticias), "Pulso agro" (Bichos de Campo) e "Industria y energía" (UIA, CAME, ADIMRA,
     energía y minería en las noticias económicas).
   - `granos.py`: precios del día de trigo, maíz, soja y girasol del "Flash de Cotizaciones" de la
     Bolsa de Cereales (disponible Rosario en $/t y FOB oficial en US$/t). Sus estimaciones
     agrícolas son un tablero de Power BI y no se pueden leer automáticamente.
   - `cammesa.py`: dos datos. El pico de ayer de la demanda **total** del sistema (SADI); si la
     curva viene incompleta, no se informa. Y la demanda de la **industria**: el Excel semanal
     de grandes usuarios ("Base de datos GU Semanal"), rama INDUSTRIAS, con el promedio de los
     días hábiles del mes contra el mismo mes del año anterior y contra el mes anterior (el
     mismo cálculo que hace CAMMESA en ese archivo). Se actualiza una vez por semana y es
     provisorio.
   - `alertastransito.py`: cortes programados de hoy (movilizaciones, eventos, obras) del
     "Pronóstico de Piquetes" de [AlertasTransito](https://www.alertastransito.com/p/pronostico-de-piquetes.html),
     una página que se actualiza a mano. Solo se usa el bloque cuyo encabezado nombra el día de
     hoy y se descartan los cortes de otros días. Si no publicaron el de hoy, lo dice.
   - Logística urbana: son las categorías "Cortes y tránsito" y "Transporte público" de las
     noticias, ahora con Infobae como fuente extra y palabras para obras, desvíos y paros.
2. **Fuentes internacionales** (todas gratis y sin clave, verificadas en noviembre de 2026):
   - `ambiente.py`: alertas naranjas y rojas de [GDACS](https://www.gdacs.org) (sin sequías, que
     son eventos de meses) y noticias ambientales de las últimas 24 h desde `config.FEEDS_AMBIENTE`
     (ONU Noticias, Mongabay Latam, Inside Climate News, Carbon Brief). Máximo 2 noticias.
   - `salud.py`: partes de brotes de la OMS (Disease Outbreak News) y novedades de la OPS de las
     últimas 36 h. Máximo 2 puntos.
   - `onu.py`: reuniones del día del Consejo de Seguridad y de la Asamblea General (plenario y
     comisiones principales) con su orden del día, desde la API del
     [Journal of the United Nations](https://journal.un.org). Horarios pasados a hora de Buenos Aires.
   - `elecciones.py`: elecciones nacionales de hoy y resultados de las de ayer, desde el calendario
     electoral de Wikipedia. Los resultados salen de la introducción del artículo de cada elección;
     si Gemini los resume, se descarta cualquier resumen con una cifra que no esté en Wikipedia.
   - `geopolitica.py`: hasta 2 hechos mundiales (conflictos, sanciones, acuerdos, cumbres) de
     BBC Mundo, ONU Noticias e Infobae, sin repetir lo de la ONU ni lo de elecciones.
   - `tecnologia.py`: hasta 2 novedades de IA, regulación o ciberseguridad de TechCrunch,
     The Record e Infobae Tecno.
   - `efemeride.py`: una efeméride del día de Wikipedia en español (prefiere una argentina).
   - `discos.py`: lanzamientos de hoy si es viernes; si no, los del último viernes más los de las
     últimas 48 h, desde "List of <año> albums" de Wikipedia. Muestra hasta 5, priorizando los que
     tienen artículo propio. Género y sello salen de la tabla; si no figuran, lo dice.
3. **Noticias** (`informe/fuentes/noticias.py`): lee los RSS de `config.py`, descarta lo de más
   de 24 h, filtra por palabras clave y une duplicados.
4. **Resumen** (`informe/resumen_llm.py`): si hay clave de Gemini, el modelo resume cada categoría.
   El código descarta todo punto que no cite noticias reales y pone los links desde los datos propios.
   Si no hay clave, se agota la cuota o la respuesta es inválida, la sección sale como titulares.
5. **Salida** (`informe/bloques.py`, `informe/render.py`, `plantillas/`): agrupa todo en las 9
   secciones con la regla Zero-Noise, pone arriba un resumen de lo urgente y al final el dato
   del día.

Si una fuente falla, las demás salen igual, y al final del informe aparece el cartel
**"Secciones caídas hoy"** con qué falló y por qué: la dirección cambió o ya no existe (404/410),
la página cambió de formato, la fuente bloqueó el acceso o no respondió. Los lectores de páginas
(Boletín Oficial, Bolsa de Cereales, AlertasTransito, Excel de CAMMESA) avisan "cambió de formato"
cuando la página responde pero ya no tiene la estructura esperada, en vez de mostrar "sin novedades". Ninguna sección inventa datos: si no hay nada,
sale "sin novedades" o "no se pudo consultar".

## Probarlo en tu compu (Windows)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py --demo            # datos inventados, sin internet: para ver el formato
python main.py --sin-modelo --sin-envio   # datos reales, titulares sin resumir
python -m unittest discover tests
```

El HTML queda en `salida/`. Abrilo con doble clic.

Para probar el resumen automático:

```
set GEMINI_API_KEY=tu_clave            (en cmd)
$env:GEMINI_API_KEY="tu_clave"         (en PowerShell)
python main.py --sin-envio
```

## Ponerlo a correr solo (GitHub Actions)

1. Creá un repositorio **privado** en GitHub y subí esta carpeta.
   <!-- v16: aviso sobre .github -->
   Ojo: la carpeta `.github` (que tiene la programación diaria) empieza con punto y en Mac queda
   oculta, así que al arrastrar desde la web puede no subirse. Mostrá los ocultos con
   Cmd + Shift + punto, o creá el archivo a mano con *Add file → Create new file* y el nombre
   `.github/workflows/informe.yml`.
2. Sacá una clave gratuita de Gemini en Google AI Studio.
3. Para el mail con Gmail: activá la verificación en dos pasos y creá una
   "contraseña de aplicación".
4. En el repo: *Settings → Secrets and variables → Actions → New repository secret*. Cargá:
   - `GEMINI_API_KEY`
   - `SMTP_USER` (tu Gmail)
   - `SMTP_PASS` (la contraseña de aplicación, no la de tu cuenta)
   - `MAIL_TO` (a dónde mandarlo)
   - `INFORME_CONTACTO` (opcional, recomendado: un mail o la URL del repo. Wikipedia pide que los
     programas que usan su API se identifiquen; va en el User-Agent)
5. En la pestaña *Actions*, abrí "Informe diario" y tocá *Run workflow* para probarlo.

Corre todos los días a las 6:40 (hora de Buenos Aires). Para cambiarlo, editá el `cron`
en `.github/workflows/informe.yml` (está en UTC: sumale 3 horas a la hora que quieras).
Cada corrida guarda el HTML como artefacto durante 14 días.

<!-- v16: sección nueva -->
## Recibir el informe por Telegram (opcional, recomendado)

Usa un bot tuyo con la API oficial y gratuita de Telegram (https://core.telegram.org/bots/api):
no pasa por servicios de terceros y no comparte tu número. Te llega:
- el informe en texto, completo, en varios mensajes numerados (1/4, 2/4...), con negritas y links;
- al final, el informe en HTML como archivo: lo tocás y se abre con el mismo diseño que el mail.

Para que llegue solo el resumen corto, poné `TELEGRAM_TEXTO = "resumen"` en `config.py`; para que llegue
solo el archivo, `TELEGRAM_TEXTO = ""`. Para no mandar el archivo, `TELEGRAM_ARCHIVO = False`.

1. En Telegram, buscá a **@BotFather** (el bot oficial para crear bots) y mandale `/newbot`.
   Te pide un nombre (por ejemplo "Mi informe diario") y un usuario que termine en `bot`.
   Al final te da un **token** (una clave larga con dos puntos en el medio).
2. Abrí el chat con tu bot nuevo y mandale cualquier mensaje, por ejemplo `/start`. Sin esto, el bot
   no tiene permiso para escribirte.
3. Para saber tu número de chat, abrí en el navegador
   `https://api.telegram.org/bot<TOKEN>/getUpdates` (con tu token en lugar de `<TOKEN>`) y buscá
   `"chat":{"id":` seguido de un número. Si no aparece nada, mandale otro mensaje al bot y recargá.
4. En el repo, cargá dos secretos (*Settings → Secrets and variables → Actions*):
   - `TELEGRAM_TOKEN`: el token de BotFather
   - `TELEGRAM_CHAT_ID`: el número de chat
5. Probalo con *Run workflow*.

Si cargás solo el token y corrés el informe, el registro del workflow te dice qué número de chat cargar
(sirve si le escribiste al bot en las últimas 24 horas). El token es la llave del bot: no lo
compartas. Si algún día se filtra, BotFather lo cambia con `/revoke`. Si Telegram falla, el mail y
el WhatsApp salen igual.

<!-- v14: sección nueva -->
<!-- v15: ahora llega el informe completo, no solo el resumen -->
## Recibir el informe por WhatsApp (opcional)

WhatsApp no muestra el HTML, así que el informe llega pasado a texto, con todas las secciones,
tablas y links, en varios mensajes numerados (1/4, 2/4...), porque entero no entra en uno solo.
Si preferís un solo mensaje corto (lo importante de hoy, clima, dólar y cortes), poné
`WHATSAPP_COMPLETO = False` en `config.py`. El HTML sigue llegando por mail.

Usa [CallMeBot](https://www.callmebot.com/blog/free-api-whatsapp-messages/), un servicio gratuito
de un tercero, solo para uso personal y solo texto: el resumen pasa por sus servidores y no tiene
garantía de funcionamiento.

1. Agendá el **+34 610 08 06 60** en tu celular y mandale por WhatsApp:
   `I allow callmebot to send me messages`
2. Te contesta con tu clave (apikey). Si en 2 minutos no llegó, probá de nuevo a las 24 horas.
3. En el repo, cargá dos secretos más (*Settings → Secrets and variables → Actions*):
   - `WHATSAPP_TELEFONO`: tu número con código de país, p. ej. `+5491112345678` (con el 9 después del 54)
   - `CALLMEBOT_APIKEY`: la clave que te mandó CallMeBot
4. Probalo con *Run workflow*.

Si no cargás esos secretos, no se manda nada por WhatsApp. <!-- v15: -->Si un mensaje no sale, los
demás se mandan igual y el registro del workflow dice cuál faltó. Cada corrida igual guarda el texto en
`salida/whatsapp-AAAA-MM-DD.txt` (y `python main.py --demo` genera uno de ejemplo). Si el
WhatsApp falla, el mail sale igual y el error queda en el registro del workflow.

## Agregar una fuente nueva

Creá `informe/fuentes/lo_que_sea.py` con una función `obtener()` que devuelva una `Seccion`
(ver `dolar.py` como ejemplo más simple) y sumala en `main.py` dentro de `ejecutar(...)`. Después agregá su título en la sección que
corresponda de `ESQUEMA` en `informe/bloques.py` (si no, sale al final, fuera de las 9).
Para más noticias, agregá feeds en `config.FEEDS` o categorías en `config.CATEGORIAS`.

## Cosas a tener en cuenta

<!-- v17: nota nueva -->
- Infobae mezcla en sus RSS notas de sus ediciones de otros países (México, Colombia, Perú,
  Centroamérica). Se descartan por la dirección de la nota (`infobae.com/mexico/...`); la lista de
  países está en `config.EDICIONES_EXTRANJERAS`. Si se cuela otra edición, agregala ahí.
- Desde los servidores de GitHub, tres fuentes rechazan las consultas: las alertas del SMN (401),
  AlertasTransito (429) y la Bolsa de Cereales (403). Esas partes salen en el cartel de caídas.

- La API del Journal de la ONU es la que usa su propia web, pero no está documentada: si cambia,
  la sección de la ONU sale como "no se pudo consultar". Los temas salen en inglés.
- Elecciones y discos dependen de que los editores de Wikipedia actualicen las páginas. Si a la
  mañana un resultado todavía no figura, el informe dice "resultados aún no disponibles".
  Los nombres de países y órganos salen en inglés, como en Wikipedia.
- The Guardian y Pitchfork bloquean lectores automáticos; por eso no están entre las fuentes.
- EconoJournal prohíbe lectores automáticos (robots.txt). La Bolsa de Comercio de Rosario,
  UIA, CAME y ADIMRA no tienen un RSS legible: lo suyo aparece cuando lo
  publican los medios económicos.
- La Bolsa de Cereales está detrás de Cloudflare: si bloquea a los servidores de GitHub, la tabla
  de granos sale como "no se pudo consultar".
- El HTML del Boletín Oficial no es una API: si cambian el diseño, esa parte sale como
  "no se pudo consultar".
- Las APIs del SMN y del Journal de la ONU son las que usan sus webs, sin documentación pública.
  El SMN está detrás de Cloudflare: si bloquea a los servidores de GitHub, las alertas salen como
  "dato aún no disponible" y conviene correr el informe desde tu compu.
- Para otra ciudad, cambiá `SMN_LOCALIDAD` y `SMN_AREA` en `config.py`.

- Los feeds de Infobae, La Nación y Página/12 en `config.py` están comentados: verificá que
  la URL funcione antes de activarlos.
- Los modelos y los límites del plan gratuito de Gemini cambian. Si un día falla con
  "modelo no encontrado", cambiá `MODELO_GEMINI` en `config.py`.
- En el plan gratuito, Google puede usar lo que mandás para mejorar sus modelos.
  Acá solo van titulares públicos.
- La deduplicación usa similitud de texto simple. Si se te cuelan duplicados redactados
  distinto, `informe/dedupe.py` es el lugar para pasar a embeddings.
