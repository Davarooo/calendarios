#!/usr/bin/env python3
"""Genera las paginas de calendario laboral (HTML de entrada para Blogger),
la imagen PNG y el PDF de cada URL, y su ficha de datos para los chequeos.

Determinista: todo texto con cifras sale de data/es/festivos-AAAA.json.
Uso: python scripts/generar.py 2027
"""
import calendar
import csv
import html
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
OUT = RAIZ / "out"
IMG = RAIZ / "docs" / "img"  # GitHub Pages sirve /docs
TEMPLATE_VERSION = "4"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
FUENTE_TTF = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FUENTE_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
COL = {"nacional": (176, 39, 47), "autonómica": (224, 140, 20), "fin": (120, 128, 124), "txt": (30, 42, 36)}


def fecha_larga(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]}"


def tipo(marca):
    return "autonómica" if marca == "***" else "nacional"


def es_comun(f, base):
    """Festivo en toda España: lo celebran las 17 comunidades, Ceuta y Melilla.

    Cuenta las fiestas no sustituibles (*) y las sustituibles que ninguna comunidad cambio (**),
    como Reyes en 2027: en el BOE las dos son fiesta nacional en todas las columnas.
    """
    return len(f["marcas"]) == len(base["regiones"]) and set(f["marcas"].values()) <= {"*", "**"}


def datos_region(base, clave, cfg, regiones):
    """Ficha de datos de una URL: todo lo que la pagina puede afirmar."""
    anio = base["anio"]
    if clave == "ES":
        comunes = [f for f in base["fiestas"] if es_comun(f, base)]
        fiestas = [{"fecha": f["fecha"], "nombre": f["nombre"], "tipo": "nacional"} for f in comunes]
        meta = {"nombre": "España", "slug": "espana", "vecinos": [r["slug"] for r in regiones.values()]}
    else:
        fiestas = [{"fecha": f["fecha"], "nombre": f["nombre"], "tipo": tipo(f["marcas"][clave])}
                   for f in base["fiestas"] if clave in f["marcas"]]
        meta = regiones[clave]
    meses = meses_de(anio, {f["fecha"] for f in fiestas})
    puentes = calcular_puentes(anio, {f["fecha"]: f["nombre"] for f in fiestas})
    clave_de = {r["slug"]: k for k, r in regiones.items()}
    def fechas_de(k):
        return {f["fecha"]: f["nombre"] for f in base["fiestas"] if k in f["marcas"]}
    diferencias = []
    if clave != "ES":
        mias = fechas_de(clave)
        for vs in meta["vecinos"][:4]:
            suyas = fechas_de(clave_de[vs])
            diferencias.append({"vecina": regiones[clave_de[vs]]["nombre"], "slug": vs,
                                "solo_aqui": sorted((f, mias[f]) for f in set(mias) - set(suyas)),
                                "solo_alli": sorted((f, suyas[f]) for f in set(suyas) - set(mias))})
    totales = {r["slug"]: sum(1 for f in base["fiestas"] if k in f["marcas"]) for k, r in regiones.items()}
    propias_slug = {r["slug"]: [[f["fecha"], f["nombre"]] for f in base["fiestas"] if f["marcas"].get(k) == "***"] for k, r in regiones.items()}
    totales_es = sum(1 for f in base["fiestas"] if es_comun(f, base))
    por_comunidad = {}
    if clave == "ES":
        por_comunidad = {r["nombre"]: [[f["fecha"], f["nombre"]] for f in base["fiestas"] if f["marcas"].get(k) == "***"]
                         for k, r in regiones.items()}
    extras = {}
    nota = (base.get("notas") or {}).get(clave)
    if nota:
        extras = nota
    fuente = base["fuente"]
    return {
        "anio": anio, "clave": clave, "region": meta["nombre"], "slug": meta["slug"], "vecinos": meta["vecinos"],
        "fiestas": fiestas, "total": len(fiestas),
        "nacionales": sum(f["tipo"] == "nacional" for f in fiestas),
        "autonomicas": sum(f["tipo"] == "autonómica" for f in fiestas),
        "locales_por_municipio": 2, "maximo_legal": 14,
        "entre_semana": sum(date.fromisoformat(f["fecha"]).weekday() < 5 for f in fiestas),
        "en_sabado": [f["fecha"] for f in fiestas if date.fromisoformat(f["fecha"]).weekday() == 5],
        "meses": meses, "laborables_anio": sum(m["laborables"] for m in meses),
        "puentes": puentes, "nota": extras, "fuente": fuente,
        "con_islas": [regiones[k]["nombre"] for k, n in (base.get("notas") or {}).items() if n.get("islas") and k in regiones],
        "diferencias": diferencias, "por_comunidad": por_comunidad, "totales": totales, "totales_es": totales_es, "propias_slug": propias_slug,
        "sitio": cfg["sitio"], "assets": cfg["assets"],
    }


def meses_de(anio, festivo_set):
    meses = []
    for m in range(1, 13):
        dias_mes = calendar.monthrange(anio, m)[1]
        habiles = [date(anio, m, d) for d in range(1, dias_mes + 1) if date(anio, m, d).weekday() < 5]
        fest_sem = [d for d in habiles if d.isoformat() in festivo_set]
        meses.append({"mes": m, "laborables": len(habiles) - len(fest_sem), "festivos_entre_semana": len(fest_sem)})
    return meses


def nombre_pag(m):
    """Nombre del municipio en titulos: Murcia municipio se distingue de la Region."""
    return "Murcia capital" if m["slug"] == "murcia-capital" else m["nombre"]


def dia_fecha(iso):
    return f"{DIAS[date.fromisoformat(iso).weekday()]} {fecha_larga(iso)}"


def datos_municipio(base, cfg, regiones, loc, m, sin_pagina=()):
    """Ficha de un municipio: festivos de su comunidad (y de su isla, en Canarias) mas sus fiestas locales."""
    d = datos_region(base, loc["region_clave"], cfg, regiones)
    anio = d["anio"]
    regionales = list(d["fiestas"])
    n_comunidad = len(regionales)
    isla = m.get("isla")
    if isla:
        fx, nom = base["notas"][loc["region_clave"]]["islas"][isla]
        regionales.append({"fecha": fx, "nombre": f"{nom} (fiesta insular)", "tipo": "insular"})
    por_fecha = {f["fecha"]: f for f in regionales}
    nombres = [n or "Fiesta local" for n in (m.get("nombres") or [None] * len(m["fechas"]))]
    locales, coinciden = [], []
    for x, nm in zip(m["fechas"], nombres):
        if x in por_fecha:  # el boletin fija una fiesta local en un dia que ya es festivo comun
            coinciden.append({"fecha": x, "local": nm, "comun": por_fecha[x]["nombre"]})
        else:
            locales.append({"fecha": x, "nombre": nm, "tipo": "local"})
    fiestas = sorted(regionales + locales, key=lambda f: f["fecha"])
    otros = [o for o in loc["municipios"] if o["slug"] != m["slug"]]
    zona = m.get("zona") or isla
    zona_txt = f"la {loc.get('zona_tipo', 'isla')} de {zona}" if zona else ""
    comparten = []
    for x in m["fechas"]:
        mismos = [o for o in otros if x in o["fechas"]]
        cerca = [o for o in mismos if (o.get("zona") or o.get("isla")) == zona]
        comparten.append({"fecha": x, "municipios": [[None if o["slug"] in sin_pagina and loc.get("con_pagina") else o["slug"], nombre_pag(o)] for o in cerca],
                          "fuera": len(mismos) - len(cerca), "todos": len(mismos)})
    # Mosaico: misma isla primero (si la hay), compartiendo fecha; luego vecinos alfabeticos de la misma isla; luego el resto
    grupo = [o for o in loc["municipios"] if (o.get("zona") or o.get("isla")) == zona] if zona else loc["municipios"]
    elegidos = []  # los que comparten fecha ya salen en su propio bloque: aqui, vecinos de lista
    for lista in (grupo, loc["municipios"]):
        i = next((k for k, o in enumerate(lista) if o["slug"] == m["slug"]), 0)
        n = len(lista)
        for paso in range(1, n):
            for k in (i + paso, i - paso):
                s_ = lista[k % n]["slug"]
                if s_ != m["slug"] and s_ not in elegidos and s_ not in sin_pagina:
                    elegidos.append(s_)
    por_slug = {o["slug"]: o for o in loc["municipios"]}
    mosaico = [{"slug": s_, "nombre": nombre_pag(por_slug[s_]), "fechas": por_slug[s_]["fechas"],
                "comunes": sorted(set(por_slug[s_]["fechas"]) & set(m["fechas"]))} for s_ in elegidos[:6]]
    meses = meses_de(anio, {f["fecha"] for f in fiestas})
    meses_base = meses_de(anio, {f["fecha"] for f in regionales})
    com_en = loc.get("region_en", "la " + loc["region_nombre"])
    comunes_txt = f"los {n_comunidad} de {com_en}" + (f" y la fiesta insular de {isla}" if isla else "")
    d.update({
        "clave": "MU:" + m["slug"], "region": nombre_pag(m), "slug": m["slug"], "municipio_borm": m["borm"],
        "comunidad": loc["region_nombre"], "comunidad_en": com_en, "comunidad_slug": loc["region_slug"], "vecinos": [],
        "isla": isla, "zona": zona, "zona_txt": zona_txt, "base_txt": f"la isla de {isla}" if isla else com_en, "comunes_txt": comunes_txt,
        "fiestas": fiestas, "total": len(fiestas), "regionales": n_comunidad, "comunes": len(regionales),
        "locales": m["fechas"], "locales_efectivos": [f["fecha"] for f in locales], "coinciden": coinciden,
        "nacionales": sum(f["tipo"] == "nacional" for f in fiestas), "autonomicas": sum(f["tipo"] == "autonómica" for f in fiestas),
        "entre_semana": sum(date.fromisoformat(f["fecha"]).weekday() < 5 for f in fiestas),
        "en_sabado": [f["fecha"] for f in fiestas if date.fromisoformat(f["fecha"]).weekday() == 5],
        "meses": meses, "laborables_anio": sum(x["laborables"] for x in meses),
        "laborables_region": sum(x["laborables"] for x in meses_base),
        "puentes": calcular_puentes(anio, {f["fecha"]: f["nombre"] for f in fiestas}),
        "nota": {}, "diferencias": [], "por_comunidad": {}, "totales": {}, "propias_slug": {},
        "comparten": comparten, "mosaico": mosaico,
        "gemelos": [nombre_pag(o) for o in otros if sorted(o["fechas"]) == sorted(m["fechas"]) and o.get("isla") == isla],
        "fuente_local": loc["fuente"],
        "miga": [[f"calendario-laboral-{anio}-{loc['region_slug']}", loc["region_nombre"]], [None, nombre_pag(m)]],
    })
    return d


