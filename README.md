# Calendario Hoy: calendarios laborales y escolares de España

Sitio estático en GitHub Pages construido por GitHub Actions. Los datos salen de boletines oficiales, las páginas se generan con plantillas en Python y el robot publica hasta 24 URLs nuevas al día. No hay credenciales ni servidores: todo corre en la nube con el permiso del propio repositorio.

Sitio: [calendariohoy.com](https://calendariohoy.com/) · Cuentas regresivas: [calendariohoy.com/cuenta-regresiva](https://calendariohoy.com/cuenta-regresiva/) · Edición en inglés: [thecalendartoday.com](https://thecalendartoday.com/) (festivos de Canadá en [thecalendartoday.com/statutory-holidays](https://thecalendartoday.com/statutory-holidays/))

Antes en `davarooo.github.io/calendarios/`, que ahora redirige al dominio.

## Estado (19 nov 2026)

| Paso | Estado |
|---|---|
| Fuente oficial 2027 | Ubicada y transcrita: **BOE-A-2026-21254** (BOE n.º 254, 13-10-2026). 35 fiestas, 19 territorios. Coherencia comprobada: 12 por comunidad, Canarias 11 + 1 insular. |
| Prueba de fuente desde GitHub | Lista (`prueba-fuente.yml`). Vuelve a leer el XML del BOE y falla si no coincide con lo publicado. Falta ejecutarla en tu repo. |
| Validación SERP | 7 búsquedas en tu Chrome (escritorio, gl=es). Resultados abajo. |
| Diseño | (Nov 2026) Paleta suave, igual que la sección de cuentas regresivas: fondo azul muy claro, cabecera sin barra, festivos nacionales en azul suave, autonómicos en ámbar suave y locales en verde suave, siempre con texto oscuro (contraste 6,9:1 o más). Las imágenes para imprimir usan la misma paleta (IMG_VERSION 2: el robot las redibuja todas en su próxima ejecución). Antes: concepto azulejo en cobalto. Calendario anual interactivo (consulta por defecto, planificador de vacaciones aparte), columna lateral con descarga y calculadora, mosaico de comunidades. |
| Municipios de Murcia | 44 páginas municipales + listado de los 45 municipios con buscador. Fuente: BORM n.º 171 (27-07-2026, NPE A-270726-3718), anexo b). Día de la semana de las 90 fechas comprobado (0 discrepancias); los 12 festivos regionales del BORM coinciden con el BOE. Ulea no tiene página propia porque tiene las mismas fechas que Cieza (sería un duplicado): su fila del listado enlaza a Cieza. |
| Search Console | Propiedades de dominio `sc-domain:calendariohoy.com` y `sc-domain:thecalendartoday.com` (dic 2026), también en Bing Webmaster Tools con IndexNow. Antes: propiedad `https://davarooo.github.io/calendarios/` verificada con archivo HTML (`docs/google983d5cd5e361f55e.html`, no borrar). Sitemap enviado el 19-11-2026. |
| Piloto | 20 URLs publicadas en GitHub Pages (España como portada + 19 territorios) y 5 páginas de confianza. 20/20 responden 200, 0 enlaces rotos. PageSpeed móvil (Madrid): rendimiento 100, LCP 1,4 s, CLS 0. |

## Validación SERP (19-11-2026, Chrome de escritorio, no incógnito móvil)

| Búsqueda | Top 3 | Imágenes arriba | Resumen IA |
|---|---|---|---|
| calendario laboral 2027 madrid | madrid.es, calendarios.ideal.es, comunidad.madrid | Sí | No |
| calendario laboral 2027 alcorcon | calendarios.ideal.es, calendarioslaborales.com, micalendariolaboral.com | Sí | No |
| festivos 2027 getafe | calendarios.ideal.es, viajessantamona.com, facebook.com | Sí | No |
| calendario laboral 2027 andalucia | calendarios.ideal.es, juntadeandalucia.es, csif.es | Sí | No |
| calendario escolar 2026-2027 castilla y leon | educa.jcyl.es, stecyl.net, facebook.com | Sí | No |
| puentes 2027 madrid | madrid.es, calendarios.ideal.es, comunidad.madrid | Sí | No |
| calendario 2027 mexico con dias festivos para imprimir | Sin lectura (la página no cargó a tiempo) | | |

