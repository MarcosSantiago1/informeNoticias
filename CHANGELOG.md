# Versiones

Cada entrega lleva un número (v#) que también aparece al pie del informe.

<!-- v17: entrada nueva -->
- **v17** (11/12/2026): afuera las notas de las ediciones de otros países de Infobae (México, Colombia, Perú, Centroamérica...) en todas las secciones. Filtros más estrictos en Transporte público, Clima y emergencias y Salud y hospitales. El cartel de caídas explica el error 429 (la fuente frenó las consultas).
<!-- v16: entrada nueva -->
- **v16** (02/12/2026): informe por Telegram con un bot propio (API oficial y gratuita): el texto completo en mensajes con negritas y links, y el HTML como archivo. El armado del texto para mensajería pasó a `informe/mensajeria.py`, compartido por WhatsApp y Telegram.
<!-- v15: entrada nueva -->
- **v15** (29/11/2026): el informe completo por WhatsApp (todas las secciones, tablas y links), partido en varios mensajes numerados. `WHATSAPP_COMPLETO = False` en config.py vuelve al resumen corto.
<!-- v14: entrada nueva -->
- **v14** (28/11/2026): resumen corto por WhatsApp con CallMeBot (opcional). El mail y el WhatsApp se mandan por separado: si falla uno, el otro sale igual.
- **v13** (28/11/2026): cartel "Secciones caídas hoy" al final, con el motivo (dirección cambiada, formato cambiado, sin respuesta, acceso bloqueado). Los lectores de páginas avisan cuando cambia el formato.
- **v12** (28/11/2026): RSS de notas de AlertasTransito en las noticias.
- **v11** (28/11/2026): "Cortes programados de hoy" desde el Pronóstico de Piquetes de AlertasTransito.
- **v10** (28/11/2026): filtro de "Cortes y tránsito" sin noticias sociales (exige corte/desvío + lugar del AMBA).
- **v9** (27/11/2026): diseño apto para celular.
- **v8** (27/11/2026): demanda eléctrica de la industria (CAMMESA, grandes usuarios).
- **v7** (25/11/2026): precios de granos de la Bolsa de Cereales.
- **v6** (25/11/2026): "Datos de referencia" (inflación, canastas, salario mínimo, jubilación, desempleo) que se repiten hasta que sale el dato nuevo.
- **v5** (25/11/2026): informe reorganizado en 9 secciones con regla Zero-Noise; Boletín Oficial, CAMMESA, MULC del BCRA, agro e industria.
- **v4** (24/11/2026): datos diarios del BCRA (API oficial).
- **v3** (24/11/2026): logística urbana, mercados, precios y vencimientos, IA y tecnología, geopolítica, efeméride.
- **v2** (24/11/2026): alertas del SMN, dólar MEP/CCL con variación, salud (OMS/OPS), Congreso.
- **v1** (24/11/2026): ONU, elecciones en el mundo, nuevos discos, clima global y ambiente.