def lista_y(nombres):
    return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]


def frase_locales(d, con_dia=True):
    """'el martes 9 de febrero (Martes de Carnaval) y el ...' a partir de las fiestas locales efectivas."""
    fx = dia_fecha if con_dia else fecha_larga
    locs = [f for f in d["fiestas"] if f["tipo"] == "local"]
    partes = [f"el {fx(f['fecha'])}" + (f" ({f['nombre']})" if f["nombre"] != "Fiesta local" else "") for f in locs]
    return " y ".join(partes)


def calcular_puentes(anio, festivos):
    """Bloques de 3 o mas dias libres con algun festivo, y dias laborables sueltos que los unen (puentes)."""
    libre = lambda d: d.weekday() >= 5 or d.isoformat() in festivos
    ini, fin = date(anio, 1, 1), date(anio, 12, 31)

    def bloque(d, paso):
        n, x = 0, d
        while ini <= x <= fin and libre(x):
            n, x = n + 1, x + timedelta(days=paso)
        return n
    res, d = [], ini
    while d <= fin:
        if libre(d):
            n = bloque(d, 1)
            dias = [d + timedelta(days=i) for i in range(n)]
            fi = [festivos[x.isoformat()] for x in dias if x.isoformat() in festivos and x.weekday() < 5]
            if n >= 3 and fi:
                res.append({"tipo": "largo", "desde": dias[0].isoformat(), "hasta": dias[-1].isoformat(), "dias": n, "fiestas": fi})
            d += timedelta(days=n)
        else:
            izq, der = bloque(d - timedelta(days=1), -1), bloque(d + timedelta(days=1), 1)
            if izq and der:
                desde, hasta = d - timedelta(days=izq), d + timedelta(days=der)
                rango = [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]
                fi = [festivos[x.isoformat()] for x in rango if x.isoformat() in festivos and x.weekday() < 5]
                if fi:
                    res.append({"tipo": "puente", "dia_puente": d.isoformat(), "desde": desde.isoformat(), "hasta": hasta.isoformat(),
                                "dias": izq + der + 1, "fiestas": fi})
            d += timedelta(days=1)
    # Un bloque largo que ya queda dentro de un puente no se repite
    pts = [p for p in res if p["tipo"] == "puente"]
    res = [p for p in res if p["tipo"] == "puente" or not any(q["desde"] <= p["desde"] and p["hasta"] <= q["hasta"] for q in pts)]
    return sorted(res, key=lambda p: p["desde"])


def slug_url(d):
    return f"calendario-laboral-{d['anio']}-{d['slug']}"


def es_mu(d):
    return d["clave"].startswith("MU:")


# Títulos y descripciones propios (dic 2026, diagnóstico SEO del 19 dic). Solo prometen lo que la página tiene:
# festivos, puentes, días laborables por mes y PNG/PDF. Claves: slug de la URL; {total} y {anio} salen de los datos.
TITULOS_SEO = {
    "calendario-laboral-2027-castilla-y-leon": (
        "Calendario laboral {anio} Castilla y León: festivos, puentes y PDF para imprimir",
        "Los {total} festivos de Castilla y León en {anio}, con el 23 de abril, los puentes que salen, los días laborables de cada mes y el calendario en PNG y PDF."),
    "calendario-laboral-2027-madrid": (
        "Calendario laboral Madrid {anio}: festivos, puentes y calendario para imprimir",
        "Los {total} festivos de la Comunidad de Madrid en {anio}, qué puentes salen, los días laborables de cada mes y el calendario en PDF y PNG para imprimir."),
    "calendario-laboral-2027-andalucia": (
        "Calendario laboral Andalucía {anio}: festivos por provincia, puentes y PDF",
        "Los {total} festivos de Andalucía en {anio}, las fiestas locales de cada municipio por provincia, los puentes del año y el calendario en PDF y PNG."),
}
# Prueba con grupo de control: estas URL pierden "(PDF)" en el título; el resto lo conserva (data/es/experimento-pdf-2027.json)
_EXP = json.loads((RAIZ / "data/es/experimento-pdf-2027.json").read_text(encoding="utf-8"))
SIN_PDF = set(_EXP["comunidades"]["sin_pdf"] + _EXP["municipios"]["sin_pdf"])


def titulo(d):
    propio = TITULOS_SEO.get(slug_url(d))
    if propio:
        return propio[0].format(**d)
    pdf = "" if slug_url(d) in SIN_PDF else " (PDF)"
    if es_mu(d):
        return f"Calendario laboral {d['anio']} {d['region']}{pdf}: fiestas locales y festivos"
    if d["clave"] == "ES":
        return f"Calendario laboral {d['anio']} en España: festivos nacionales y por comunidad"
    return f"Calendario laboral {d['anio']} {d['region']}{pdf}: festivos y puentes"


def meta_desc(d):
    propio = TITULOS_SEO.get(slug_url(d))
    if propio:
        return propio[1].format(**d)
    if es_mu(d):
        fx = " y el ".join(fecha_larga(x) for x in d["locales"])
        return (f"{d['region']} tiene {d['total']} festivos en {d['anio']}: {d['comunes_txt']}{',' if d.get('isla') else ''} y sus fiestas locales del "
                f"{fx}. Calendario en PDF para imprimir y puentes.")
    if d["clave"] == "ES":
        return (f"Los {d['total']} festivos nacionales comunes de {d['anio']} y los de cada comunidad, "
                f"con calendario para imprimir en PNG y PDF y calculadora de días laborables.")
    return (f"{d['region']} tiene {d['total']} festivos en {d['anio']} sin contar los locales. "
            f"Calendario en PDF para imprimir, puentes y calculadora de días laborables.")


def texto_respuesta(d):
    if es_mu(d):
        efe = d["locales_efectivos"]
        locs = f"{len(efe)} fiesta{'s' if len(efe) != 1 else ''} local{'es' if len(efe) != 1 else ''}, {frase_locales(d)}"
        extra = "".join(f" Su fiesta local del {fecha_larga(c['fecha'])} coincide con un festivo común ({c['comun']}), así que no suma un día más."
                        for c in d["coinciden"])
        return (f"{d['region']} tiene {d['total']} festivos laborales en {d['anio']}: {d['comunes_txt']}{',' if d.get('isla') else ''} y {locs}.{extra}",
                f"{d['entre_semana']} de esos festivos caen de lunes a viernes.")
    if d["clave"] == "ES":
        return (f"En {d['anio']} hay {d['total']} festivos nacionales comunes a toda España. "
                f"Cada comunidad completa su calendario con sus fiestas propias y cada municipio añade {d['locales_por_municipio']} locales.",
                f"Hasta un máximo de {d['maximo_legal']} fiestas laborales al año por municipio.")
    reparto = (f"{d['nacionales']} nacionales y {d['autonomicas']} autonómicos" if d["autonomicas"]
               else "todos de ámbito nacional")
    return (f"{d['region']} tiene {d['total']} festivos laborales en {d['anio']}: "
            f"{reparto}. Tu municipio suma {d['locales_por_municipio']} fiestas locales más.",
            f"{d['entre_semana']} de esos festivos caen de lunes a viernes.")