Lectura: el rival programático es **calendarios.ideal.es** (sale en las 6). En municipios aparecen Facebook y sitios pequeños: hueco real en la cola larga. Falta medir volúmenes (Ahrefs gratis) y Trends a 5 años.

## Estructura

```
data/es/festivos-2027.json   datos oficiales (BOE) + notas Canarias y Arán
data/es/regiones.json        nombre, slug, vecinas y colores de cada comunidad
data/es/locales-2027-*.json  fiestas locales por municipio (boletín autonómico), una por comunidad
plantillas/entrada.html      plantilla de comunidad y de municipio (placeholders {var})
plantillas/locales.html      listado de fiestas locales de todos los municipios de una comunidad
scripts/boe_festivos.py      prueba de fuente: lee el XML del BOE y compara
scripts/generar.py           genera HTML, PNG, PDF, fichas de datos y queue.csv
scripts/chequeos.py          criterios de aceptación automatizables
scripts/sitio.py             arma docs/: páginas completas, sitemap, robots y 404
scripts/verificar_publicado.py  enlaces 200 + PageSpeed móvil de lo publicado
blogger/tema.xml             plantilla del sitio (sin fechas, autor ni etiquetas)
blogger/paginas/*.html       Acerca, Metodología, Privacidad, Contacto, Aviso legal
docs/                        GitHub Pages: imágenes PNG/PDF y config.json
fonts/                       Anton y Fira Sans (licencia OFL) para las imágenes
```

## Mapa de variables de la plantilla

| Variable | Origen |
|---|---|
| `{anio}` `{region}` `{total}` | ficha de la URL |
| `{respuesta}` `{subrespuesta}` | frase determinista con total, nacionales, autonómicos, locales y festivos entre semana |
| `{franja}` | colores de la comunidad (regiones.json) |
| `{img_png}` `{img_pdf}` `{img_alt}` | GitHub Pages `/docs/img/` |
| `{laborables_anio}` | lunes a viernes menos festivos entre semana |
| `{filas_festivos}` `{nota_region}` | BOE + notas (islas de Canarias, Arán) |
| `{lista_puentes}` | bloques de 3+ días libres y días puente calculados |
| `{diferencias}` | festivos distintos frente a 3 comunidades vecinas |
| `{filas_meses}` | laborables y festivos entre semana por mes |
| `{faq_html}` `{jsonld}` | 3 preguntas visibles + FAQPage + Dataset |
| `{enlaces_vecinos}` | 7 enlaces (España + 6 vecinas); el índice enlaza las 19 |
| `{fuente_url}` `{fuente_titulo}` `{fuente_boe}` | BOE |
| `{datos_js}` | fechas, nombres y tipos para la herramienta (respaldo local si config.json cae) |
| `{sitio}` `{template_version}` | config.json / generador |

Los enlaces internos salen como `@@URL:slug@@`. El publicador los cambia por la URL real; si la vecina aún no existe deja solo el texto (nunca un enlace roto) y vuelve a enlazar cuando se publica.

## SEO metadata (ejemplos)

| | Índice | Hija |
|---|---|---|
| Título | Calendario laboral 2027 en España: festivos nacionales y por comunidad | Calendario laboral 2027 Castilla-La Mancha: festivos y puentes |
| Meta descripción | Los 8 festivos nacionales comunes de 2027 y los de cada comunidad, con calendario para imprimir en PNG y PDF y calculadora de días laborables. | Castilla-La Mancha tiene 12 festivos en 2027 sin contar los locales. Calendario para imprimir, puentes y calculadora de días laborables. |
| Slug | calendario-laboral-2027-espana | calendario-laboral-2027-castilla-la-mancha |

