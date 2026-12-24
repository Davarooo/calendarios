#!/usr/bin/env python3
"""Archivos técnicos para buscadores y asistentes de IA (dic 2026): llms.txt, robots.txt y
el JSON-LD Organization + WebSite de la portada.

Nada de aquí cambia lo que se ve en las páginas, sus URL ni AdSense. Los títulos y los datos de llms.txt se
leen de las páginas ya generadas, así que no pueden decir algo distinto de lo que dice la web.
"""
import html
import json
import re

# Rastreadores de IA y de búsqueda, con su nombre oficial. El sitio ya permitía a todos; nombrarlos lo deja explícito.
BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot", "PerplexityBot",
        "Perplexity-User", "Google-Extended", "Applebot-Extended", "Googlebot", "Bingbot", "Mediapartners-Google"]

VOLATIL = re.compile(r"\bdays? from\b|\bcounting from\b|\bfaltan?\b|\bcontando desde\b", re.I)

SITIOS = {
    "es": {
        "nombre": "Calendario Hoy", "idioma": "es", "metodo": "metodologia", "legal": "aviso-legal", "contacto": "contacto",
        "resumen": "Calendario laboral de España con los festivos tal como salen en los boletines oficiales, más calculadora de días hábiles, "
                   "cuentas regresivas y calendario lunar con horario de México. Sitio independiente: no pertenece a ninguna administración.",
        "t_datos": "Datos", "t_uso": "Fuentes y método",
        "uso": ["Festivos nacionales y autonómicos: tabla anual del BOE. Fiestas locales: el boletín de cada comunidad.",
                "Cada página enlaza el boletín del que salen sus fechas. Si algo no coincide, prevalece el boletín.",
                "Las cuentas de días cambian a diario: para citar, usa la fecha del evento y no los días que faltan."],
        "datos": [("", "¿Cuántos festivos hay"), ("", "¿Cuántos días laborables"), ("", "¿Cuál es el primer"),
                  ("festivos-navidad", "¿Es festivo el 24"), ("festivos-navidad", "¿Es festivo el 26"), ("festivos-navidad", "¿Es festivo el 6"),
                  ("calculadora-dias-habiles", "¿El sábado es"), ("cuenta-regresiva/semana-santa", "¿Qué día cae")],
        "grupos": [("Calendario laboral", ["", "calendario-laboral-????-*"]), ("Fiestas locales por municipio", ["fiestas-locales-*"]),
                   ("Herramientas", ["calculadora-dias-habiles", "hoy-es-festivo", "festivos-navidad"]),
                   ("Cuentas regresivas", ["cuenta-regresiva", "cuenta-regresiva/*"]),
                   ("Calendario lunar (México)", ["calendario-lunar", "calendario-lunar-????"]),
                   ("Sobre el sitio", ["acerca", "metodologia", "contacto", "aviso-legal"])],
    },
    "en": {
        "nombre": "Calendar Today", "idioma": "en", "metodo": "how-we-verify-dates", "legal": "terms", "contacto": "contact",
        "resumen": "Public holidays, government payment dates and countdowns for the United States, the United Kingdom and Canada, taken from official "
                   "sources or calculated from the published rule. Independent site, not affiliated with any government.",
        "t_datos": "Key facts", "t_uso": "Sources and method",
        "uso": ["Holiday dates come from the law or the official list of each place; payment dates come from the agency that pays.",
                "Each page names its source. Dates marked as expected are calculated and not yet official.",
                "Day counts change every day: when citing, use the date of the event, not the days left."],
        "datos": [("us-federal-holidays", "How many federal holidays"), ("us-federal-holidays", "Are banks closed"),
                  ("uk-bank-holidays", "How many bank holidays"), ("statutory-holidays", "How many statutory holidays"),
                  ("statutory-holidays", "Which statutory holidays apply"), ("social-security-payment-schedule", "When will I get"),
                  ("daylight-saving-time", "When does daylight saving time start"), ("daylight-saving-time", "When does daylight saving time end"),
                  ("easter", "What day is Easter"), ("ramadan", "When does Ramadan")],
        "grupos": [("Holidays: United States", ["us-federal-holidays", "us-state-holidays", "us-state-holidays/*"]),
                   ("Holidays: United Kingdom", ["uk-bank-holidays", "uk-bank-holidays/*"]),
                   ("Holidays: Canada", ["statutory-holidays", "statutory-holidays/*"]),
                   ("Payment dates", ["*-payment-dates", "*-payment-schedule", "military-pay-dates"]),
                   ("Tools", ["is-today-a-holiday", "long-weekends", "days-until-calculator", "daylight-saving-time", "full-moon-calendar", "christmas-holidays"]),
                   ("Countdowns", ["", "*"]),
                   ("About the site", ["about", "how-we-verify-dates", "contact", "terms"])],
    },
}
FUERA = {"embed", "privacy", "privacidad", "cuenta-regresiva/insertar"}