MES3 = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']


def resumen_anio(d):
    """Frase con datos propios de la region: fiestas propias, mes mas cargado y puentes."""
    propias = [f for f in d["fiestas"] if f["tipo"] == "autonómica"]
    maxfs = max(m["festivos_entre_semana"] for m in d["meses"])
    tops = [MESES[m["mes"] - 1] for m in d["meses"] if m["festivos_entre_semana"] == maxfs]
    pts = [p for p in d["puentes"] if p["tipo"] == "puente"]
    largos = [p for p in d["puentes"] if p["tipo"] == "largo"]
    mayor = max(d["puentes"], key=lambda p: p["dias"]) if d["puentes"] else None
    partes = []
    if es_mu(d):
        locs = [f for f in d["fiestas"] if f["tipo"] == "local"]
        sab = [f for f in locs if date.fromisoformat(f["fecha"]).weekday() == 5]
        ins = [f for f in d["fiestas"] if f["tipo"] == "insular"]
        suma = []
        if propias:
            suma.append(f"la fiesta regional del {fecha_larga(propias[0]['fecha'])} ({html.escape(propias[0]['nombre'])})")
        if ins:
            suma.append(f"la fiesta insular de {html.escape(d['isla'])} del {fecha_larga(ins[0]['fecha'])} ({html.escape(ins[0]['nombre'].replace(' (fiesta insular)', ''))})")
        intro = (f"Las fiestas locales de {html.escape(d['region'])} en {d['anio']} son" if len(locs) != 1
                 else f"La fiesta local de {html.escape(d['region'])} que añade un día libre en {d['anio']} es")
        partes.append(f"{intro} {html.escape(frase_locales(d))}"
                      + (f", y se {'suman' if len(locs) != 1 else 'suma'} a {' y a '.join(suma)}." if suma else "."))
        for c in d["coinciden"]:
            partes.append(f"La del {fecha_larga(c['fecha'])} ({html.escape(c['local'])}) cae el mismo día que un festivo común, "
                          f"{html.escape(c['comun'])}: el boletín la mantiene, pero no añade un día libre más.")
        for f in locs:
            x = f["fecha"]
            wd = date.fromisoformat(x).weekday()
            if wd == 5:
                partes.append(f"La del {fecha_larga(x)} cae en sábado: solo cambia el calendario de quien trabaja ese día.")
                continue
            pt = next((q for q in d["puentes"] if q["desde"] <= x <= q["hasta"]), None)
            if pt and pt["tipo"] == "largo":
                partes.append(f"La del {fecha_larga(x)} deja {pt['dias']} días seguidos sin trabajar, {rango(pt['desde'], pt['hasta'])}.")
            elif pt:
                partes.append(f"Con la del {fecha_larga(x)} hay puente si pides el {dia_fecha(pt['dia_puente'])}: {pt['dias']} días libres seguidos.")
            else:
                partes.append(f"La del {fecha_larga(x)} cae en {DIAS[wd]} y no forma puente con el fin de semana.")
        menos = d["laborables_region"] - d["laborables_anio"]
        if menos:
            partes.append(f"Sus fiestas locales le quitan {menos} día{'s' if menos != 1 else ''} laborable{'s' if menos != 1 else ''} al calendario común de {html.escape(d['base_txt'])}: "
                          f"{d['laborables_anio']} en lugar de {d['laborables_region']}.")
        propias = []
    elif propias:
        partes.append(f"Las fiestas propias de {html.escape(d['region'])} en {d['anio']} son: " + ", ".join(f"{fecha_larga(f['fecha'])} ({html.escape(f['nombre'])})" for f in propias) + ".")
    elif d["clave"] != "ES":
        partes.append(f"En {d['anio']}, {html.escape(d['region'])} no tiene fiestas autonómicas propias en día laborable: todos sus festivos son de ámbito nacional.")
    if len(tops) == 1:
        partes.append(f"{tops[0].capitalize()} es el mes con más festivos entre semana ({maxfs}).")
    else:
        lista = ", ".join(tops[:-1]) + " y " + tops[-1]
        partes.append(f"{lista.capitalize()} empatan como los meses con más festivos entre semana ({maxfs} cada uno).")
    if mayor:
        partes.append(f"Salen {len(largos)} fines de semana largos y {len(pts)} puentes posibles; el descanso más largo es de {mayor['dias']} días.")
    return "<p class=\"ch-resumen\">" + " ".join(partes) + "</p>"


def filas_festivos(d):
    out = []
    for f in d["fiestas"]:
        if es_mu(d) and f["tipo"] not in ("local", "insular"):
            continue  # los comunes van en una linea compacta (nota_region) y en el calendario
        x = date.fromisoformat(f["fecha"])
        c = {"nacional": "n", "local": "l"}.get(f["tipo"], "a")
        etq = {"nacional": "festivo nacional", "local": "solo en " + html.escape(d["region"])}.get(f["tipo"], "festivo autonómico")
        if f["tipo"] == "insular":
            etq = "en toda la isla de " + html.escape(d["isla"])
        out.append(f'<li><span class="ch-baldosa {c}"><b>{x.day}</b>{MES3[x.month - 1]}</span>'
                   f'<span class="ch-fx"><strong>{html.escape(f["nombre"])}</strong><em>{DIAS[x.weekday()]}{", " + etq if etq else ""}</em></span></li>')
    return "".join(out)


def nota_region(d, base, regiones):
    txt = _nota_region(d)
    if d.get("hubs") and not es_mu(d):
        links = ", ".join(f"<a href=\"@@URL:{h['slug']}@@\">{html.escape(h['titulo'])}</a> ({h['n']})" for h in d["hubs"])
        return txt + (f"<p class=\"ch-nota\">Las {d['locales_por_municipio']} fiestas locales de cada uno de los {d['hub']['n']} {'concellos' if d['clave'] == 'Galicia' else 'municipios'}, por provincia: {links}.</p>")
    if d.get("hub") and not es_mu(d):
        txt += (f"<p class=\"ch-nota\">Las {d['locales_por_municipio']} fiestas locales de cada uno de los {d['hub']['n']} municipios están en "
                f"<a href=\"@@URL:{d['hub']['slug']}@@\">{html.escape(d['hub']['titulo'])}</a>.</p>")
    return txt


def _nota_region(d):
    n = d["nota"]
    if es_mu(d):
        comunes = [f for f in d["fiestas"] if f["tipo"] not in ("local", "insular")]
        linea = ", ".join(fecha_larga(f["fecha"]) for f in comunes)
        return (f"<p class=\"ch-nota\">Además, los {len(comunes)} festivos comunes de {html.escape(d['comunidad_en'])}: {linea}. "
                f"Sus nombres están en el calendario y en el <a href=\"@@URL:calendario-laboral-{d['anio']}-{d['comunidad_slug']}@@\">calendario laboral de {html.escape(d['comunidad'])}</a>.</p>"
                f"<p class=\"ch-nota\">Las fiestas locales solo son festivas dentro del término municipal de {html.escape(d['region'])}. "
                f"Cuentan las del municipio donde está tu centro de trabajo, no las del lugar donde vives.</p>"
                + (f"<p class=\"ch-nota\">{html.escape(lista_y(d['gemelos']))} {'tienen' if len(d['gemelos']) > 1 else 'tiene'} las mismas fechas festivas en {d['anio']}, así que este calendario también {'les' if len(d['gemelos']) > 1 else 'le'} sirve.</p>" if d["gemelos"] else ""))
    if d["clave"] == "ES":
        return "<p class=\"ch-nota\">Las fiestas propias de cada comunidad están en el mosaico de comunidades, más abajo.</p>"
    if not n:
        return ""
    if "islas" in n:
        items = "".join(f"<li>{isla}: {fecha_larga(f)} ({html.escape(nom)})</li>" for isla, (f, nom) in n["islas"].items())
        return f"<p class=\"ch-nota\">Cada isla suma una fiesta insular. {html.escape(n['texto'])}</p><ul class=\"ch-islas\">{items}</ul>"
    return f"<p class=\"ch-nota\">{html.escape(n['texto'])}</p>"


def rango(a, b):
    x, y = date.fromisoformat(a), date.fromisoformat(b)
    if x.month == y.month:
        return f"del {x.day} al {y.day} de {MESES[y.month - 1]}"
    return f"del {fecha_larga(a)} al {fecha_larga(b)}"