El año va en el título desde los datos (`anio`): al generar 2028 cambia solo.

## queue.csv

`slug, titulo, meta_descripcion, tipo, seccion, anio, region, prioridad, template_version, estado (pendiente/publicado/actualizar/error), clave_duplicado, url_publicada, post_id, intentos, ultimo_error, fecha_publicacion, enlaces_pendientes`

## Cómo funciona

1. `publicar-sitio.yml` corre cada día (y a mano con "Run workflow"): pruebas, genera las páginas, pasa los chequeos y publica las siguientes URLs de `queue.csv` en `docs/`.
2. GitHub Pages despliega `docs/` sola en uno o dos minutos.
3. `prueba-fuente.yml` revisa cada lunes que el BOE siga diciendo lo mismo; si cambia, falla y avisa por correo.
4. `verificar.yml` mide enlaces y PageSpeed móvil de las URLs publicadas.

Para cambiar al dominio propio: compra `calendariohoy.com`, ponlo en Settings > Pages > Custom domain y cambia `sitio` y `assets` en `config.json`. GitHub redirige las URLs viejas.

## Pendiente de tu parte (solo cuando quieras)

- Search Console: añade la propiedad de prefijo de URL `https://davarooo.github.io/calendarios/`, verifícala con el archivo HTML que da Google (súbelo a `docs/` o pásamelo) y envía `sitemap.xml`.
- AdSense pide un dominio propio: no acepta `github.io`. Se conecta al comprar el dominio.

## Plan de medición (cada lunes)

Los umbrales de Imágenes, CTR y RPM son iniciales, sin datos propios todavía: se ajustan tras 4 semanas de tráfico real.

| Dónde | Qué mirar | Decisión |
|---|---|---|
| Search Console > Páginas | % de URLs indexadas | Semana 4: más del 60 % e impresiones subiendo → Fase 2. Menos del 40 % → parar y mejorar valor. |
| Search Console > Rendimiento > Imágenes | Impresiones y clics en Google Imágenes | Si Imágenes trae menos del 30 % de los clics, revisar alt, nombre de archivo y tamaño de la imagen. |
| Search Console > Rendimiento | CTR por página | CTR menor del 2 % con posición media de 1 a 10 → reescribir título y descripción. |
| Bing Webmaster | Páginas rastreadas e indexadas | Si Bing indexa y Google no, el problema es valor o calidad, no técnica. |
| AdSense | RPM de página e impresiones por visita | RPM menor de 2 € en noviembre o diciembre → revisar posición de anuncios, nunca junto a la herramienta. |
| informes/verificacion.json | URLs con LCP mayor de 2,5 s o enlaces rotos | Cualquier fallo bloquea la publicación de nuevas URLs hasta corregirlo. |
| Semana 8 | URLs sin indexar | Fusionar con su vecina o marcar noindex. |

## Nota sobre Blogger

Se probó Blogger (calendario-hoy.blogspot.com). Publicar desde la nube exigía credenciales OAuth, así que el sitio pasó a GitHub Pages. La carpeta `blogger/` guarda el tema y las páginas de confianza por si se vuelve a usar. El blog redirige al sitio nuevo: la portada a la portada y cada `/p/<pagina>.html` a `/<pagina>/`.

## Lanzamiento en dominio propio

`python scripts/lanzar.py calendariohoy.com --en thecalendartoday.com` deja todo listo (el inglés va en su propio dominio y repositorio; plantilla en `plantillas/sitio-en/`) (config, `docs/CNAME`, `docs/ads.txt`, sitio armado y revisado). Pasos del día en `LANZAMIENTO.md`.

## Sección: cuenta regresiva en español e inglés (preparada el 24/25-11-2026, apagada)

Páginas de "¿cuántos días faltan para…?" con un tema ilustrado por fecha. Se encienden con `"cuentas_activas": true` en `config.json` (plan: 1-12-2026, después del cambio a calendariohoy.com).

