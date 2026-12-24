# Traspaso (24 dic 2026): Canadá, Reino Unido, planificador de puentes y About en thecalendartoday.com (rama adsense-refuerzo)

- Textos de las 14 páginas de Canadá y las 3 del Reino Unido en `data/cuentas/en/contenido-lugares.json` (`"anio"`: solo si la página incluye ese año). `comparar_pago` es la tabla de pago de /statutory-holidays/.
- /long-weekends/ (`generar_puentes`): elige lugar y días de permiso, y calcula el mejor reparto. `puentes_candidatos`/`puentes_plan` están repetidos en `PUENTES_JS`: si se cambia uno, cambiar el otro.
- Pasa al año siguiente en octubre solo si hay al menos 60 calendarios con datos: faltan las listas de 2028 en estados-us.json.
- About: firma "Calendars team" (nombre dado por Vanegas). How we verify dates lleva un registro de correcciones: añadir una fila cuando se corrija un dato publicado.
- `FED_ORDEN` en cuentas.py: días que el Presidente da libres por orden ejecutiva. Revisar cada diciembre el Federal Register (PR 21).

# Traspaso (24 dic 2026): texto propio en las 50 páginas de estados de thecalendartoday.com (rama estados-tct)

- Textos en `data/cuentas/en/contenido-estados.json` (clave: slug; una sección con `"anio"` solo sale ese año). `estados-us.json` guarda fechas y reglas.
- `lista_estado()`, `VECINOS_US` y `vecinos_html()` en `scripts/cuentas.py`: tabla con los estados fronterizos en lugar de la lista de 49 enlaces.
- Correcciones: Farmworkers Day en California (AB 2156, 26 mar 2026), 31 dic 2027 en Florida, Ohio e Illinois, nombre doble de octubre en Montana.
- Prueba nueva: ningún par de estados supera 0,4 de similitud (antes, hasta 0,66).
- Publicado el 24 dic (PR 20). Pendiente antes de nov 2027: añadir las listas de 2028 y revisar las secciones con `"anio": 2027`. Confirmar los calendarios oficiales de 2027 de Illinois y Tennessee.

# Traspaso (24 dic 2026): textos propios en thecalendartoday.com tras el rechazo de AdSense (PR 19, publicado el 24 dic)

- Motivo: AdSense rechazó TCT el 23 dic por "Contenido de bajo valor". Las 31 páginas de fechas pasan de una mediana de 101 a 331 palabras propias.
- Textos en data/cuentas/en/contenido.json: "eventos" (clave = id, o slug/país si hay página por país) y "portadas" (portada, uk-bank-holidays). Cada uno con secciones, faq y fuentes abiertas al escribirlo. Los pinta secciones_html() de cuentas.py, solo en inglés: la salida en español es idéntica byte a byte (comparado).
- Con texto propio se quitan las preguntas repetidas "What day is" y "How is the date worked out" (Pascua conserva la primera: la usa llms.txt).
- /us-state-holidays/: comparación de los 50 estados calculada con estados-us.json (_estados_comparados_html).
- Father's Day: /fathers-day/us/ y /uk/ redirigen a /fathers-day/ (FUSIONADAS_EN). Los contadores ya insertados con los nombres antiguos siguen funcionando (alias en datos.json).
- /embed/ con noindex y fuera del sitemap; la página sigue.
- Revisar en 2027: Super Bowl (después del 14 feb), Thanksgiving y Black Friday (horarios de tiendas de 2026), portada del Reino Unido (ejemplo de Navidad 2027).
- Aviso previo a esta rama: estados-us.json no llega a 2028 en los estados con lista fija; el build del inglés falla con fecha 26 nov 2027. Añadir 2028 antes de noviembre de 2027.
- Esta rama solo lleva la parte en inglés de seo-tras-adsense (títulos, enlaces internos, IndexNow con las URL del día). Lo de calendariohoy (prueba del "(PDF)", títulos), fechas.py v2 y el BOE siguen en seo-tras-adsense, sin publicar: comprobado que la salida en español es idéntica a la de main.
- Pendiente: decidir si About dice quién hace el sitio; segunda tanda, los 40 estados.

# Traspaso (23 dic 2026): archivos para buscadores e IA (GEO)

