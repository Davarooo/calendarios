#!/usr/bin/env python3
"""Arma el sitio estatico en docs/ (GitHub Pages) a partir de out/html y queue.csv.

- Publica como maximo N URLs nuevas por ejecucion (prioridad de queue.csv).
- Resuelve los enlaces @@URL:slug@@: si la vecina aun no esta publicada, deja solo el texto.
- Envuelve cada entrada en una pagina completa con CSS en linea (sin peticiones extra).
- Genera paginas de confianza, sitemap.xml, robots.txt y 404.html.
Uso: python scripts/sitio.py --publicar 24
"""
import argparse
import csv
import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
_PUB = json.loads((RAIZ / "config.json").read_text(encoding="utf-8")).get("adsense_pub", "")
PINTEREST_META = '<meta name="p:domain_verify" content="0340618c513fd910e8429e32921cc6ff"/>'  # verificación de calendariohoy.com en Pinterest
ADSENSE_META = f'<meta name="google-adsense-account" content="ca-{_PUB}">' if _PUB else ""
ADSENSE_JS = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-{_PUB}" crossorigin="anonymous"></script>' if _PUB else ""  # tambien muestra el mensaje de consentimiento de Google

def cf_beacon(token):
    """Cloudflare Web Analytics: sin cookies ni almacenamiento local (dic 2026)."""
    return ("<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" "
            f"data-cf-beacon='{{\"token\": \"{token}\"}}'></script>") if token else ""

CF_JS = cf_beacon(json.loads((RAIZ / "config.json").read_text(encoding="utf-8")).get("cf_beacon", ""))

DOCS = RAIZ / "docs"
COLA = RAIZ / "queue.csv"
INDICE = "calendario-laboral-2027-espana"  # la pagina indice es la portada
CONFIANZA = {
    "acerca": ("Acerca de Calendario Hoy", "Qué hace Calendario Hoy, de dónde salen sus datos oficiales y cómo se actualizan."),
    "metodologia": ("Metodología", "Fuentes oficiales, cálculos de días laborables y puentes, y controles antes de publicar."),
    "privacidad": ("Política de privacidad", "Qué datos trata Calendario Hoy y cómo ejercer tus derechos."),
    "contacto": ("Contacto", "Avisa de una fecha que no coincida con el boletín oficial."),
    "aviso-legal": ("Aviso legal", "Condiciones de uso de los calendarios de Calendario Hoy."),
}


def minificar(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{};:,>])\s*", r"\1", css)
    return css.replace(";}", "}").strip()


def url_de(sitio, slug):
    return f"{sitio}/" if slug == INDICE else f"{sitio}/{slug}/"


def ruta_de(slug):
    return DOCS / "index.html" if slug == INDICE else DOCS / slug / "index.html"


def resolver(cuerpo, urls):
    cuerpo = re.sub(r'<a href="@@URL:([a-z0-9-]+)@@"([^>]*)>(.*?)</a>',
                    lambda m: (f'<a href="{urls[m.group(1)]}"{m.group(2)}>{m.group(3)}</a>' if m.group(1) in urls else m.group(3)), cuerpo)
    return re.sub(r"@@URL:([a-z0-9-]+)@@", lambda m: urls.get(m.group(1), ""), cuerpo)


def enlace_cuentas(sitio):
    """Enlace del menu a la seccion de cuentas regresivas, solo si scripts/cuentas.py la genero."""
    return f'<a href="{sitio}/cuenta-regresiva/">Cuenta regresiva</a>' if (DOCS / "cuenta-regresiva" / "index.html").exists() else ""


def enlace_hoy(sitio):
    """Enlace del menu a ¿Hoy es festivo?, solo si scripts/cuentas.py la genero."""
    return f'<a href="{sitio}/hoy-es-festivo/">¿Hoy es festivo?</a>' if (DOCS / "hoy-es-festivo" / "index.html").exists() else ""


def enlace_habiles(sitio):
    """Enlace del menu a la calculadora de dias habiles, solo si scripts/cuentas.py la genero."""
    return f'<a href="{sitio}/calculadora-dias-habiles/">Días hábiles</a>' if (DOCS / "calculadora-dias-habiles" / "index.html").exists() else ""