| Archivo | Qué hace |
|---|---|
| `data/cuentas/eventos.json` | Eventos, reglas de fecha por país (fija, n-ésimo día de la semana, Pascua), texto, fuentes y tema (colores, letra, partículas, escena) |
| `data/cuentas/paises.json` | Países: nombre, slug, zona horaria para el cálculo y zonas para detectar al visitante |
| `data/cuentas/en/` | Lo mismo en inglés para EE. UU. y Reino Unido (`estilo_fecha: uk` da "Sunday 7 March 2027"). Una regla puede llevar `texto` para describirla a mano |
| `scripts/cuentas.py` | Genera `docs/cuenta-regresiva/` y `docs/en/countdown/` (más `docs/en/about`, `privacy`, `contact`): portada, página por evento, resumen y página por país cuando la fecha cambia, `.ics` para añadir al calendario y `urls.json` para el sitemap |
| `plantillas/cuentas/` | `cuentas.css` y la letra Anton recortada (OFL) |
| `tests/test_cuentas.py` | Pascua, Día de la Madre por país, último domingo, salto de año, generación completa en los dos idiomas y contador |

- El número de días va escrito en el HTML (lo lee Google) y el JavaScript lo corrige con el reloj del visitante.
- El workflow "Publicar sitio" ejecuta `cuentas.py` cada día antes de `sitio.py`, así el número nunca queda viejo. `sitio.py` no borra la carpeta, la suma al sitemap y pone "Cuenta regresiva" en el menú solo si existe.
- País del visitante: se deduce de la zona horaria del navegador y solo se sugiere ("¿Estás en México?"). Nunca redirige: Google rastrea desde EE. UU.
- Agregar un país: una línea en `paises.json` y su regla en el evento, con la fuente en `fuentes`. Agregar un evento: un bloque en `eventos.json` (las figuras de escena disponibles están en `svg_figura`).
- Páginas pensadas para Google y su IA: título "¿Cuándo es...?" o "¿Cuántos días faltan...?" según `enfoque`, una frase de respuesta citable arriba, otras fechas del evento (`secundarias`), traslado del festivo en Colombia (Ley 51 de 1983), próximos 5 años, otros países, preguntas frecuentes con FAQPage, fuentes y fecha de verificación, y `dateModified`.
- Tipos de regla: `fija`, `enesimo`, `pascua` y `fechas` (lista explícita para calendarios escolares, con `fin` para periodos). `"traslado": "lunes"` aplica la Ley 51 de 1983. Un periodo en curso muestra "En curso" y uno vencido "Terminaron", sin romper la URL; `plural`, `h1`, `anio_txt`, `frase_regla` y `texto_pasado` ajustan la redacción.
- Reglas con fecha límite de revisión (`revisar`): el workflow muestra un aviso cuando hay que volver a verificarlas (por ejemplo, el Día del Niño en Argentina, que lo fija la industria del juguete).
- Volumen medido el 24-11-2026 (Ahrefs, 4 búsquedas × 4 países): `data/cuentas/volumen-ahrefs-2026-11-24.csv`.
- Idiomas: `"cuentas_idiomas": ["es", "en"]` en `config.json` (si falta, salen los dos). Las portadas de sección se enlazan con `hreflang`.
- Contador para insertar en otras webs (sirve para conseguir enlaces sin pagar): `contador.js` (uno solo, en `docs/cuenta-regresiva/`) lee `datos.json` de cada idioma. El código lleva un enlace visible a la página del evento. Páginas con el código: `/cuenta-regresiva/insertar/` y `/en/countdown/embed/`.
- `urls.json` de `docs/cuenta-regresiva/` trae las URL de los dos idiomas; `sitio.py` lo suma al sitemap y no borra `docs/en/`.
- Vista previa local: `python scripts/cuentas.py --forzar --sitio http://localhost:8765 --salida /tmp/prev` y `python -m http.server 8765` en `/tmp/prev` (ahora `--salida` es la raíz del sitio).