- scripts/geo.py escribe al final del build llms.txt, robots.txt (permite a todos y nombra a los rastreadores de IA y a Mediapartners-Google) y un JSON-LD Organization + WebSite en la portada. Sirve a los dos sitios: lo llaman scripts/sitio.py y sitio_propio_en() de scripts/cuentas.py.
- Se hizo con los dos sitios en revisión de AdSense: no cambia el texto visible, el diseño, las URL ni los scripts de AdSense. Comprobado comparando el build completo antes y después: solo cambian index.html (head), robots.txt y llms.txt.
- Los datos y títulos de llms.txt se leen de las páginas generadas. Para añadir un dato: SITIOS[...]["datos"] (página y comienzo de la pregunta). Pruebas en tests/test_geo.py.
- FAQPage, Dataset y WebApplication ya existían en las páginas. Sin sameAs a propósito.
- Bloques de respuesta citables en estos dos sitios: no se han tocado; esperar a que responda AdSense.
# Traspaso (23 dic 2026): la rama seo-tras-adsense, al día con main y con 3 arreglos más (SIN publicar)

- Rebase sobre main del 23 dic (que ya trae los 50 estados y los títulos nuevos de primavera, verano, Super Bowl y cambio de hora, publicados el 22 dic). Para no reiniciar su medición, la rama conserva esos títulos y solo añade contenido a primavera (hora por zona) y Super Bowl (playoffs). Las descripciones de primavera y verano se dejan en lo que ya se veía (recortar_meta las cortaba a la primera frase). Navidad: solo título 2027 (rota tras el 25 dic).
- lastmod (scripts/fechas.py, VERSION 2): la huella ya no cuenta la tira "Upcoming countdowns"/"Coming up", ni singular/plural ("1 day"/"2 days", "tomorrow"), ni "There are N Sundays", ni "Is <fecha> a holiday?". La fecha de hoy escrita a mano solo se quita tras "counting from", "days from", "checked on" (minúscula, GOV.UK), "Today,", "contando desde"... Simulado con los builds reales de TCT del 19 al 23 dic: páginas que cambiaban de fecha sin cambio real, 37/55/58 al día -> 3/6/7 (calculadora, ¿hoy es festivo?, luna llena y pagos que pasan al siguiente). Las huellas viejas (sin "v") se comparan con huella_v1 para que el paso a la v2 no ponga la fecha de hoy a todo el sitio.
- IndexNow: TCT avisa solo de las URL con lastmod de hoy (sitio_propio_en); calendariohoy usa `indexnow.py --avisar --hoy` (lastmod del sitemap) en vez de git diff, que marcaba casi todo cada día.
- Prueba del BOE: boe_festivos.py ya no falla si solo cambian mayúsculas en algún nombre (BOE dic 2026: "Aid al Adha", "Día de la Rioja", "instituciones de Cantabria"); conserva los nombres publicados. Hasta que esto llegue a main, la prueba de los lunes seguirá fallando (no afecta a las webs).

# Traspaso (20 dic 2026): cambios SEO preparados para después de AdSense (rama seo-tras-adsense, SIN publicar)