def enlace_luna(sitio):
    """Enlace del menu al calendario lunar, solo si scripts/luna.py lo genero."""
    return f'<a href="{sitio}/calendario-lunar/">Calendario lunar</a>' if (DOCS / "calendario-lunar" / "index.html").exists() else ""


def enlace_navidad(sitio):
    """Del 1 de diciembre al 6 de enero, el menu lleva a los festivos de Navidad (la portada es la pagina que Google rastrea mas)."""
    h = datetime.now(timezone.utc).date()
    temporada = h.month == 12 or (h.month == 1 and h.day <= 6)
    return f'<a href="{sitio}/festivos-navidad/">Navidad</a>' if temporada and (DOCS / "festivos-navidad" / "index.html").exists() else ""


def franja_cuentas(sitio, n=6):
    """Proximas cuentas regresivas, cada una con sus colores: enlaza el calendario laboral con las fechas especiales."""
    ruta = DOCS / "cuenta-regresiva" / "datos.json"
    if not ruta.exists():
        return ""
    ev = json.loads(ruta.read_text(encoding="utf-8")).get("eventos", {})
    hoy = datetime.now(timezone.utc).date().isoformat()
    vistos, prox = set(), []
    for e in sorted(ev.values(), key=lambda e: e["fecha"]):
        if e["fecha"] >= hoy and e["url"] not in vistos and "/cuenta-regresiva/" in e["url"]:
            vistos.add(e["url"])
            prox.append(e)
    if not prox:
        return ""
    MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    items = "".join(
        f'<li><a href="{html.escape(e["url"])}">'
        f'<i>{MES[int(e["fecha"][5:7]) - 1]}</i><b>{int(e["fecha"][8:])}</b><span>{html.escape(e["nombre"])}</span>'
        f'<em data-f="{e["fecha"]}"></em></a></li>' for e in prox[:n])
    js = ('<script>document.querySelectorAll(".ch-cr em[data-f]").forEach(function(x){var d=Math.round((new Date(x.dataset.f+"T12:00:00Z")'
          '-new Date(new Date().toISOString().slice(0,10)+"T12:00:00Z"))/864e5);x.textContent=d>1?"Faltan "+d+" días":d==1?"Mañana":"Es hoy"})</script>')
    return (f'<section class="ch-cr" aria-labelledby="ch-cr-t"><h2 id="ch-cr-t">Cuentas regresivas</h2>'
            f'<p>Cuántos días faltan para las próximas fechas. <a href="{sitio}/cuenta-regresiva/">Ver todas</a>.</p><ul>{items}</ul></section>{js}')


COMUNIDADES = {f"calendario-laboral-2027-{c}" for c in (
    "andalucia aragon asturias baleares canarias cantabria castilla-la-mancha castilla-y-leon cataluna ceuta "
    "comunitat-valenciana extremadura galicia la-rioja madrid melilla murcia navarra pais-vasco").split()}
