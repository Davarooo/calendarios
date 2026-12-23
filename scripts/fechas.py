#!/usr/bin/env python3
"""Fecha real de modificación de cada página (dic 2026, preparación para el core update).

Antes, el sitemap (lastmod), el JSON-LD (dateModified) y el texto "Página actualizada el ..."
llevaban la fecha del build diario aunque la página no hubiera cambiado. Google ignora lastmod
cuando no es fiable y una fecha que cambia sin cambios reales es una señal de baja calidad.

Aquí se calcula una huella del HTML sin lo que cambia solo por pasar el día (cuentas de días,
la propia fecha del build). Si la huella es la misma que en el build anterior, la página
conserva su fecha; si cambió, toma la fecha de hoy. Las huellas se guardan en un JSON dentro
de la carpeta publicada para que sobrevivan entre ejecuciones.
"""
import hashlib
import json
import re
from datetime import date
from pathlib import Path

ARCHIVO = "huellas-paginas.json"
DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DIAS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MESES_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

# Números que solo cambian porque pasa el día: "189 days", "in 189 days", "Faltan 12 días", "12 semanas"...
_CUENTAS = re.compile(r"\d[\d.,   ]*(?=\s*(?:<[^>]+>\s*)*(?:days?|días?|weeks?|semanas?|hours?|horas?|months?|meses|sleeps?|noches?)\b)", re.I)


_PROXIMAS = re.compile(r'<section class="w proximas">.*?</section>', re.S)
# "checked on" en minúscula es la fecha de consulta diaria de GOV.UK; "Checked on" con mayúscula es una fecha de revisión fija
_ANTES_DE_HOY = r"((?:counting from|counted from|days? from|Today,|Today is|checked on|contando desde(?: el)?|desde el|Hoy,|Hoy es)\s*(?:<[^>]+>\s*)*)"


def formas_largas(d):
    """Cómo aparece una fecha escrita en las páginas (EE. UU., Reino Unido y español), de la más larga a la más corta."""
    de, me, ds, ms = DIAS_EN[d.weekday()], MESES_EN[d.month - 1], DIAS_ES[d.weekday()], MESES_ES[d.month - 1]
    return [f"{de}, {me} {d.day}, {d.year}", f"{de} {d.day} {me} {d.year}", f"{de}, {me} {d.day}", f"{de} {d.day} {me}",
            f"{ds} {d.day} de {ms} de {d.year}", f"{ds} {d.day} de {ms}", f"{d.day} de {ms} de {d.year}"]


def normalizar(texto, hoy):
    iso = hoy.isoformat()
    t = re.sub(r'"dateModified":\s*"[^"]*"', '"dateModified": ""', texto)
    t = re.sub(rf'<time datetime="{iso}">[^<]*</time>', "<time></time>", t)
    # La tira de próximas fechas ("Upcoming countdowns", "Coming up") es navegación compartida por todas las páginas:
    # rota cada vez que pasa un festivo y hacía cambiar la fecha de casi todo el sitio (dic 2026: 37-58 de 84-124 al día).
    t = _PROXIMAS.sub("<section></section>", t)
    t = t.replace(iso, "@HOY")
    # La fecha de hoy escrita a mano solo se quita donde es la del build ("counting from ...", "contando desde el ...").
    # Antes se quitaba en cualquier sitio, y una fecha fija que coincidía con hoy ("Checked on ...", "Next payment: ...")
    # cambiaba la huella al día siguiente.
    for f in formas_largas(hoy):
        t = re.sub(_ANTES_DE_HOY + re.escape(f), lambda m: m.group(1) + "@HOY", t)
    # Preguntas sobre el día del build: "Is Monday, December 21 a stat holiday?", "¿Es festivo hoy, lunes 21 de diciembre?"
    t = re.sub(r"\bIs\s+(?:<[^>]+>\s*)*[A-Z][a-z]+,\s+[A-Z][a-z]+\s+\d{1,2}(?:,\s+\d{4})?(\s+a\b)", r"Is @HOY\1", t)
    t = re.sub(r"(?<!@)\b(?:today|hoy)\b", "@HOY", t, flags=re.I)
    t = re.sub(r"There (?:is|are) \d+ Sundays? and \d+ weekends?", "#S", t)  # cuenta de domingos y fines de semana
    t = _CUENTAS.sub("#", t)
    t = re.sub(r"\b\d+(?:\s*(?:d|h|min|s))\b", "#", t)  # reloj: "322 d 4 h"
    t = re.sub(r"\s*(?:and|y)\s*#\s*(?:days?|días?)", "", t)  # "# weeks and # days" frente a "# weeks"
    # "1 day" / "2 days", "tomorrow" / "in 2 days": mismo contenido
    t = re.sub(r"#(\s*(?:<[^>]+>\s*)*)(day|week|hour|month|sleep|night)s?\b", r"#\1\2", t, flags=re.I)
    t = re.sub(r"#(\s*(?:<[^>]+>\s*)*)(día|semana|hora|noche)s?\b", r"#\1\2", t, flags=re.I)
    t = re.sub(r"\b(?:in\s+#\s*day|tomorrow)\b", "#D", t, flags=re.I)
    t = re.sub(r"\b(?:en\s+#\s*día|mañana)\b", "#D", t, flags=re.I)
    return t