def lista_puentes(d):
    if not d["puentes"]:
        return "<li>Ningún festivo se junta con un fin de semana este año.</li>"
    out = []
    puentes = d["puentes"]
    if es_mu(d):
        propios = {f["nombre"] for f in d["fiestas"] if f["tipo"] in ("local", "insular")}
        puentes = [p for p in d["puentes"] if propios & set(p["fiestas"])]
    for p in puentes:
        nombres = html.escape(", ".join("la fiesta local" if x == "Fiesta local" else x for x in p["fiestas"]))
        if p["tipo"] == "largo":
            out.append(f"<li><b class=\"ch-num\">{p['dias']}</b><span><strong>{rango(p['desde'], p['hasta']).capitalize()}</strong>{p['dias']} días seguidos sin trabajar por {nombres}.</span></li>")
        else:
            out.append(f"<li class=\"ch-pte\"><b class=\"ch-num\">{p['dias']}</b><span><strong>Puente: pide el {DIAS[date.fromisoformat(p['dia_puente']).weekday()]} {fecha_larga(p['dia_puente'])}</strong>y tienes libres {p['dias']} días seguidos, {rango(p['desde'], p['hasta'])}, por {nombres}.</span></li>")
    if es_mu(d):
        resto = len(d["puentes"]) - len(puentes)
        if not puentes:
            out.append(f"<li><span>Sus fiestas locales no forman puente ni fin de semana largo en {d['anio']}.</span></li>")
        if resto:
            out.append(f"<li><span>Los otros {resto} puentes y fines de semana largos del año son los de toda {html.escape(d['comunidad_en'])}: "
                       f"están en el <a href=\"@@URL:calendario-laboral-{d['anio']}-{d['comunidad_slug']}@@\">calendario laboral de {html.escape(d['comunidad'])}</a> "
                       f"y marcados en el calendario de esta página.</span></li>")
    return "".join(out)


def bloque_comparten(d):
    out = [f"<section class=\"ch-bloque\"><h2>Municipios con la misma fiesta local</h2><ul class=\"ch-difs\">"]
    for c in d["comparten"]:
        donde = f" de {html.escape(d['zona_txt'])}" if d.get("zona_txt") else ""
        if c["municipios"]:
            lista = ", ".join(f"<a href=\"@@URL:calendario-laboral-{d['anio']}-{s_}@@\">{html.escape(n)}</a>" if s_ else html.escape(n) for s_, n in c["municipios"])
            txt = f"También es fiesta local en {lista}{donde if donde else ''}."
        else:
            txt = f"Ningún otro municipio{donde or ' de ' + html.escape(d['comunidad_en'])} tiene fiesta local ese día."
        if c.get("fuera"):
            txt += (f" En el resto de {html.escape(d['comunidad_en'])} lo es en {c['fuera']} municipio{'s' if c['fuera'] != 1 else ''} más "
                    f"(están en el <a href=\"@@URL:{d['hub_slug']}@@\">listado de fiestas locales</a>).")
        out.append(f"<li><strong>{dia_fecha(c['fecha']).capitalize()}</strong><p>{txt}</p></li>")
    out.append("</ul></section>")
    return "".join(out)


def bloque_diferencias(d):
    if es_mu(d):
        return bloque_comparten(d)
    if not d["diferencias"]:
        return ""
    out = [f"<section class=\"ch-bloque\"><h2>Qué cambia respecto a las comunidades vecinas</h2><ul class=\"ch-difs\">"]
    for v in d["diferencias"]:
        aqui = ", ".join(f"{fecha_larga(f)} ({html.escape(n)})" for f, n in v["solo_aqui"]) or "ninguno"
        alli = ", ".join(f"{fecha_larga(f)} ({html.escape(n)})" for f, n in v["solo_alli"]) or "ninguno"
        out.append(f"<li><a href=\"@@URL:calendario-laboral-{d['anio']}-{v['slug']}@@\">{html.escape(v['vecina'])}</a>"
                   f"<p><span>Festivo aquí y laborable allí</span>{aqui}</p><p><span>Festivo allí y laborable aquí</span>{alli}</p></li>")
    out.append("</ul><p class=\"ch-nota\">Comparación de festivos nacionales y autonómicos; las fiestas locales de cada municipio pueden cambiarla.</p></section>")
    return "".join(out)


def filas_meses(d):
    out = []
    for m in d["meses"]:
        fs = m["festivos_entre_semana"]
        nota = f"{fs} festivo" + ("s" if fs != 1 else "") if fs else "sin festivos"
        if es_mu(d):
            nl = sum(1 for x in d["locales"] if int(x[5:7]) == m["mes"] and date.fromisoformat(x).weekday() < 5)
            if nl:
                nota += f", {'la fiesta local' if nl == 1 else 'las 2 fiestas locales'}" if fs > nl else (" (fiesta local)" if nl == 1 else " (las 2 fiestas locales)")
        out.append(f"<li><span>{MESES[m['mes'] - 1].capitalize()}</span><b>{m['laborables']}</b><em>{nota}</em></li>")
    return "".join(out)


def faq(d):
    reg, a = d["region"], d["anio"]
    primero = d["fiestas"][0]
    ultimo = d["fiestas"][-1]
    sab = d["en_sabado"]
    qs = [
        (f"¿Cuántos festivos hay en {reg} en {a}?",
         (f"{d['total']} comunes a toda España. Con las fiestas propias de cada comunidad suman entre {min(d['totales'].values())} "
          f"y {max(d['totales'].values())}" + "".join(f" ({r}, además, una fiesta insular en cada isla)" for r in d["con_islas"])
          + f", más {d['locales_por_municipio']} fiestas locales que fija cada municipio.")
         if d["clave"] == "ES" else
         f"{d['total']} entre nacionales y autonómicos, más {d['locales_por_municipio']} fiestas locales que fija cada municipio."),
        (f"¿Cuántos días laborables tiene {a} en {reg}?",
         f"{d['laborables_anio']} días de lunes a viernes, descontados los {d['entre_semana']} festivos que caen entre semana. Resta además los locales de tu municipio."),
        (f"¿Cuál es el primer y el último festivo de {a}?",
         f"El primero es el {fecha_larga(primero['fecha'])} ({primero['nombre']}) y el último el {fecha_larga(ultimo['fecha'])} ({ultimo['nombre']})."
         + (f" El {fecha_larga(sab[0])} cae en sábado." if sab else "")),
    ]
    propias = [f for f in d["fiestas"] if f["tipo"] == "autonómica"]
    if es_mu(d):
        a = d["locales"][0]
        b = d["locales"][-1]
        qs = [
            (f"¿Cuántos festivos hay en {reg} en {d['anio']}?",
             f"{d['total']}: {d['comunes_txt']}{',' if d.get('isla') else ''} y {len(d['locales_efectivos'])} de fiesta local."
             + (" Una de sus fiestas locales coincide con un festivo común." if d["coinciden"] else "")),
            (f"¿Cuáles son las fiestas locales de {reg} en {d['anio']}?",
             f"{frase_locales(d)[:1].upper() + frase_locales(d)[1:]}" + "".join(f", además del {fecha_larga(c['fecha'])} ({c['local']}), que coincide con un festivo común" for c in d["coinciden"])
             + f", según el {d['fuente_local']['boletin']}."),
            (f"¿Cuántos días laborables tiene {d['anio']} en {reg}?",
             f"{d['laborables_anio']} días de lunes a viernes, ya descontados los {d['entre_semana']} festivos que caen entre semana, locales incluidos."),
            (f"¿Me corresponden las fiestas locales de {reg} si vivo en otro municipio?",
             f"Depende de dónde trabajes: se aplican las del municipio donde está tu centro de trabajo. Si trabajas en {reg}, libras {frase_locales(d, False)}."),
        ]
        h = "".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(r)}</p></details>" for q, r in qs)
        return h, qs
    if d["clave"] != "ES":
        if propias:
            r = "Además de los nacionales, " + reg + " celebra " + "; ".join(f"el {fecha_larga(f['fecha'])}, {f['nombre']} ({DIAS[date.fromisoformat(f['fecha']).weekday()]})" for f in propias) + "."
        else:
            r = f"En {a} no tiene fiestas autonómicas propias en día laborable: sus {d['total']} festivos son de ámbito nacional."
        qs.append((f"¿Qué festivos propios tiene {reg} en {a}?", r))
    h = "".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(r)}</p></details>" for q, r in qs)
    return h, qs


def jsonld(d, qs, url):
    return json.dumps([
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in qs]},
        {"@context": "https://schema.org", "@type": "Dataset", "name": titulo(d), "description": meta_desc(d),
         "url": url, "isBasedOn": [d["fuente"]["url"], d["fuente_local"]["url"]] if d.get("fuente_local") else d["fuente"]["url"],
         "temporalCoverage": f"{d['anio']}-01-01/{d['anio']}-12-31",
         "spatialCoverage": {"@type": "Place", "name": d["region"] + (f", {d['comunidad']}" if d.get("comunidad") else "")},
         "isAccessibleForFree": True, "license": f"{d['sitio']}/aviso-legal/",
         "creator": {"@type": "Organization", "name": "Calendario Hoy", "url": d["sitio"]},
         "distribution": [{"@type": "DataDownload", "encodingFormat": "image/png", "contentUrl": f"{d['assets']}/img/{slug_url(d)}.png"},
                          {"@type": "DataDownload", "encodingFormat": "application/pdf", "contentUrl": f"{d['assets']}/img/{slug_url(d)}.pdf"}]},
    ], ensure_ascii=False).replace("</", "<\\/")