calendariohoy y TCT están en revisión de AdSense desde el 19 dic: esta rama no se sube ni se fusiona hasta que AdSense apruebe y Juanda dé el sí. Base: diagnóstico del 19 dic (https://claude.ai/artifact/QqcLzDCqNyeRMHmqwDeeLR).
- Títulos y descripciones propios (10 URL). TCT: eventos.json -> "seo" de first-day-of-spring, super-bowl y christmas (2026 y 2027); estados-us.json -> "seo" de north-carolina, illinois y california (generar_estados lo lee); título y descripción de /days-until-calculator/ en generar_calculadora. calendariohoy: TITULOS_SEO en generar.py (Castilla y León, Madrid, Andalucía). Cada promesa se comprobó contra la página; donde faltaba se añadió contenido (equinoccio en las 7 zonas de EE. UU.; rondas de playoffs de la NFL con fuente) o se quitó del snippet (hora de kickoff sin anunciar, "locales de las capitales", "school days").
- Enlaces internos: PAGINAS_EXTRA_EN / ENLACES_EXTRA_EN en cuentas.py añaden a "Related dates" el cambio de hora, Ramadán, luna llena, calculadora y "Is today a holiday?" desde eventos con relación real. Enlaces del cuerpo: DST 1 -> 8, Ramadán 1 -> 4, calculadora 2 -> 12, luna llena 2 -> 8. calendariohoy: la tarjeta de días laborables de las 125 páginas laborales enlaza a /calculadora-dias-habiles/ (0 -> 126) y /hoy-es-festivo/ (1 -> 127).
- Prueba del "(PDF)": data/es/experimento-pdf-2027.json. 61 URL sin "(PDF)" (8 comunidades + 53 municipios), 61 de control con "(PDF)", 3 fuera (títulos nuevos). Afecta también al h1 (sale del mismo titulo()). Al publicar, poner la fecha en "publicado" y medir los dos grupos 7 y 28 días.
- Corregido: la nota de provincias decía "concellos" también en Andalucía; ahora solo en Galicia.
- Fuente de Super Bowl: el enlace de NFL Football Operations es edge-operations.nfl.com (operations.nfl.com no se pudo abrir desde aquí); cambiarlo si la canónica responde. Kickoff y halftime: añadir cuando la NFL los anuncie.

# Traspaso (15 dic 2026): calendarios imprimibles en thecalendartoday.com (Google Imágenes)

- Motivo: en GSC (tipo Imagen, 28 días) calendariohoy sacó 74 clics y 10,1 mil impresiones, todo en páginas laborales con PNG+PDF; TCT tenía 0 imágenes y 0 impresiones en Imágenes.
- scripts/imprimible_en.py dibuja una hoja carta (1275x1650, PNG + PDF) por página-lista: 10 estados, federales EE. UU., 14 de Canadá (13 + federal), 3 naciones del Reino Unido y luna llena (29). Estilo por familia (us/ca/uk/luna) con los colores de cada TEMA_*; el Reino Unido empieza la semana en lunes.
- Año de la hoja: anio_imprimible() = el siguiente desde octubre. Luna: y_tabla. Los archivos van en la carpeta de cada página (/us-state-holidays/ohio/ohio-state-holidays-2027-calendar.png).
- Cada página: figura con img (alt con el número de días), enlace al PDF, og:image, primaryImageOfPage ImageObject en el WebPage y image:image en el sitemap (IMP.IMAGENES).
- Salida determinista (PDF con fechas fijas): test_hojas_imprimibles construye dos veces y compara bytes. El build en inglés tarda ~17 s.
- Medir: GSC de TCT, tipo de búsqueda Imagen, a partir de 2-3 semanas tras publicar.

# Traspaso (14 dic 2026, noche): Reyes 2027 cuenta como festivo común

- El BOE-A-2026-21254 marca el 6 de enero con ** (fiesta nacional que ninguna comunidad sustituyó) en las 19 columnas. La página de España solo contaba las fiestas con * y decía "8 festivos"; ahora son 9 y 254 laborables. Regla en `es_comun()` de scripts/generar.py: festivo en las 19 regiones con * o **. Pruebas en tests/test_generar.py (TestFestivosComunes).
- Cambian al publicar: portada (cifra, meta description, FAQ, laborables, meses), PNG/PDF de España y la tarjeta "Toda España" de las 19 páginas de comunidad. Publicar con publicar-sitio.yml y cantidad 0.
- Kit de Pinterest de calendariohoy en los archivos del proyecto (/pinterest/).

# Traspaso (14 dic 2026): verificación de Pinterest

- thecalendartoday.com lleva `<meta name="p:domain_verify" content="0340618c513fd910e8429e32921cc6ff"/>` en el `<head>` de todas sus páginas (PINTEREST_META en scripts/cuentas.py, solo con --idioma en; PR 12). Desde el PR 13 también calendariohoy.com (PINTEREST_META en scripts/sitio.py, páginas y redirecciones; cuentas.py ya la pone en ambos idiomas). Si Pinterest cambia el código, se editan esas dos constantes.

# Traspaso (13 dic 2026): Ramadán y Eid 2027

- Nueva página thecalendartoday.com/ramadan/ (generar_ramadan en scripts/cuentas.py, PR 10). Datos en el dict RAMADAN: Ramadán 8 feb 2027, Eid 9 mar (10 mar si no se ve la luna). Previsión del Centro Internacional de Astronomía de los EAU (Khaleej Times) + conjunciones USNO de data/luna/usno-fases-2027.txt.
- Pendiente: actualizar RAMADAN cuando se anuncie la fecha oficial (tarde del 7 feb y del 8 mar 2027) y añadir 2028 antes de dic 2027.

# Traspaso (12 dic 2026, noche): preparación para el core update de diciembre

Chat "Blindar las webs ante el core update" (rama blindaje-core-update).
- Fecha real de modificación: scripts/fechas.py. lastmod del sitemap, dateModified y "Página actualizada el" ya no cambian en cada build; solo cuando cambia el contenido (huella del HTML sin cuentas de días ni la fecha del día). Huellas en docs/huellas-paginas.json (ambos repos). Medido en TCT con 3 días simulados: 62-64 de 83 páginas conservan la fecha; cambian a diario las que responden "¿hoy es festivo?", luna de hoy y pagas próximas (cambio real).
- Calendario lunar: los meses ya pasados del año en curso llevan noindex, follow y salen del sitemap (similitud 0,80 con el mismo mes del año siguiente).
- Acerca y Metodología de calendariohoy reescritas: quitaban/afirmaban calendarios escolares que no están publicados; ahora citan los 5 boletines de 2027 con número y fecha.
- Auditoría de similitud (5-gramas, Jaccard con la vecina más parecida): municipales 0,59 de mediana (125 páginas: 19 comunidades + 106 municipios, tras el recorte #55); lunares mensuales 0,80; cuentas regresivas por país con la misma fecha 0,78-0,85 (Día del Hombre, Día del Padre, estaciones). TCT: máximo 0,63, sin grupos problemáticos.
- Pendiente: diferenciar o fusionar las cuentas regresivas por país con la misma fecha; las 6 URL de TCT "rastreada, sin indexar" (lista del usuario); páginas de TCT más cortas (fathers-day 254 palabras, halloween 270, mothers-day 283, valentines-day 300).

# Traspaso (12 dic 2026)

Fuente de verdad: la hoja TODO (https://claude.ai/artifact/2wGonX21dAtQw4JALefZVh) y el Plan de acción del portafolio
(https://claude.ai/artifact/FGJwm4t8dfDDK7jmc7vyJ4, sección "Ajuste del 12 dic 2026: orden por fechas").
Antes de proponer algo, cruzarlo con la hoja: si ya existe, citar su número.

## Hecho el 12 dic
- Estadísticas al 10-dic en la pestaña Estadísticas. calendariohoy: 1.154 / 2.242 / 1.655 impresiones (8 al 10-dic), 14 clics, posición ~9. TCT: ~1.500 diarias, posición ~23.
- Spam update de Google (desde el 8-dic): sin efecto. La core update de diciembre aún no empieza.
- Recorte municipal (#55): página propia solo para municipios grandes (Andalucía 35, Galicia 28, Canarias 31, Murcia 19; listas `con_pagina` en data/es/locales-2027-*.json). 260 URLs antiguas redirigen (out/retirados.json + scripts/sitio.py). Cola: 140 URLs.
- Arreglos de CSS: buscador de municipios ([hidden] anulado por display:flex) y números invisibles de .ch-num.
- AdSense calendariohoy: revisión pedida por Juanda tras el recorte (rechazo del 10-dic era "El sitio no funciona", técnico).
- Calculadora de días hábiles (#57): /calculadora-dias-habiles/, generar_habiles_es en scripts/cuentas.py.
- Hubs de calculadoras (#58): investigados y descartados por criterios.
- Indexación pedida hoy: calculadora, provincias de Ourense, Pontevedra y A Coruña. Lugo quedó a medias: revisar antes de pedirla.

## Luna llena en inglés (12 dic, chat "Mejorar CTR y escalar páginas en inglés")
- Nueva página thecalendartoday.com/full-moon-calendar/: próxima luna llena con cuenta atrás, las lunas llenas del año con nombre y hora ET/CT/MT/PT/UK, fases del año y .ics. Datos: data/luna/usno-fases-AAAA.txt (los mismos de México). Función generar_luna_en en scripts/cuentas.py; pruebas en tests/test_cuentas.py.
- Una sola página a propósito (sin páginas por mes) para no parecer contenido escalado. Falta: superlunas (requiere distancia Tierra-Luna, no calculada).
- Plan de CTR y escalado: https://claude.ai/artifact/4VoH5zJtVwpRBrWdUY7MjK

## Siguiente (por fechas)
- 14 a 20 dic: #46 títulos (first day of spring, Super Bowl), #60 fechas de pago restantes, #59 verificar fuentes de lagos (en el chat "Lagos" de Dani Proyects).
- Lunes 14: decidir #52 (50 estados), #22 (Australia), #54 (ideas de uso diario); revisar boletines de Madrid, Cataluña y Valencia (#38).
- 21 dic a 3 ene: #23 half term del Reino Unido; #10 AdSense de TCT; #18 estadísticas.

## Organización
- Trabajo de calendarios: chat "Calendarios" de Dani Proyects. Ideas nuevas: chat "Ideas y nichos". Lagos: chat "Lagos".
- Indexación diaria: lista en indexar.txt (240 líneas); ~10 URLs al día entre las dos webs.

---

# Traspaso (19 nov 2026, segunda sesión)

Todo el estado, la instalación y el plan de medición están en README.md.

## Pendiente de mí (siguiente sesión)
- Volúmenes (Ahrefs gratis) y Google Trends a 5 años de las frases principales.
- Fuentes de fiestas locales: empezar por Madrid (BOCM) y Murcia (BORM, ya publicado el 27-07-2026).
- Sección 2 (calendario escolar 2027-2028) y sección 3 (calendarios por país).

## Pendiente de ti
- Pasos 1 a 7 de "Instalación" del README.

## Prompt para el chat nuevo
> Sigo el proyecto Calendario Hoy. Adjunto README.md y TRASPASO.md. Resultado de "Prueba de fuente (BOE)": [pega el log]. Primera URL publicada: [enlace]. Continúa con lo pendiente de ti.


## Retomar el 20-11-2026

Hecho el 19-11: Search Console verificado (prefijo davarooo.github.io/calendarios/, sitemap enviado), 44 municipios de Murcia + listado publicado y cotejado contra el BORM.

Pendiente, en este orden:
1. Search Console: pedir indexación de la portada (el 19-11 la cuota diaria estaba agotada).
2. Bing Webmaster: necesita que Juanda apruebe el permiso de importar desde Google.
3. Calendario escolar 2026-2027 (no publicado todavía):
   - Datos verificados contra boletín: data/es/escolar/madrid.json (BOCM 4-6-2026), data/es/escolar/cataluna.json (DOGC 9653).
   - data/es/festivos-2026.json: tabla BOE-A-2025-21667, para los festivos de sept-dic 2026 de cada comunidad.
   - Fuentes localizadas sin leer: C. Valenciana (Resolución 15-6-2026, DOGV 10387, CVE DOGV-C-2026-20810); Murcia (Resolución 8-6-2026, BORM 11-6, modificada 12-7-2026; calendario por municipio en anexo).
   - Andalucía: un calendario por provincia (8 resoluciones de delegación territorial).
   - Falta: plantilla de página escolar y las otras 13 comunidades.
   - Método de lectura de PDF oficiales: pdf.js en una pestaña del propio dominio del boletín y lectura del texto con get_page_text.


## Avance del 20-11-2026

- Canarias: 85 páginas municipales + listado (BOC n.º 168, 21-08-2026). Fiesta insular por isla; Firgas, La Guancha y Tinajo tienen 13 festivos (fiesta local el 16 de agosto, que ya es común). Agrupados por tener el mismo calendario: Arucas→Las Palmas, Moya→Santa Brígida, Arafo→La Victoria.
- Galicia: 203 páginas de concello + 4 listados por provincia (DOG n.º 204, 26-10-2026). 110 concellos con las mismas fechas que otro enlazan a la página del más poblado del grupo. Cangas: fiesta local el 19 de marzo, que ya es San José.
- Verificado en vivo: Canarias 85/85 y Galicia 313/313 concellos contra el boletín, 0 errores.
- Imágenes: docs/img/huellas.json evita redibujarlas si no cambian sus datos (antes se subían cientos al día).
- Search Console: portada y Madrid indexadas el 20-11. La Pizarra del Campo: Google tiene la versión http antigua ("No hay nada aquí"); pedir indexación de https://pizarradelcampo.blogspot.com/ en cuanto haya cuota.

Siguiente: comunidades con fiestas locales 2027 ya publicadas (revisar Euskadi por territorio, Baleares, Castilla y León por provincia, Extremadura, Navarra, Aragón, Asturias, Cantabria, La Rioja, C. Valenciana, Andalucía, Madrid en diciembre). Ojo con el tamaño del repo: cada página suma unos 300 KB entre PNG y PDF.


## Beneficios en thecalendartoday.com (9-12-2026, chat "Beneficios")

- Nuevas páginas: /aish-payment-dates/, /odsp-payment-dates/, /ontario-works-payment-dates/, /military-pay-dates/, /va-payment-dates/.
- Datos: data/cuentas/en/beneficios.json; generador: generar_beneficios() en scripts/cuentas.py. Enlazadas desde la portada, About, How we verify dates, la página de Canadá y la del Seguro Social.
- Oficiales: ODSP y Ontario Works 2027 (ontario.ca, actualizado 18-11-2026), DFAS retirados y anuitantes 2027 (actualizado 16-09-2026), AISH hasta el pago de enero 2027 (alberta.ca).
- Calculadas con la regla oficial y marcadas como "expected" (cursiva y asterisco): AISH febrero-diciembre 2027 (4 días hábiles antes del 1; incluye 30-sep y Lunes de Pascua como no hábiles) y servicio activo 2027 (DFAS aún no publica su tabla). VA sale de 38 U.S.C. 5120(e) y coincide con DFAS retirados.
- Pruebas: tests/test_cuentas.py comprueba que las reglas reproducen las tablas oficiales 2026 de Alberta y DFAS.

Pendiente:
1. Cuando Alberta publique su tabla 2027 y DFAS su "2027 Active Duty Paydays", cambiar las celdas {"f":..., "est": true} por la fecha oficial (y revisar si el 29-mar-2027, Lunes de Pascua, cuenta como hábil: el pago de abril sería el 25 y no el 24).
2. ODSP diciembre 2027 está "TBC" en ontario.ca: añadirlo cuando salga.
3. Posible error ajeno a esta tarea: la página del Seguro Social usa festivos federales observados; el SSI de enero 2028 (1-ene sábado) saldría el 30-dic-2027 en vez del 31. Revisar con la tabla SSA 2028 cuando se publique.

## Calendario lunar (9-12-2026)

- Nuevo: `scripts/luna.py` (páginas) y `scripts/luna_astro.py` (cálculo, Meeus cap. 48 y 49). El workflow "Publicar sitio" lo ejecuta antes de `sitio.py`; `sitio.py` añade sus URLs al sitemap (docs/calendario-lunar/urls.json), no borra sus carpetas y pone "Calendario lunar" en el menú.
- 27 páginas para México: /calendario-lunar/ (fase de hoy, se actualiza en el navegador), /calendario-lunar-AAAA/ (año en curso y siguiente) y /calendario-lunar-AAAA/<mes>/. Horas en zona centro, con selector de zonas (Centro, Sureste, Pacífico, Noroeste, UTC).
- Datos: instantes de fase del USNO en data/luna/usno-fases-AAAA.txt; iluminación diaria por cálculo, contrastada con data/luna/usno-iluminacion-2027.txt. tests/test_luna.py: 98/98 fases a menos de 60 s del USNO y 365/365 días de iluminación a menos de 0,01.
- Pendiente: antes del 1-12-2027 guardar la tabla del USNO de 2028 (https://aa.usno.navy.mil/api/moon/phases/year?year=2028) como data/luna/usno-fases-2028.txt; si falta, las páginas usan el cálculo y lo dicen. El host del USNO está bloqueado en la red de Claude; se lee con el navegador.
- Ideas sin hacer: eclipses (NASA), superlunas, enlace desde las páginas de cuentas regresivas.

## Montos en beneficios (12-12-2026)
- VA: tabla de compensación 10-100% (solo y con cónyuge) de va.gov, vigente desde el 1-dic-2026. Revisar cada diciembre.
- ODSP ($1,436) y Ontario Works ($733): máximo para una persona sola, de ontario.ca. ODSP se ajusta cada julio.
- Sin montos todavía: AISH/ADAP (la tabla oficial está en un PDF de manuals.alberta.ca que no se pudo leer) y sueldo militar 2027 (DFAS aún no publica la tabla de enero 2027).

## 16 dic 2026: días iguales para fechas iguales
- Las listas que mezclan países (portada, "Upcoming countdowns", "Date by country", relacionadas) cuentan los días desde el mismo hoy: la zona del sitio (America/New_York en inglés, America/Bogota en español). Antes cada fila usaba la zona de su país y, de madrugada en UTC, Pancake Day (Reino Unido) mostraba un día menos que Mardi Gras (EE. UU.) aunque ambos son el 9 feb 2027. La página propia de cada país sigue contando en su zona.
- Todas las funciones toman el hoy de `_hoy(args, zona)`. Opción nueva `--ahora 2026-12-16T02:00:00+00:00` para probar zonas; prueba `test_misma_fecha_mismos_dias_aunque_cambie_la_zona`.