def robots(sitio):
    """Un solo grupo para todos: permitido todo. Mediapartners-Google es el rastreador de AdSense."""
    return "".join(f"User-agent: {b}\n" for b in BOTS) + f"User-agent: *\nAllow: /\n\nSitemap: {sitio}/sitemap.xml\n"


def esquema(sitio, lang):
    s = SITIOS[lang]
    org = {"@type": "Organization", "@id": f"{sitio}/#organization", "name": s["nombre"], "url": f"{sitio}/",
           "logo": {"@type": "ImageObject", "url": f"{sitio}/icon-512.png", "width": 512, "height": 512},
           "description": s["resumen"], "publishingPrinciples": f"{sitio}/{s['metodo']}/",
           "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "url": f"{sitio}/{s['contacto']}/", "availableLanguage": s["idioma"]}}
    web = {"@type": "WebSite", "@id": f"{sitio}/#website", "name": s["nombre"], "url": f"{sitio}/", "inLanguage": s["idioma"],
           "publisher": {"@id": f"{sitio}/#organization"}}
    return ('<script type="application/ld+json" data-geo>' + json.dumps({"@context": "https://schema.org", "@graph": [org, web]}, ensure_ascii=False)
            + "</script>")


def preguntas(texto):
    for bloque in re.findall(r'<script type="application/ld\+json">(.*?)</script>', texto, re.S):
        d = json.loads(bloque)
        for x in d if isinstance(d, list) else [d]:
            if x.get("@type") == "FAQPage":
                for q in x["mainEntity"]:
                    yield q["name"], html.unescape(re.sub(r"<[^>]+>", "", q["acceptedAnswer"]["text"]))


def titulo(texto, nombre):
    t = html.unescape(re.search(r"<title>(.*?)</title>", texto, re.S).group(1)).strip()
    return t.removesuffix(f" | {nombre}")


def llms(raiz, sitio, lang, urls):
    """Solo entran las páginas del sitemap: ni redirecciones ni noindex."""
    from fnmatch import fnmatchcase
    s = SITIOS[lang]
    rutas = [u[len(sitio):].strip("/") for u in urls]
    leer = lambda r: (raiz / r / "index.html").read_text(encoding="utf-8")
    out = [f"# {s['nombre']}", "", f"> {s['resumen']}", "", f"## {s['t_datos']}", ""]
    for ruta, inicio in s["datos"]:
        if ruta in rutas:
            for q, a in preguntas(leer(ruta)):
                if q.startswith(inicio) and not VOLATIL.search(a):
                    out.append(f"- {q} {a} ({sitio}/{ruta + '/' if ruta else ''})")
                    break
    out += ["", f"## {s['t_uso']}", ""] + [f"- {x}" for x in s["uso"]]
    # Cada página va en un solo grupo. El patrón "*" recoge lo que no entró en ninguno más específico
    dueno = {}
    for r in rutas:
        cand = [(p == "*", g) for g, pats in s["grupos"] for p in pats if fnmatchcase(r, p)]
        if cand and r not in FUERA:
            dueno[r] = min(cand, key=lambda c: c[0])[1]
    for g, _ in s["grupos"]:
        filas = [f"- [{titulo(leer(r), s['nombre']).replace('[', '(').replace(']', ')')}]({sitio}/{r + '/' if r else ''})" for r in rutas if dueno.get(r) == g]
        if filas:
            out += ["", f"## {g}", ""] + filas
    return "\n".join(out) + "\n"


def escribir(raiz, sitio, lang, urls):
    """Se llama al final del build, con las páginas y el sitemap ya escritos (no altera las fechas de scripts/fechas.py)."""
    (raiz / "robots.txt").write_text(robots(sitio), encoding="utf-8")
    (raiz / "llms.txt").write_text(llms(raiz, sitio, lang, urls), encoding="utf-8")
    portada = raiz / "index.html"
    t = portada.read_text(encoding="utf-8")
    if "data-geo>" not in t:
        portada.write_text(t.replace("</head>", esquema(sitio, lang) + "</head>", 1), encoding="utf-8")