def huella(texto, hoy):
    return hashlib.sha1(normalizar(texto, hoy).encode("utf-8")).hexdigest()[:16]


VERSION = 2  # 2 = sin la tira de próximas fechas ni fechas fijas que coinciden con hoy (dic 2026)


def _normalizar_v1(texto, hoy):
    """Normalización anterior (huellas sin "v"). Solo sirve para que el cambio a la v2 no ponga la fecha de hoy
    a todas las páginas de golpe: si la página no cambió según la v1, conserva su fecha."""
    iso = hoy.isoformat()
    t = re.sub(r'"dateModified":\s*"[^"]*"', '"dateModified": ""', texto)
    t = re.sub(rf'<time datetime="{iso}">[^<]*</time>', "<time></time>", t)
    t = t.replace(iso, "@HOY")
    for f in formas_largas(hoy):  # "contando desde el ..."
        t = t.replace(f, "@HOY")
    t = re.sub(r"\b(?:today|hoy)\b", "@HOY", t, flags=re.I)
    t = _CUENTAS.sub("#", t)
    t = re.sub(r"\b\d+(?:\s*(?:d|h|min|s))\b", "#", t)  # reloj: "322 d 4 h"
    t = re.sub(r"\s*(?:and|y)\s*#\s*(?:days?|días?)", "", t)  # "# weeks and # days" frente a "# weeks"
    return t


def huella_v1(texto, hoy):
    return hashlib.sha1(_normalizar_v1(texto, hoy).encode("utf-8")).hexdigest()[:16]


def texto_fecha(original, d, hoy):
    """Escribe la fecha d con el mismo estilo que el texto original (que mostraba hoy)."""
    o = original.strip()
    if " de " in o:  # español: "sábado 12 de diciembre" (+ " de 2026")
        s = f"{d.day} de {MESES_ES[d.month - 1]}"
        if o[:1].isalpha() and o.split()[0].lower() in DIAS_ES:
            s = f"{DIAS_ES[d.weekday()]} {s}"
        if str(hoy.year) in o:
            s += f" de {d.year}"
        return s
    if re.match(r"^[A-Za-z]+, [A-Za-z]+ \d+, \d{4}$", o):  # EE. UU.: "Saturday, December 12, 2026"
        return f"{DIAS_EN[d.weekday()]}, {MESES_EN[d.month - 1]} {d.day}, {d.year}"
    if re.match(r"^[A-Za-z]+ \d+ [A-Za-z]+ \d{4}$", o):  # Reino Unido: "Saturday 12 December 2026"
        return f"{DIAS_EN[d.weekday()]} {d.day} {MESES_EN[d.month - 1]} {d.year}"
    return original


def aplicar_fecha(texto, d, hoy):
    """Cambia la fecha del build por la fecha real en el JSON-LD y en <time datetime=hoy>."""
    if d == hoy:
        return texto
    iso, real = hoy.isoformat(), d.isoformat()
    t = re.sub(rf'"dateModified":\s*"{iso}"', f'"dateModified": "{real}"', texto)
    return re.sub(rf'<time datetime="{iso}">([^<]*)</time>',
                  lambda m: f'<time datetime="{real}">{texto_fecha(m.group(1), d, hoy)}</time>', t)


def ruta_de_url(raiz, base, url):
    rel = url[len(base):].strip("/") if url.startswith(base) else None
    if rel is None:
        return None
    p = Path(raiz) / rel / "index.html" if rel else Path(raiz) / "index.html"
    return p if p.exists() else None


def estabilizar(raiz, base, pares, hoy, archivo=None):
    """pares: [[url, fecha_iso], ...] con la fecha del build. Devuelve los pares con la fecha real
    y reescribe cada HTML. Las URLs sin archivo se devuelven sin tocar."""
    raiz = Path(raiz)
    base = base.rstrip("/")
    archivo = Path(archivo) if archivo else raiz / ARCHIVO
    try:
        previas = json.loads(archivo.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        previas = {}
    nuevas, salida = {}, []
    for url, fecha in pares:
        p = ruta_de_url(raiz, base, url)
        if p is None:
            salida.append([url, fecha])
            continue
        txt = p.read_text(encoding="utf-8")
        h = huella(txt, hoy)
        prev = previas.get(url)
        if prev and (prev.get("huella") == h if prev.get("v") == VERSION else prev.get("huella") == huella_v1(txt, hoy)):
            d = date.fromisoformat(prev["fecha"])
        elif prev:
            d = hoy
        else:  # primera vez que se ve la página: se respeta la fecha que ya traía (p. ej. la de publicación)
            d = min(date.fromisoformat(fecha[:10]), hoy) if fecha else hoy
        nuevas[url] = {"huella": h, "fecha": d.isoformat(), "v": VERSION}
        nuevo = aplicar_fecha(txt, d, hoy)
        if nuevo != txt:
            p.write_text(nuevo, encoding="utf-8")
        salida.append([url, d.isoformat()])
    archivo.write_text(json.dumps(nuevas, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    return salida