def enlaces_vecinos(d, regiones):
    """Mosaico de azulejos: cada comunidad con su fiesta propia y su total."""
    if es_mu(d):
        a = d["anio"]
        items = [f"<li><a href=\"@@URL:calendario-laboral-{a}-{d['comunidad_slug']}@@\"><span>{html.escape(d['comunidad'])}</span>"
                 f"<small>Los festivos comunes a toda la región</small><b>{d['regionales']} festivos</b></a></li>",
                 f"<li><a href=\"@@URL:{d['hub_slug']}@@\"><span>Todos los municipios</span>"
                 f"<small>Las fiestas locales de cada municipio</small><b>Ver la lista</b></a></li>"]
        for v in d["mosaico"]:
            fx = " y ".join(fecha_larga(x) for x in v["fechas"])
            b = ("Comparte el " + fecha_larga(v["comunes"][0])) if v["comunes"] else "Otras fechas"
            items.append(f"<li><a href=\"@@URL:calendario-laboral-{a}-{v['slug']}@@\"><span>{html.escape(v['nombre'])}</span><small>{fx}</small><b>{b}</b></a></li>")
        return "".join(items)
    por_slug = {r["slug"]: r for r in regiones.values()}
    slugs = list(por_slug) if d["clave"] == "ES" else d["vecinos"]
    items = [] if d["clave"] == "ES" else [f"<li><a href=\"@@URL:calendario-laboral-{d['anio']}-espana@@\"><span>Toda España</span><small>Los festivos comunes a todas las comunidades</small><b>{d['totales_es']} festivos</b></a></li>"]
    for s_ in slugs:
        pr = d["propias_slug"][s_]
        if pr and d["clave"] == "ES":
            fiesta = "; ".join(f"{fecha_larga(x[0])}, {html.escape(x[1])}" for x in pr)
        elif pr:
            fiesta = f"{fecha_larga(pr[0][0])}, {html.escape(pr[0][1])}" + (f", y {len(pr) - 1} más" if len(pr) > 1 else "")
        else:
            fiesta = "Sin fiesta propia en día laborable"
        items.append(f"<li><a href=\"@@URL:calendario-laboral-{d['anio']}-{s_}@@\"><span>{html.escape(por_slug[s_]['nombre'])}</span><small>{fiesta}</small><b>{d['totales'][s_]} festivos</b></a></li>")
    return "".join(items)


COBALTO, TINTA, OCRE, VERDE, GRIS, CAL, LOZA, JUNTA = (27, 58, 158), (19, 32, 58), (226, 162, 58), (47, 125, 91), (86, 98, 119), (232, 237, 245), (255, 255, 255), (211, 219, 232)
# Paleta azulejo v2 (igual que plantillas/estilo.css): fondo de cada tipo de festivo y su texto
N_BG, N_TX, A_BG, A_TX, L_BG, L_TX = COBALTO, (255, 255, 255), (241, 193, 106), (74, 42, 0), (158, 211, 180), (15, 62, 39)
VIDRIO = (248, 249, 252)
FUENTES = RAIZ / "fonts"


def fuente(nombre, px, peso=None):
    f = ImageFont.truetype(str(FUENTES / nombre), px)
    if peso:
        f.set_variation_by_name(peso)
    return f


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def azulejo(g, x, y, t, *_):
    """Azulejo pintado: cuartos de circulo en las esquinas, flor de cuatro petalos y botones ocre (mismo dibujo que la web)."""
    k = t / 48
    g.rectangle((x, y, x + t, y + t), fill=VIDRIO)
    r = 11 * k
    for cx, cy in ((x, y), (x + t, y), (x, y + t), (x + t, y + t)):
        g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=COBALTO)
    m = t / 2
    for dx, dy, rx, ry in ((0, -10.5, 4.2, 7.5), (0, 10.5, 4.2, 7.5), (-10.5, 0, 7.5, 4.2), (10.5, 0, 7.5, 4.2)):
        cx, cy = x + m + dx * k, y + m + dy * k
        g.ellipse((cx - rx * k, cy - ry * k, cx + rx * k, cy + ry * k), fill=COBALTO)
    for dx, dy in ((-10, -10), (10, -10), (-10, 10), (10, 10)):
        cx, cy = x + m + dx * k, y + m + dy * k
        g.ellipse((cx - 1.6 * k, cy - 1.6 * k, cx + 1.6 * k, cy + 1.6 * k), fill=OCRE)
    g.ellipse((x + m - 4.6 * k, y + m - 4.6 * k, x + m + 4.6 * k, y + m + 4.6 * k), fill=OCRE)
    g.ellipse((x + m - 1.8 * k, y + m - 1.8 * k, x + m + 1.8 * k, y + m + 1.8 * k), fill=VIDRIO)
    g.rectangle((x, y, x + t, y + t), outline=(201, 211, 230), width=max(1, int(k)))


IMG_VERSION = "3"  # 3: azulejo v2 (dic 2026); 2: paleta suave (nov 2026)
# IMG_VERSION anterior = "1"  # subir si cambia el diseno de la imagen
_HUELLAS = None


def dibujar(d, ruta_png, ruta_pdf, colores=None):
    """Solo redibuja si cambian los datos que salen en la imagen: evita subir miles de PNG identicos cada dia."""
    global _HUELLAS
    import hashlib
    ruta_h = ruta_png.parent / "huellas.json"
    if _HUELLAS is None:
        _HUELLAS = json.loads(ruta_h.read_text()) if ruta_h.exists() else {}
    datos = [IMG_VERSION, d["anio"], d["region"], d.get("comunidad"), d["total"], d["fuente"].get("boe"), d["fuente"].get("id"),
             (d.get("fuente_local") or {}).get("boletin"), [[f["fecha"], f["tipo"]] for f in d["fiestas"]]]
    h = hashlib.sha1(json.dumps(datos, ensure_ascii=False).encode()).hexdigest()[:16]
    if _HUELLAS.get(ruta_png.name) == h and ruta_png.exists() and ruta_pdf.exists():
        return
    _dibujar(d, ruta_png, ruta_pdf, colores)
    _HUELLAS[ruta_png.name] = h
    ruta_h.write_text(json.dumps(_HUELLAS, sort_keys=True, indent=0))