CIUDADES = [  # (comunidad, [(slug, nombre)]), solo las de mas busquedas; enlazarlas desde paginas ya indexadas acelera su rastreo
    ("Galicia", [("a-coruna", "A Coruña"), ("santiago-de-compostela", "Santiago de Compostela"), ("vigo", "Vigo"), ("ourense", "Ourense"),
                 ("lugo", "Lugo"), ("pontevedra", "Pontevedra"), ("ferrol", "Ferrol")]),
    ("Canarias", [("las-palmas-de-gran-canaria", "Las Palmas de Gran Canaria"), ("santa-cruz-de-tenerife", "Santa Cruz de Tenerife"),
                  ("san-cristobal-de-la-laguna", "San Cristóbal de La Laguna"), ("telde", "Telde"), ("arona", "Arona")]),
    ("Región de Murcia", [("murcia-capital", "Murcia"), ("cartagena", "Cartagena"), ("lorca", "Lorca"), ("molina-de-segura", "Molina de Segura")]),
    ("Andalucía", [("sevilla", "Sevilla"), ("malaga", "Málaga"), ("cordoba", "Córdoba"), ("granada", "Granada"), ("almeria", "Almería"),
                   ("cadiz", "Cádiz"), ("huelva", "Huelva"), ("jaen", "Jaén"), ("jerez-de-la-frontera", "Jerez de la Frontera"), ("marbella", "Marbella")]),
]
PROVINCIAS = [("fiestas-locales-2027-provincia-de-a-coruna", "Provincia de A Coruña"), ("fiestas-locales-2027-provincia-de-lugo", "Provincia de Lugo"),
              ("fiestas-locales-2027-provincia-de-ourense", "Provincia de Ourense"), ("fiestas-locales-2027-provincia-de-pontevedra", "Provincia de Pontevedra"),
              ("fiestas-locales-2027-canarias", "Canarias"), ("fiestas-locales-2027-region-de-murcia", "Región de Murcia")] + [
              (f"fiestas-locales-2027-provincia-de-{s_}", f"Provincia de {n}") for s_, n in (("almeria", "Almería"), ("cadiz", "Cádiz"), ("cordoba", "Córdoba"),
              ("granada", "Granada"), ("huelva", "Huelva"), ("jaen", "Jaén"), ("malaga", "Málaga"), ("sevilla", "Sevilla"))]


def franja_ciudades(urls, actual):
    """Ciudades con calendario propio y listas de fiestas locales, para la portada y las comunidades."""
    grupos = []
    for comunidad, lista in CIUDADES:
        enl = [f'<a href="{urls[s]}">{html.escape(n)}</a>' for c, n in lista for s in [f"calendario-laboral-2027-{c}"] if s in urls and s != actual]
        if enl:
            grupos.append(f'<li><span>{html.escape(comunidad)}</span>{"".join(enl)}</li>')
    prov = [f'<a href="{urls[s]}">{html.escape(n)}</a>' for s, n in PROVINCIAS if s in urls and s != actual]
    if prov:
        grupos.append(f'<li><span>Fiestas locales de todos los municipios</span>{"".join(prov)}</li>')
    if not grupos:
        return ""
    return (f'<section class="ch-bloque ch-ciudades"><h2>Calendario laboral de tu ciudad</h2>'
            f'<p>Con las dos fiestas locales de cada ayuntamiento, publicadas en el boletín de su comunidad.</p><ul>{"".join(grupos)}</ul></section>')


def pagina(css, sitio, titulo, desc, canonical, cuerpo, imagen=None, h1=None, miga="", texto=False, extra_head="", pie="Datos oficiales del BOE y de los boletines autonómicos."):
    og = f'<meta property="og:image" content="{imagen}">' if imagen else ""
    es_portada = canonical.rstrip("/") == sitio.rstrip("/")
    if es_portada and "</section>" in cuerpo:  # en la portada, las fechas especiales van justo despues del resumen
        i = cuerpo.index("</section>") + len("</section>")
        cuerpo = cuerpo[:i] + franja_cuentas(sitio) + cuerpo[i:]
    if texto:
        cuerpo = f'<div class="texto">{cuerpo}</div>'
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titulo)}</title><meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canonical}"><meta name="theme-color" content="#1B3A9E">{ADSENSE_META}{PINTEREST_META}<link rel="preload" href="{sitio}/fuentes/youngserif.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="{sitio}/fuentes/firasans-400.woff2" as="font" type="font/woff2" crossorigin><link rel="icon" href="{sitio}/favicon.svg" type="image/svg+xml"><link rel="icon" href="{sitio}/favicon-48.png" sizes="48x48"><link rel="icon" href="{sitio}/icon-192.png" sizes="192x192"><link rel="apple-touch-icon" href="{sitio}/apple-touch-icon.png">
<meta property="og:type" content="website"><meta property="og:title" content="{html.escape(titulo)}"><meta property="og:url" content="{canonical}">{og}
<link rel="stylesheet" href="{css}">{extra_head}</head><body>
<header class="top"><div class="w barra"><a class="marca" href="{sitio}/"><i aria-hidden="true"></i>calendariohoy</a><nav>{enlace_hoy(sitio)}{enlace_navidad(sitio)}<a href="{sitio}/">Festivos 2027</a>{enlace_habiles(sitio)}{enlace_luna(sitio)}{enlace_cuentas(sitio)}</nav></div>
<div class="w cab">{miga}<h1>{html.escape(h1 or titulo)}</h1></div></header>
<main class="w">
{cuerpo}
{"" if texto or es_portada else franja_cuentas(sitio)}
</main>
<footer class="pie"><div class="w"><a href="{sitio}/acerca/">Acerca de</a><a href="{sitio}/metodologia/">Metodología</a><a href="{sitio}/privacidad/">Privacidad</a><a href="{sitio}/contacto/">Contacto</a><a href="{sitio}/aviso-legal/">Aviso legal</a><span>{pie}</span></div></footer>
{ADSENSE_JS}
{CF_JS}
</body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publicar", type=int, default=0, help="URLs nuevas a publicar en esta ejecucion")
    args = ap.parse_args()
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    sitio = cfg["sitio"].rstrip("/")
    import hashlib
    hoja = minificar((RAIZ / "plantillas/estilo.css").read_text(encoding="utf-8"))
    (DOCS / "estilo.css").write_text(hoja, encoding="utf-8")
    shutil.copytree(RAIZ / "plantillas/fuentes", DOCS / "fuentes", dirs_exist_ok=True)
    for f in (RAIZ / "plantillas/favicon").iterdir():
        shutil.copy(f, DOCS / f.name)
    css = f"{sitio}/estilo.css?v={hashlib.sha1(hoja.encode()).hexdigest()[:8]}"
    with COLA.open(encoding="utf-8") as fh:
        filas = list(csv.DictReader(fh))
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    nuevas = 0
    for f in sorted([f for f in filas if f["estado"] == "pendiente"], key=lambda f: -int(f["prioridad"])):
        if nuevas >= args.publicar:
            break
        f["estado"], f["fecha_publicacion"] = "publicado", ahora
        nuevas += 1
    publicadas = [f for f in filas if f["estado"] in ("publicado", "actualizar")]
    urls = {f["slug"]: url_de(sitio, f["slug"]) for f in publicadas}
    urls.update({s: f"{sitio}/{s}/" for s in CONFIANZA})
    # Entradas
    for f in publicadas:
        cuerpo = resolver((RAIZ / "out/html" / f"{f['slug']}.html").read_text(encoding="utf-8"), urls)
        if f["slug"] == INDICE or f["slug"] in COMUNIDADES:
            cuerpo += franja_ciudades(urls, f["slug"])
        destino = ruta_de(f["slug"])
        destino.parent.mkdir(parents=True, exist_ok=True)
        imagen = f"{sitio}/img/{f['slug']}.png"
        ficha = RAIZ / "out/fichas" / f"{f['slug']}.json"
        pasos = json.loads(ficha.read_text(encoding="utf-8")).get("miga") if ficha.exists() else None
        pasos = pasos or [[None, f["region"]]]
        miga = "" if f["slug"] == INDICE else (f'<p class="miga"><a href="{sitio}/">España</a> / '
                + " / ".join(f'<a href="{urls[s_]}">{html.escape(n)}</a>' if s_ in urls else html.escape(n) for s_, n in pasos) + "</p>")
        destino.write_text(pagina(css, sitio, f["titulo"], f["meta_descripcion"], urls[f["slug"]], cuerpo, imagen, miga=miga), encoding="utf-8")
        f["url_publicada"], f["estado"] = urls[f["slug"]], "publicado"
        f["enlaces_pendientes"] = str(cuerpo.count("@@URL:"))
    # Paginas de confianza
    for slug, (titulo, desc) in CONFIANZA.items():
        cuerpo = re.sub(r"<!--.*?-->\n?", "", (RAIZ / "blogger/paginas" / f"{slug}.html").read_text(encoding="utf-8"), flags=re.S)
        (DOCS / slug).mkdir(parents=True, exist_ok=True)
        (DOCS / slug / "index.html").write_text(pagina(css, sitio, f"{titulo} | Calendario Hoy", desc, urls[slug], resolver(cuerpo, urls), h1=titulo, texto=True), encoding="utf-8")
    # Municipios que ya no tienen pagina propia (dic 2026): la URL antigua redirige a la pagina con sus mismas fechas o al listado de su provincia
    redirigidas = set()
    ruta_ret = RAIZ / "out" / "retirados.json"
    for viejo, nuevo in (json.loads(ruta_ret.read_text(encoding="utf-8")).items() if ruta_ret.exists() else []):
        if (DOCS / viejo).is_dir() and nuevo in urls and viejo not in urls:
            dest = urls[nuevo]
            (DOCS / viejo / "index.html").write_text(
                '<!DOCTYPE html>\n<html lang="es"><head><meta charset="utf-8">' + PINTEREST_META +
                f'<title>Calendario laboral: página trasladada</title><link rel="canonical" href="{dest}">'
                f'<meta http-equiv="refresh" content="0; url={dest}"><meta name="viewport" content="width=device-width, initial-scale=1"></head>'
                f'<body><p>Las fiestas locales de este municipio están ahora en <a href="{dest}">{html.escape(dest)}</a>.</p></body></html>\n',
                encoding="utf-8")
            redirigidas.add(DOCS / viejo)
    # Paginas que ya no estan en la cola: se retiran
    validas = {ruta_de(f["slug"]).parent for f in publicadas} | {DOCS / s for s in CONFIANZA} | redirigidas
    for d in DOCS.iterdir():
        if d.is_dir() and d.name not in ("img", "cuenta-regresiva", "hoy-es-festivo", "calculadora-dias-habiles", "festivos-navidad", "en", "fuentes") \
                and not d.name.startswith("calendario-lunar") and d not in validas:  # el calendario lunar lo escribe scripts/luna.py
            shutil.rmtree(d)
    # 404, sitemap y robots
    (DOCS / "404.html").write_text(pagina(css, sitio, "Página no encontrada | Calendario Hoy", "La página no existe.", f"{sitio}/404.html",
                                          f'<p>Esta página no existe. <a href="{sitio}/">Ver el calendario laboral</a>.</p>', h1="Página no encontrada", texto=True), encoding="utf-8")
    hoy = ahora[:10]
    entradas = [(urls[f["slug"]], (f["fecha_publicacion"] or ahora)[:10]) for f in publicadas] + [(urls[s], hoy) for s in CONFIANZA]
    cuentas = DOCS / "cuenta-regresiva" / "urls.json"  # lo escribe scripts/cuentas.py
    if cuentas.exists():
        entradas += [tuple(e) for e in json.loads(cuentas.read_text(encoding="utf-8"))]
    luna = DOCS / "calendario-lunar" / "urls.json"  # lo escribe scripts/luna.py
    if luna.exists():
        entradas += [tuple(e) for e in json.loads(luna.read_text(encoding="utf-8"))]
    # Fecha real de cada pagina (scripts/fechas.py): sin esto, lastmod y dateModified cambiaban en cada build diario
    import sys
    sys.path.insert(0, str(RAIZ / "scripts"))
    from fechas import estabilizar
    entradas = [tuple(e) for e in estabilizar(DOCS, sitio, [list(e) for e in entradas], datetime.fromisoformat(ahora).date())]
    # Sitemap con imagenes: Google muestra imagenes de calendarios arriba en "calendario laboral 2027 <lugar>" (dic 2026)
    imgs = {urls[f["slug"]]: f"{sitio}/img/{f['slug']}.png" for f in publicadas if (DOCS / "img" / f"{f['slug']}.png").exists()}
    img_xml = lambda u: f"<image:image><image:loc>{imgs[u]}</image:loc></image:image>" if u in imgs else ""
    (DOCS / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                                      'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
                                      + "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod>{img_xml(u)}</url>\n" for u, d in entradas) + "</urlset>\n", encoding="utf-8")
    import geo  # robots.txt, llms.txt y JSON-LD de la portada
    geo.escribir(DOCS, sitio, "es", [u for u, _ in entradas])
    with COLA.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print(f"Publicadas en total: {len(publicadas)} (nuevas en esta ejecucion: {nuevas})")


if __name__ == "__main__":
    main()