def _dibujar(d, ruta_png, ruta_pdf, colores=None):
    S = 2
    W, H = 1240 * S, 1754 * S
    im = Image.new("RGB", (W, H), LOZA)
    g = ImageDraw.Draw(im)
    serif = lambda px: fuente("YoungSerif-Regular.ttf", px * S)
    _sans = {"Regular": "FiraSans-Regular.ttf", "Medium": "FiraSans-Medium.ttf", "SemiBold": "FiraSans-SemiBold.ttf", "Bold": "FiraSans-SemiBold.ttf"}
    sans = lambda px, p="Regular": fuente(_sans[p], px * S)
    # Friso de azulejos y banda de cobalto
    t = 64 * S
    for i in range(W // t + 1):
        azulejo(g, i * t, 0, t)
    banda = 360 * S
    g.rectangle((0, t, W, banda), fill=COBALTO)
    g.rectangle((0, t, W, t + 4 * S), fill=(19, 43, 120))
    g.text((70 * S, 92 * S), str(d["anio"]), font=serif(140), fill=LOZA)
    g.text((74 * S, 262 * S), "Calendario laboral" + (f", {d['comunidad']}" if d.get("comunidad") else ""), font=sans(28, "Medium"), fill=(200, 211, 242))
    g.text((74 * S, 318 * S), d["region"], font=sans(40, "SemiBold"), fill=LOZA, anchor="lm")
    # Ficha con el total: baldosa blanca con sombra ocre
    fx, fy, fw, fh = 940 * S, 104 * S, 230 * S, 210 * S
    g.rectangle((fx + 12 * S, fy + 12 * S, fx + fw + 12 * S, fy + fh + 12 * S), fill=OCRE)
    g.rectangle((fx, fy, fx + fw, fy + fh), fill=LOZA)
    g.text((fx + fw / 2, fy + 92 * S), str(d["total"]), font=serif(116), fill=COBALTO, anchor="mm")
    g.text((fx + fw / 2, fy + 162 * S), "festivos", font=sans(28, "SemiBold"), fill=TINTA, anchor="mm")
    g.text((fx + fw / 2, fy + 190 * S), "con los locales" if d.get("comunidad") else "sin contar locales", font=sans(18), fill=GRIS, anchor="mm")
    # Meses
    tipos = {f["fecha"]: f["tipo"] for f in d["fiestas"]}
    cw, ch, gx, gy = 350 * S, 280 * S, 45 * S, 18 * S
    x_ini, y_ini = 70 * S, 410 * S
    paso, alto = 48 * S, 34 * S
    for m in range(12):
        x0, y0 = x_ini + (m % 3) * (cw + gx), y_ini + (m // 3) * (ch + gy)
        g.text((x0, y0), MESES[m].capitalize(), font=serif(32), fill=COBALTO)
        for i, ini in enumerate("LMXJVSD"):
            g.text((x0 + i * paso + paso / 2, y0 + 62 * S), ini, font=sans(17, "SemiBold"), fill=GRIS, anchor="mm")
        primero = date(d["anio"], m + 1, 1).weekday()
        for dia in range(1, calendar.monthrange(d["anio"], m + 1)[1] + 1):
            pos = primero + dia - 1
            cx, cy = x0 + (pos % 7) * paso, y0 + 80 * S + (pos // 7) * alto
            iso = date(d["anio"], m + 1, dia).isoformat()
            tp = tipos.get(iso)
            caja = (cx + 3 * S, cy + 2 * S, cx + paso - 3 * S, cy + alto - 2 * S)
            fondo = {"nacional": N_BG, "autonómica": A_BG, "insular": A_BG, "local": L_BG}.get(tp)
            if fondo:
                g.rounded_rectangle(caja, 3 * S, fill=fondo)
                sombra = tuple(max(0, int(c * .78)) for c in fondo)
                g.rectangle((caja[0] + 2 * S, caja[3] - 3 * S, caja[2] - 2 * S, caja[3]), fill=sombra)
                color = {"nacional": N_TX, "local": L_TX}.get(tp, A_TX)
                fnt = sans(19, "SemiBold")
            elif pos % 7 > 4:
                g.rounded_rectangle(caja, 3 * S, fill=CAL)
                color, fnt = GRIS, sans(19)
            else:
                color, fnt = TINTA, sans(19, "Medium")
            g.text((cx + paso / 2, cy + alto / 2 - 1 * S), str(dia), font=fnt, fill=color, anchor="mm")
    # Pie: leyenda, casillas para las fiestas locales y fuente
    yl = H - 168 * S
    g.line((70 * S, yl - 24 * S, W - 70 * S, yl - 24 * S), fill=JUNTA, width=2 * S)
    items = (("Festivo nacional", N_BG), ("Festivo autonómico", A_BG)) + ((("Fiesta local", L_BG),) if d.get("comunidad") else ())
    x = 70 * S
    for txt, col in items:
        g.rounded_rectangle((x, yl, x + 34 * S, yl + 26 * S), 3 * S, fill=col)
        g.text((x + 46 * S, yl + 13 * S), txt, font=sans(20, "Medium"), fill=TINTA, anchor="lm")
        x += 300 * S
    if not d.get("comunidad"):
        g.text((x, yl + 13 * S), "Mis fiestas locales", font=sans(20, "Medium"), fill=TINTA, anchor="lm")
        for k in range(2):
            bx = x + 200 * S + k * 70 * S
            g.rounded_rectangle((bx, yl - 4 * S, bx + 52 * S, yl + 30 * S), 3 * S, outline=L_TX, width=3 * S)
    fte = f"Fuente: {d['fuente']['boe']} ({d['fuente']['id']})"
    if d.get("fuente_local"):
        fte = f"Fuentes: {d['fuente']['boe']} y {d['fuente_local']['boletin']}"
    g.text((70 * S, H - 92 * S), fte, font=sans(18), fill=GRIS, anchor="lm")
    g.text((W - 70 * S, H - 92 * S), "calendariohoy.com", font=serif(26), fill=TINTA, anchor="rm")
    tp_ = 32 * S
    for i in range(W // tp_ + 1):
        azulejo(g, i * tp_, H - tp_, tp_)
    final = im.resize((W // S, H // S), Image.LANCZOS)
    final.quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(ruta_png, optimize=True)
    final.save(ruta_pdf, "PDF", resolution=150)


def numeros_permitidos(d):
    """Todas las cifras que la pagina puede mostrar, derivadas de la ficha."""
    s = set()

    def rec(x):
        if isinstance(x, dict):
            for v in x.values():
                rec(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                rec(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            s.add(str(x))
        elif isinstance(x, str):
            for n in re.findall(r"\d+", x):
                s.add(str(int(n)))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x):
                a, m, dd = x.split("-")
                s.update({str(int(m)), str(int(dd)), m, dd})
    rec(d)
    return sorted(s, key=lambda v: (len(v), v))


def franja(cols):
    cols = [c if c.upper() != "#FFFFFF" else "#E3E7EE" for c in cols]
    n = len(cols)
    return "linear-gradient(90deg," + ",".join(f"{c} {round(i * 100 / n)}% {round((i + 1) * 100 / n)}%" for i, c in enumerate(cols)) + ")"


def render(plantilla, valores):
    return re.sub(r"\{([a-z_0-9]+)\}", lambda m: str(valores[m.group(1)]) if m.group(1) in valores else m.group(0), plantilla)


def sin_tildes(t):
    import unicodedata
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()


def datos_hub(base, cfg, regiones, loc, datos_mu, igual=None):
    """Listado de las fiestas locales de todos los municipios de una comunidad."""
    anio = loc["anio"]
    reg = datos_region(base, loc["region_clave"], cfg, regiones)
    igual = igual or {}
    con_pag = set(loc.get("con_pagina") or [m["slug"] for m in loc.get("todos", loc["municipios"])])
    munis = [{"slug": m["slug"], "nombre": nombre_pag(m), "fechas": m["fechas"],
              "pagina": igual.get(m["slug"], m["slug"]) if (m["slug"] in con_pag or m["slug"] in igual) else None, "isla": m.get("zona") or m.get("isla") or "",
              "igual_que": nombre_pag(next(o for o in loc.get("todos", loc["municipios"]) if o["slug"] == igual[m["slug"]])) if m["slug"] in igual else ""}
             for m in loc["municipios"]]
    cuenta = {}
    for m in munis:
        for x in m["fechas"]:
            cuenta.setdefault(x, []).append(m["nombre"])
    repetidas = sorted(([x, v] for x, v in cuenta.items() if len(v) >= 3), key=lambda t: (-len(t[1]), t[0]))
    por_mes = [{"mes": k, "fiestas": sum(1 for m in munis for x in m["fechas"] if int(x[5:7]) == k)} for k in range(1, 13)]
    sabado = [[x, v] for x, v in sorted(cuenta.items()) if date.fromisoformat(x).weekday() == 5]
    slug = loc.get("hub_slug") or hub_slug(loc)
    nombre = loc["region_nombre"]
    en = loc.get("region_en", "la " + nombre)
    totales = {}
    for dm in datos_mu:
        totales.setdefault(dm["total"], []).append(dm["region"])
    return {
        "region_en": en, "insular": any(m.get("isla") for m in loc["municipios"]), "totales_mu": totales,
        "anio": anio, "clave": "HUB:" + loc["region_slug"], "slug": slug, "region": nombre, "comunidad_slug": loc["region_slug"],
        "titulo": f"Fiestas locales {anio} en {en}: los {len(munis)} municipios",
        "meta_descripcion": f"Las 2 fiestas locales de {anio} de cada uno de los {len(munis)} municipios de {en}, con buscador y enlace al calendario laboral de cada municipio.",
        "municipios": munis, "n": len(munis), "regionales": reg["total"], "fiestas": reg["fiestas"], "locales_por_municipio": 2,
        "fechas_distintas": len(cuenta), "repetidas": repetidas, "repetidas_n": [len(v) for _, v in repetidas], "por_mes": por_mes, "en_sabado": sabado,
        "fuente": reg["fuente"], "fuente_local": loc["fuente"], "sitio": cfg["sitio"], "assets": cfg["assets"],
        "miga": [[f"calendario-laboral-{anio}-{loc['region_slug']}", nombre], [None, f"Fiestas locales {anio}"]],
        "destacados": loc["destacados"],
        "todos_mu": [{"slug": o["slug"], "nombre": nombre_pag(o), "fechas": o["fechas"]} for o in loc.get("todos", loc["municipios"])],
    }


def valores_hub(d, cfg):
    a, nom, en = d["anio"], d["region"], d["region_en"]
    filas = "".join(f'<li data-n="{sin_tildes(m["nombre"] + " " + m["isla"])}">' + (f'<a href="@@URL:calendario-laboral-{a}-{m["pagina"]}@@">{html.escape(m["nombre"])}</a>' if m["pagina"] else f'<b>{html.escape(m["nombre"])}</b>')
                    + f'<span>{dia_fecha(m["fechas"][0])} y {dia_fecha(m["fechas"][1])}'
                    + (f'. Mismas fechas festivas que {html.escape(m["igual_que"])}' if m["igual_que"] else "") + '</span>'
                    + (f'<em>{html.escape(m["isla"])}</em>' if m["isla"] and len({x["isla"] for x in d["municipios"]}) > 1 else "") + '</li>' for m in d["municipios"])
    tot = d["totales_mu"]
    normal = max(tot, key=lambda k: len(tot[k]))
    excep = "".join(f" {', '.join(v[:-1]) + ' y ' + v[-1] if len(v) > 1 else v[0]} {'tienen' if len(v) > 1 else 'tiene'} {k}, porque una de sus fiestas locales coincide con un festivo común."
                    for k, v in sorted(tot.items()) if k != normal)
    comunes = f"los {d['regionales']} festivos de toda la comunidad" + (" y a la fiesta de su isla" if d["insular"] else "")
    rep = "".join(f"<li><b class=\"ch-num\">{len(v)}</b><span><strong>{dia_fecha(x).capitalize()}</strong>{html.escape(', '.join(v))}.</span></li>"
                  for x, v in d["repetidas"])
    meses = "".join(f"<li><span>{MESES[m['mes'] - 1].capitalize()}</span><b>{m['fiestas']}</b><em>{'fiesta local' if m['fiestas'] == 1 else 'fiestas locales'}</em></li>"
                    for m in d["por_mes"])
    top = d["repetidas"][0]
    sab = d["en_sabado"]
    qs = [
        (f"¿Cuántas fiestas locales tiene cada municipio de {en} en {a}?",
         f"{d['locales_por_municipio']}. Se suman a {comunes}, así que {'casi todos tienen' if excep else 'cada municipio tiene'} {normal} festivos en total.{excep}"),
        (f"¿Qué día es fiesta local en más municipios de {en}?",
         f"El {dia_fecha(top[0])}, que es fiesta local en {len(top[1])} municipios: {', '.join(top[1])}."),
        (f"¿Hay fiestas locales en sábado en {a}?",
         ("Sí: " + "; ".join(f"el {dia_fecha(x)} en {' y '.join(v)}" for x, v in sab) + ". Solo afectan a quien trabaja ese sábado.") if sab
         else "No, todas caen de lunes a viernes."),
        ("¿Dónde se publican las fiestas locales?",
         f"En el {d['fuente_local']['boletin']}: {d['fuente_local']['titulo']} ({d['fuente_local']['id']})."),
    ]
    faq_html = "".join(f"<details><summary>{html.escape(q)}</summary><p>{html.escape(r)}</p></details>" for q, r in qs)
    ld = json.dumps([
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in qs]},
        {"@context": "https://schema.org", "@type": "Dataset", "name": d["titulo"], "description": d["meta_descripcion"],
         "url": f"@@URL:{d['slug']}@@", "isBasedOn": [d["fuente_local"]["url"], d["fuente"]["url"]],
         "temporalCoverage": f"{a}-01-01/{a}-12-31", "spatialCoverage": {"@type": "Place", "name": nom}, "isAccessibleForFree": True,
         "license": f"{d['sitio']}/aviso-legal/",
         "creator": {"@type": "Organization", "name": "Calendario Hoy", "url": d["sitio"]}},
    ], ensure_ascii=False).replace("</", "<\\/")
    por_slug = {m["slug"]: m for m in d.get("todos_mu") or d["municipios"]}
    mos = [f"<li><a href=\"@@URL:calendario-laboral-{a}-{d['comunidad_slug']}@@\"><span>{html.escape(nom)}</span><small>Calendario laboral de toda la comunidad</small><b>{d['regionales']} festivos</b></a></li>"]
    for s_ in d["destacados"]:
        m = por_slug[s_]
        mos.append(f"<li><a href=\"@@URL:calendario-laboral-{a}-{s_}@@\"><span>{html.escape(m['nombre'])}</span><small>{fecha_larga(m['fechas'][0])} y {fecha_larga(m['fechas'][1])}</small><b>Ver su calendario</b></a></li>")
    fl, fb = d["fuente_local"], d["fuente"]
    return {
        "anio": a, "region": html.escape(nom), "region_en": html.escape(en), "n": d["n"], "regionales": d["regionales"], "fechas_distintas": d["fechas_distintas"],
        "locales_por_municipio": d["locales_por_municipio"],
        "respuesta": html.escape(f"Cada municipio de {en} tiene {d['locales_por_municipio']} fiestas locales en {a}, que se suman a {comunes}. Busca el tuyo en la lista."),
        "filas": filas, "repetidas": rep, "meses": meses, "faq_html": faq_html, "jsonld": ld, "mosaico": "".join(mos),
        "pie": (f"fiestas locales, <a href=\"{fl['url']}\" rel=\"noopener\">{html.escape(fl['titulo'])}</a> ({fl['boletin']}, {fl['id']}); "
                f"festivos nacionales y regionales, <a href=\"{fb['url']}\" rel=\"noopener\">{html.escape(fb['titulo'])}</a> ({fb['boe']})."),
        "sitio": cfg["sitio"],
        "datos_js": json.dumps({"anio": a, "f": sorted({x for m in d["municipios"] for x in m["fechas"]})}, separators=(",", ":")),
    }


def hub_slug(loc, zona=None):
    if zona:
        return f"fiestas-locales-{loc['anio']}-{loc.get('zona_tipo', 'isla')}-de-{slug_txt(zona)}"
    return f"fiestas-locales-{loc['anio']}-{slug_region(loc)}"


def slug_txt(t):
    import re
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes(t)).strip("-")


def zonas_hub(loc):
    """Comunidades con muchos municipios: un listado por provincia para que cada pagina sea manejable."""
    if not loc.get("hub_por_zona"):
        return []
    return sorted({m["zona"] for m in loc["municipios"]})


def slug_region(loc):
    return "region-de-" + loc["region_slug"] if loc["region_slug"] == "murcia" else loc["region_slug"]


MODOS_REGION = ('<div class="ch-modos" role="radiogroup" aria-label="Qué marcar al tocar un día"><button type="button" class="ch-modo" data-m="l" role="radio" aria-checked="true"><i class="l"></i>Mis 2 fiestas locales</button>'
                '<button type="button" class="ch-modo" data-m="v" role="radio" aria-checked="false"><i class="v"></i>Mis vacaciones</button></div>')
MODOS_MUNI = ('<div class="ch-modos" role="radiogroup" aria-label="Qué marcar al tocar un día"><button type="button" class="ch-modo" data-m="v" role="radio" aria-checked="true"><i class="v"></i>Mis vacaciones</button></div>')


def valores_pagina(d, cfg, regiones, clave):
    anio = d["anio"]
    slug = slug_url(d)
    mu = es_mu(d)
    faq_html, qs = faq(d)
    resp, sub = texto_respuesta(d)
    colores = (regiones.get(clave) or {}).get("colores") or ["#AA151B", "#F1BF00", "#AA151B"]
    if clave == "ES":
        etq_total, etq_lab, tit_mos = "festivos comunes a toda España", "días laborables contando solo los festivos comunes", f"Festivos propios de cada comunidad en {anio}"
    elif mu:
        etq_total, etq_lab, tit_mos = "festivos con los locales", f"días laborables en {html.escape(d['region'])}", f"Otros municipios de {html.escape(d['comunidad_en'])}"
    else:
        etq_total, etq_lab, tit_mos = "festivos nacionales y autonómicos", "días laborables, sin contar las fiestas locales", f"Calendario laboral {anio} de otras comunidades"
    pie = f'<a href="{d["fuente"]["url"]}" rel="noopener">{html.escape(d["fuente"]["titulo"])}</a> ({d["fuente"]["boe"]})'
    if mu:
        fl = d["fuente_local"]
        pie = (f"festivos nacionales y regionales, <a href=\"{d['fuente']['url']}\" rel=\"noopener\">{d['fuente']['boe']}</a>; "
               f"fiestas locales, <a href=\"{fl['url']}\" rel=\"noopener\">{fl['boletin']}</a> ({fl['id']}).")
        pie_extra = ""
    else:
        pie += "."
        pie_extra = " Las fiestas locales de cada municipio las publica su comunidad autónoma o su provincia."
    return {
        "template_version": TEMPLATE_VERSION, "anio": anio, "total": d["total"], "slug": slug, "entre_semana": d["entre_semana"],
        "titulo_mosaico": tit_mos, "etq_total": etq_total, "etq_laborables": etq_lab,
        "franja": franja(colores), "region": html.escape(d["region"]),
        "respuesta": html.escape(resp), "subrespuesta": html.escape(sub),
        "img_png": f"{cfg['assets']}/img/{slug}.png", "img_pdf": f"{cfg['assets']}/img/{slug}.pdf",
        "img_alt": html.escape(f"Calendario laboral {anio} de {d['region']} con los festivos marcados, para imprimir"),
        "proximo_txt": "", "laborables_anio": d["laborables_anio"],
        "filas_festivos": filas_festivos(d), "nota_region": nota_region(d, None, regiones),
        "lista_puentes": lista_puentes(d), "resumen": resumen_anio(d), "diferencias": bloque_diferencias(d), "filas_meses": filas_meses(d),
        "faq_html": faq_html, "enlaces_vecinos": enlaces_vecinos(d, regiones),
        "pie_fuente": pie + pie_extra, "sitio": cfg["sitio"], "jsonld": jsonld(d, qs, f"@@URL:{slug}@@"),
        "leyenda_extra": '<li><i class="l"></i>Fiesta local</li>' if mu else "",
        "modos": MODOS_MUNI if mu else MODOS_REGION,
        "calc_txt": f"con las fiestas locales de {html.escape(d['region'])} ya descontadas" if mu else "sin contar las fiestas locales",
        "datos_js": json.dumps({"anio": anio, "r": d["slug"], "f": [f["fecha"] for f in d["fiestas"]], "n": [f["nombre"] for f in d["fiestas"]],
                                "t": [{"nacional": 1, "local": 2}.get(f["tipo"], 0) for f in d["fiestas"]],
                                "mu": 1 if mu else 0, "mn": d["region"] if mu else "", "cfg": cfg["assets"] + "/config.json"},
                               ensure_ascii=False, separators=(",", ":")),
    }


def fila_cola(d, slug, tipo_, prioridad):
    return {"slug": slug, "titulo": d["titulo"], "meta_descripcion": d["meta_descripcion"], "tipo": tipo_,
            "seccion": "laboral", "anio": d["anio"], "region": d["region"], "prioridad": prioridad,
            "template_version": TEMPLATE_VERSION, "estado": "pendiente",
            "clave_duplicado": f"laboral|{d['anio']}|{d.get('clave_slug', d['slug'])}", "url_publicada": "", "post_id": "",
            "intentos": 0, "ultimo_error": "", "fecha_publicacion": "", "enlaces_pendientes": 0}


def guardar(d, slug, html_txt):
    (OUT / "html" / f"{slug}.html").write_text(html_txt, encoding="utf-8")
    d["permitidos"] = numeros_permitidos(d)
    (OUT / "fichas" / f"{slug}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    anio = int(sys.argv[1]) if len(sys.argv) > 1 else 2027
    base = json.loads((RAIZ / f"data/es/festivos-{anio}.json").read_text(encoding="utf-8"))
    regiones = json.loads((RAIZ / "data/es/regiones.json").read_text(encoding="utf-8"))
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    locs = [json.loads(x.read_text(encoding="utf-8")) for x in sorted((RAIZ / "data/es").glob(f"locales-{anio}-*.json"))]
    loc_de = {l["region_clave"]: l for l in locs}
    plantilla = (RAIZ / "plantillas/entrada.html").read_text(encoding="utf-8")
    p_hub = (RAIZ / "plantillas/locales.html").read_text(encoding="utf-8")
    for sub in ("html", "fichas"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    IMG.mkdir(parents=True, exist_ok=True)
    (RAIZ / "docs" / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    cola = []
    for prioridad, clave in enumerate(["ES"] + list(regiones)):
        d = datos_region(base, clave, cfg, regiones)
        loc = loc_de.get(clave)
        if loc and zonas_hub(loc):
            d["hubs"] = [{"slug": hub_slug(loc, z), "titulo": f"provincia de {z}", "n": sum(m["zona"] == z for m in loc["municipios"])} for z in zonas_hub(loc)]
            d["hub"] = {"slug": d["hubs"][0]["slug"], "n": len(loc["municipios"]), "titulo": ""}
        elif loc:
            d["hub"] = {"slug": hub_slug(loc), "n": len(loc["municipios"]), "titulo": f"Fiestas locales {anio} en {loc.get('region_en', 'la ' + loc['region_nombre'])}"}
        slug = slug_url(d)
        dibujar(d, IMG / f"{slug}.png", IMG / f"{slug}.pdf")
        d["titulo"], d["meta_descripcion"] = titulo(d), meta_desc(d)
        guardar(d, slug, render(plantilla, valores_pagina(d, cfg, regiones, clave)))
        cola.append(fila_cola(d, slug, "pagina_indice" if clave == "ES" else "entrada", 100 - prioridad if clave == "ES" else 50))
    retirados = {}
    for loc in locs:
        datos_mu, vistos, sin_pagina, igual = [], {}, set(), {}
        solo_lista = {m["slug"] for m in loc["municipios"]} - set(loc["con_pagina"]) if loc.get("con_pagina") else set()
        for m in loc["municipios"]:
            if m["slug"] in solo_lista:  # comunidades muy grandes: pagina propia solo para las ciudades con busquedas; el resto va en el listado
                sin_pagina.add(m["slug"])
                if loc.get("agrupar", {}).get(m["slug"]) in loc["con_pagina"]:  # mismas fechas que una ciudad con pagina: se enlaza a ella
                    igual[m["slug"]] = loc["agrupar"][m["slug"]]
                continue
            if m["slug"] in loc.get("agrupar", {}):  # mismas fechas e isla que otro: se enlaza a la pagina elegida
                sin_pagina.add(m["slug"])
                igual[m["slug"]] = loc["agrupar"][m["slug"]]
                continue
            k = (tuple(sorted(m["fechas"])), m.get("isla"), tuple(m.get("nombres") or ()))
            if k in vistos:  # mismas fechas que otro municipio: su pagina seria un duplicado
                sin_pagina.add(m["slug"])
                igual[m["slug"]] = vistos[k]
            else:
                vistos[k] = m["slug"]
        for m in loc["municipios"]:
            if m["slug"] in sin_pagina:
                continue
            d = datos_municipio(base, cfg, regiones, loc, m, sin_pagina)
            d["hub_slug"] = hub_slug(loc, m.get("zona")) if zonas_hub(loc) else hub_slug(loc)
            slug = slug_url(d)
            dibujar(d, IMG / f"{slug}.png", IMG / f"{slug}.pdf")
            d["titulo"], d["meta_descripcion"] = titulo(d), meta_desc(d)
            guardar(d, slug, render(plantilla, valores_pagina(d, cfg, regiones, loc["region_clave"])))
            cola.append(fila_cola(d, slug, "municipio", 40))
            datos_mu.append(d)
        for m in loc["municipios"]:  # URLs de municipios sin pagina propia: sitio.py las redirige (si ya existian) a la pagina igual o al listado
            if m["slug"] in sin_pagina:
                dest = igual.get(m["slug"])
                retirados[f"calendario-laboral-{loc['anio']}-{m['slug']}"] = (f"calendario-laboral-{loc['anio']}-{dest}" if dest and dest not in sin_pagina
                                                                               else hub_slug(loc, m.get("zona")) if zonas_hub(loc) else hub_slug(loc))
        partes = [(None, loc)]
        if zonas_hub(loc):
            rank = {s_: i for i, s_ in enumerate(loc.get("orden_paginas", []))}
            partes = []
            for z in zonas_hub(loc):
                mz = [m for m in loc["municipios"] if m["zona"] == z]
                con_pagina = [m["slug"] for m in mz if m["slug"] not in sin_pagina]
                dest = sorted(con_pagina, key=lambda s_: (rank.get(s_, 999), s_))[:7]
                if len(dest) < 6:  # provincia con pocas paginas propias: se completa con ciudades de otras provincias de la comunidad
                    resto = [s_ for s_ in sorted((m["slug"] for m in loc["municipios"] if m["slug"] not in sin_pagina), key=lambda s_: (rank.get(s_, 999), s_)) if s_ not in dest]
                    dest += resto[:6 - len(dest)]
                partes.append((z, dict(loc, municipios=mz, todos=loc["municipios"], region_en=f"la {loc['zona_tipo']} de {z}",
                                       hub_slug=hub_slug(loc, z), destacados=dest)))
        for z, lz in partes:
            dmz = [x for x in datos_mu if z is None or x.get("zona") == z]
            d = datos_hub(base, cfg, regiones, lz, dmz, igual)
            if z:
                d["miga"] = [[f"calendario-laboral-{anio}-{loc['region_slug']}", loc["region_nombre"]], [None, f"Fiestas locales {anio}, {z}"]]
            guardar(d, d["slug"], render(p_hub, valores_hub(d, cfg)))
            cola.append(fila_cola(d, d["slug"], "listado_locales", 45))
    (OUT / "retirados.json").write_text(json.dumps(retirados, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    ruta_cola = RAIZ / "queue.csv"
    previa = {}
    if ruta_cola.exists():
        with ruta_cola.open(encoding="utf-8") as fh:
            previa = {r["clave_duplicado"]: r for r in csv.DictReader(fh)}
    with ruta_cola.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cola[0]))
        w.writeheader()
        for fila in cola:
            vieja = previa.get(fila["clave_duplicado"])
            if vieja and vieja["estado"] in ("publicado", "actualizar"):
                fila.update({k: vieja.get(k, "") for k in ("estado", "url_publicada", "post_id", "fecha_publicacion", "enlaces_pendientes")})
                if vieja["template_version"] != fila["template_version"]:
                    fila["estado"] = "actualizar"
            w.writerow(fila)
    print(f"Generadas {len(cola)} URLs en {OUT}")


if __name__ == "__main__":
    main()
