#!/usr/bin/env python3
"""Genera las secciones de cuentas regresivas en español e inglés.

- Español: docs/cuenta-regresiva/ (data/cuentas/). Inglés: docs/en/countdown/ (data/cuentas/en/).
- Las fechas salen de reglas: fija, n-ésimo día de la semana o Pascua. Nada escrito a mano por año.
- Cada evento tiene su tema (colores, letra, partículas y escena ilustrada en SVG).
- Si la fecha cambia según el país, hay una página por país y una página resumen del evento.
- El número de días va escrito en el HTML (Google lo lee) y el JavaScript lo corrige con el reloj del visitante.
- Contador para insertar en otras webs: contador.js + datos.json + página "insertar"/"embed".
- Se regenera cada día desde el workflow "Publicar sitio". Escribe urls.json para el sitemap.

Uso:
  python scripts/cuentas.py                  # respeta config.json "cuentas_activas"
  python scripts/cuentas.py --forzar --sitio http://localhost:8765 --hoy 2026-11-24 --salida /tmp/prev
"""
import argparse
import hashlib
import html
import json
import os
import random
import re
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
_PUB = json.loads((RAIZ / "config.json").read_text(encoding="utf-8")).get("adsense_pub", "")
ADSENSE_META = f'<meta name="google-adsense-account" content="ca-{_PUB}">' if _PUB else ""
PINTEREST_META = '<meta name="p:domain_verify" content="0340618c513fd910e8429e32921cc6ff"/>'  # verificación en Pinterest (misma cuenta para thecalendartoday.com y calendariohoy.com)
ADSENSE_JS = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-{_PUB}" crossorigin="anonymous"></script>' if _PUB else ""  # tambien muestra el mensaje de consentimiento de Google


def _hoy(args, zona):
    """Fecha de hoy en una zona. --hoy fija la fecha; --ahora fija el instante (pruebas de zonas horarias)."""
    if getattr(args, "hoy", None):
        return date.fromisoformat(args.hoy)
    if getattr(args, "ahora", None):
        return datetime.fromisoformat(args.ahora).astimezone(ZoneInfo(zona)).date()
    return datetime.now(ZoneInfo(zona)).date()

def cf_beacon(token):
    """Cloudflare Web Analytics: sin cookies ni almacenamiento local (dic 2026)."""
    return ("<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" "
            f"data-cf-beacon='{{\"token\": \"{token}\"}}'></script>") if token else ""

_CFG_CF = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))

PLANT = RAIZ / "plantillas/cuentas"
FORMAS = {"circulo": "50%", "confeti": "1px", "petalo": "50% 50% 0 50%", "hoja": "60% 0 60% 0"}
esc = html.escape

# ---------- Idiomas ----------
IDIOMAS = {
    "es": {
        "datos": RAIZ / "data/cuentas", "seccion": "cuenta-regresiva", "html_lang": "es", "zona": "America/Bogota",
        "dias": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
        "meses": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
        "ord": {1: "primer", 2: "segundo", 3: "tercer", 4: "cuarto", -1: "último"},
        "confianza": [("acerca", "Acerca de"), ("metodologia", "Metodología"), ("privacidad", "Privacidad"), ("contacto", "Contacto"), ("aviso-legal", "Aviso legal")],
        "nav": [("", "Calendario laboral"), ("SECCION", "Cuenta regresiva"), ("SECCION/insertar", "Ponla en tu web")],
        "pie": "Fechas calculadas con reglas públicas y revisadas cada día.",
        "marca_inicio": "Calendario Hoy", "marca_seccion": "Cuenta regresiva",
    },
    "en": {
        "datos": RAIZ / "data/cuentas/en", "seccion": "en/countdown", "html_lang": "en", "zona": "America/New_York",
        "dias": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "meses": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
        "ord": {1: "first", 2: "second", 3: "third", 4: "fourth", -1: "last"},
        "confianza": [("en/about", "About"), ("en/privacy", "Privacy"), ("en/contact", "Contact")],
        "nav": [("SECCION", "Countdowns"), ("SECCION/embed", "Add to your site"), ("cuenta-regresiva", "En español")],
        "pie": "Dates calculated from public rules and checked every day.",
        "marca_inicio": "Calendar Today", "marca_seccion": "Countdowns",
    },
}
L = IDIOMAS["es"]
LANG = "es"
_ESTILO_FECHA = None  # "uk" para "Friday 25 December 2026"


def rutas(cfg, args):
    """Direcciones base. Con "sitio_en" (o --sitio-en) el inglés vive en su propio dominio; si no, en {sitio}/en/countdown."""
    sitio = (args.sitio or cfg["sitio"]).rstrip("/")
    sitio_en = (getattr(args, "sitio_en", None) or cfg.get("sitio_en") or "").rstrip("/")
    es_base = f"{sitio}/cuenta-regresiva"
    if sitio_en:
        return {"sitio": sitio, "sitio_en": sitio_en, "es_base": es_base, "en_base": sitio_en, "en_root": sitio_en, "en_assets": sitio_en, "separado": True}
    return {"sitio": sitio, "sitio_en": "", "es_base": es_base, "en_base": f"{sitio}/en/countdown", "en_root": f"{sitio}/en", "en_assets": es_base, "separado": False}


def set_idioma(lang):
    global L, LANG
    L, LANG = IDIOMAS[lang], lang


def T(es, en):
    return es if LANG == "es" else en


# ---------- Fechas ----------
def pascua(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(y, mes, dia)


def fecha_de(regla, y):
    """Fecha del año y. Tipos: fija, enesimo, pascua y fechas (lista explícita, p. ej. un calendario escolar).
    "traslado": "lunes" aplica la Ley 51 de 1983 (Colombia). Con "fechas" devuelve None si ese año no tiene fecha."""
    t = regla["tipo"]
    if t == "fechas":
        fs = [date.fromisoformat(x) for x in regla["fechas"] if x.startswith(str(y))]
        return fs[0] if fs else None
    if t == "fija":
        f = date(y, regla["mes"], regla["dia"])
    elif t == "pascua":
        f = pascua(y) + timedelta(days=regla["desplazamiento"])
    elif t == "enesimo":
        mes, dia_sem, n = regla["mes"], regla["dia_semana"], regla["n"]
        if n > 0:
            p = date(y, mes, 1)
            f = p + timedelta(days=(dia_sem - p.weekday()) % 7 + 7 * (n - 1))
        else:
            u = (date(y + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1))
            f = u - timedelta(days=(u.weekday() - dia_sem) % 7)
        f += timedelta(days=regla.get("desplazamiento", 0))  # Black Friday / Cyber Monday: días después del 4.º jueves
    elif t == "lunes_antes":
        # Lunes anterior a una fecha (Victoria Day / Journée nationale des patriotes: lunes antes del 25 de mayo).
        ref = date(y, regla["mes"], regla["dia"])
        f = ref - timedelta(days=ref.weekday() or 7)
    else:
        raise ValueError(f"Regla desconocida: {t}")
    if regla.get("domingo") == "lunes" and f.weekday() == 6:
        f += timedelta(days=1)  # Holidays Act (Canadá): si el 1 de julio es domingo, el feriado es el 2
    return traslado_lunes(f) if regla.get("traslado") == "lunes" else f


def proxima(regla, hoy, fin=None):
    """Próxima fecha (o la que está en curso si hay fin). Con "fechas" ya vencidas devuelve la última."""
    if regla["tipo"] == "fechas":
        fs = [date.fromisoformat(x) for x in regla["fechas"]]
        ff = [date.fromisoformat(x) for x in fin["fechas"]] if fin and fin["tipo"] == "fechas" else fs
        for a, b in zip(fs, ff):
            if b >= hoy:
                return a
        return fs[-1]
    f = fecha_de(regla, hoy.year)
    return f if f >= hoy else fecha_de(regla, hoy.year + 1)


def fin_para(ev, f):
    """Fecha de fin del periodo que empieza en f (Semana Santa, vacaciones)."""
    fr = ev.get("fin")
    if not fr:
        return None
    if fr["tipo"] == "fechas":
        return next((d for d in (date.fromisoformat(x) for x in fr["fechas"]) if d >= f), None)
    d = fecha_de(fr, f.year)
    return d if d and d > f else None


def regla_para(ev, pais):
    return ev["reglas"].get(pais) or ev["reglas"].get("todos")


def describe(regla):
    """Regla en palabras: 'cada 10 de mayo', 'el tercer domingo de junio' / 'every May 10', 'on the third Sunday in June'."""
    if regla.get("texto"):
        return regla["texto"].get(LANG) if isinstance(regla["texto"], dict) else regla["texto"]
    t, M, D, O = regla["tipo"], L["meses"], L["dias"], L["ord"]
    if t == "fija" and regla.get("traslado") == "lunes":
        return T(f"el lunes siguiente al {regla['dia']} de {M[regla['mes'] - 1]} (o ese día, si cae en lunes)",
                 f"on the Monday on or after {M[regla['mes'] - 1]} {regla['dia']}")
    if t == "fija" and regla.get("domingo") == "lunes":
        return T(f"cada {regla['dia']} de {M[regla['mes'] - 1]} (el lunes siguiente si cae en domingo)",
                 f"every {M[regla['mes'] - 1]} {regla['dia']} (the next day when it falls on a Sunday)")
    if t == "fija":
        return T(f"cada {regla['dia']} de {M[regla['mes'] - 1]}", f"every {M[regla['mes'] - 1]} {regla['dia']}")
    if t == "lunes_antes":
        return T(f"el lunes anterior al {regla['dia']} de {M[regla['mes'] - 1]}", f"on the Monday before {M[regla['mes'] - 1]} {regla['dia']}")
    if t == "enesimo":
        return T(f"el {O[regla['n']]} {D[regla['dia_semana']]} de {M[regla['mes'] - 1]}",
                 f"on the {O[regla['n']]} {D[regla['dia_semana']]} in {M[regla['mes'] - 1]}")
    d = regla["desplazamiento"]
    if d == 0:
        return T("el Domingo de Resurrección", "on Easter Sunday")
    if d == -7:
        return T("desde el Domingo de Ramos, una semana antes de Pascua", "from Palm Sunday, one week before Easter")
    return T(f"{abs(d)} días {'antes' if d < 0 else 'después'} de Pascua", f"{abs(d)} days {'before' if d < 0 else 'after'} Easter Sunday")


def secundarias_para(ev, pais):
    sec = ev.get("secundarias", {})
    return sec.get(pais, sec.get("todos", [])) if pais else sec.get("todos", [])


def traslado_lunes(f):
    """Ley 51 de 1983 (Colombia): el festivo que no cae en lunes se pasa al lunes siguiente."""
    return f if f.weekday() == 0 else f + timedelta(days=7 - f.weekday())


def larga(f):
    D, M = L["dias"], L["meses"]
    if LANG == "es":
        return f"{D[f.weekday()]} {f.day} de {M[f.month - 1]} de {f.year}"
    if _ESTILO_FECHA == "uk":
        return f"{D[f.weekday()]} {f.day} {M[f.month - 1]} {f.year}"
    return f"{D[f.weekday()]}, {M[f.month - 1]} {f.day}, {f.year}"


def frase_dias(n):
    if LANG == "es":
        if n <= 0:
            return "Es hoy", "", ""
        if n == 1:
            return "Falta", "1", "día"
        return "Faltan", str(n), "días"
    if n <= 0:
        return "It's today", "", ""
    return "", str(n), "day to go" if n == 1 else "days to go"


def dias_txt(n):
    if LANG == "es":
        return "hoy" if n <= 0 else ("1 día" if n == 1 else f"{n} días")
    return "today" if n <= 0 else ("1 day" if n == 1 else f"{n} days")


def semanas_txt(n):
    s, d = divmod(max(n, 0), 7)
    partes = []
    if LANG == "es":
        if s:
            partes.append(f"{s} semana" + ("s" if s != 1 else ""))
        if d or not s:
            partes.append(f"{d} día" + ("s" if d != 1 else ""))
        return " y ".join(partes)
    if s:
        partes.append(f"{s} week" + ("s" if s != 1 else ""))
    if d or not s:
        partes.append(f"{d} day" + ("s" if d != 1 else ""))
    return " and ".join(partes)


# ---------- Dibujo ----------
def rgba(hexa, alfa):
    hexa = hexa.lstrip("#")
    r, g, b = (int(hexa[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alfa})"


def svg_figura(tipo, c="#FFFFFF", c2="#FFFFFF"):
    f = {
        "arbol": '<rect x="44" y="86" width="12" height="14" fill="#7A4B2A"/><polygon points="50,8 72,42 28,42" fill="#45BF80"/><polygon points="50,26 80,66 20,66" fill="#36A86C"/><polygon points="50,46 88,88 12,88" fill="#2B9159"/><circle cx="50" cy="8" r="6" fill="#F2C94C"/><circle cx="42" cy="56" r="4" fill="#FF7A7A"/><circle cx="60" cy="46" r="3.5" fill="#F2C94C"/><circle cx="62" cy="76" r="4" fill="#FF7A7A"/><circle cx="36" cy="80" r="3.5" fill="#F2C94C"/>',
        "regalo": f'<rect x="20" y="46" width="60" height="54" fill="{c}"/><rect x="15" y="34" width="70" height="16" fill="{c2}"/><rect x="46" y="34" width="8" height="66" fill="#F2C94C"/><ellipse cx="41" cy="28" rx="9" ry="6" fill="#F2C94C"/><ellipse cx="59" cy="28" rx="9" ry="6" fill="#F2C94C"/>',
        "calabaza": '<rect x="47" y="20" width="6" height="16" rx="2" fill="#5E8C3A"/><ellipse cx="34" cy="66" rx="22" ry="28" fill="#E8731A"/><ellipse cx="66" cy="66" rx="22" ry="28" fill="#E8731A"/><ellipse cx="50" cy="66" rx="24" ry="31" fill="#FF8A2A"/><polygon points="37,58 47,58 42,48" fill="#17121F"/><polygon points="53,58 63,58 58,48" fill="#17121F"/><path d="M34 72 Q50 88 66 72 L60 75 L55 70 L50 77 L45 70 L40 75 Z" fill="#17121F"/>',
        "murcielago": '<path d="M50 56 C40 40 24 38 4 46 C14 50 18 58 20 63 C28 56 35 58 40 65 C44 59 47 59 50 63 C53 59 56 59 60 65 C65 58 72 56 80 63 C82 58 86 50 96 46 C76 38 60 40 50 56 Z" fill="#6E5A8A"/>',
        "luna": '<circle cx="50" cy="50" r="46" fill="#F5E6B8"/><circle cx="34" cy="38" r="7" fill="#E4D29E"/><circle cx="62" cy="62" r="10" fill="#E4D29E"/>',
        "fuego": f'<g fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round"><path d="M62 50L90 50M60.4 56L84.6 70M56 60.4L70 84.6M50 62L50 90M44 60.4L30 84.6M39.6 56L15.4 70M38 50L10 50M39.6 44L15.4 30M44 39.6L30 15.4M50 38L50 10M56 39.6L70 15.4M60.4 44L84.6 30"/></g><circle cx="50" cy="50" r="4" fill="{c}"/>',
        "ciudad": '<rect x="0" y="40" width="22" height="60" fill="#1E2A55"/><rect x="24" y="20" width="18" height="80" fill="#26346A"/><rect x="44" y="52" width="24" height="48" fill="#1E2A55"/><rect x="70" y="30" width="30" height="70" fill="#26346A"/><g fill="#F2C94C"><rect x="6" y="50" width="4" height="5"/><rect x="30" y="30" width="4" height="5"/><rect x="30" y="50" width="4" height="5"/><rect x="52" y="62" width="4" height="5"/><rect x="78" y="40" width="4" height="5"/><rect x="88" y="60" width="4" height="5"/></g>',
        "corazon": f'<path d="M50 88 C20 66 6 48 18 30 C28 16 44 20 50 32 C56 20 72 16 82 30 C94 48 80 66 50 88 Z" fill="{c}"/>',
        "flor": f'<rect x="48" y="46" width="4" height="54" fill="#5E9B5E"/><ellipse cx="62" cy="78" rx="11" ry="5" fill="#5E9B5E"/><g fill="{c}"><circle cx="50" cy="22" r="12"/><circle cx="64" cy="32" r="12"/><circle cx="59" cy="48" r="12"/><circle cx="41" cy="48" r="12"/><circle cx="36" cy="32" r="12"/></g><circle cx="50" cy="36" r="9" fill="#F2C94C"/>',
        "globo": f'<path d="M50 76 Q44 88 52 100" fill="none" stroke="#8A7330" stroke-width="2"/><ellipse cx="50" cy="38" rx="26" ry="32" fill="{c}"/><polygon points="46,69 54,69 50,76" fill="{c}"/><ellipse cx="40" cy="26" rx="5" ry="9" fill="#FFFFFF" opacity=".45"/>',
        "corbata": f'<path d="M42 8 H58 L62 20 L54 26 L66 82 L50 98 L34 82 L46 26 L38 20 Z" fill="{c}"/><path d="M38 20 L46 26 L54 26 L62 20" fill="none" stroke="{c2}" stroke-width="3"/><path d="M44 46 L58 40 M42 62 L60 54 M42 76 L58 70" stroke="{c2}" stroke-width="3" opacity=".7"/>',
        "taza": f'<rect x="20" y="36" width="50" height="58" rx="8" fill="{c}"/><path d="M70 48 C88 48 88 76 70 76" fill="none" stroke="{c}" stroke-width="7"/><path d="M34 26 C30 18 40 14 36 6 M50 26 C46 18 56 14 52 6" fill="none" stroke="#FFFFFF" stroke-width="3" opacity=".6" stroke-linecap="round"/>',
        "cometa": f'<polygon points="50,4 82,40 50,76 18,40" fill="{c}"/><polygon points="50,4 82,40 50,40" fill="{c2}"/><path d="M50 76 Q40 86 52 92 Q64 98 54 100" fill="none" stroke="#5E4C2A" stroke-width="2"/>',
        "balon": '<circle cx="50" cy="52" r="44" fill="#FFFFFF" stroke="#2B2205" stroke-width="3"/><polygon points="50,34 66,46 60,64 40,64 34,46" fill="#2B2205"/><path d="M50 34 L50 10 M66 46 L88 38 M60 64 L74 84 M40 64 L26 84 M34 46 L12 38" stroke="#2B2205" stroke-width="3"/>',
        "huevo": f'<ellipse cx="50" cy="56" rx="30" ry="40" fill="{c}"/><path d="M22 52 Q36 44 50 52 Q64 60 78 52" fill="none" stroke="{c2}" stroke-width="5"/><path d="M24 68 Q37 62 50 68 Q63 74 76 68" fill="none" stroke="#FFFFFF" stroke-width="4" opacity=".8"/>',
        "tortitas": '<ellipse cx="50" cy="86" rx="44" ry="8" fill="#E9E4DA"/><ellipse cx="50" cy="78" rx="36" ry="9" fill="#E0A24A"/><ellipse cx="50" cy="68" rx="36" ry="9" fill="#ECB45E"/><ellipse cx="50" cy="58" rx="36" ry="9" fill="#E0A24A"/><ellipse cx="50" cy="48" rx="36" ry="9" fill="#F2C27A"/><path d="M38 44 Q50 36 62 44 L60 52 Q50 48 40 52 Z" fill="#7A3E12"/><rect x="44" y="30" width="12" height="10" rx="2" fill="#FFF3C4"/>',
        "hoja": f'<path d="M50 6 L58 30 L82 22 L70 44 L94 50 L70 58 L80 80 L58 70 L50 96 L42 70 L20 80 L30 58 L6 50 L30 44 L18 22 L42 30 Z" fill="{c}"/><path d="M50 30 L50 100" stroke="#7A4B2A" stroke-width="3"/>',
        "estrella": f'<polygon points="50,6 61,38 95,38 67,58 78,92 50,72 22,92 33,58 5,38 39,38" fill="{c}"/>',
        "farol": f'<rect x="44" y="2" width="12" height="10" rx="2" fill="#E0A82E"/><ellipse cx="50" cy="48" rx="34" ry="38" fill="{c}"/><path d="M50 10 Q22 48 50 86 M50 10 Q78 48 50 86" fill="none" stroke="#E0A82E" stroke-width="2.5" opacity=".7"/><rect x="40" y="84" width="20" height="8" rx="2" fill="#E0A82E"/><path d="M50 92 V100" stroke="#E0A82E" stroke-width="3"/>',
        "sol": f'<g stroke="{c}" stroke-width="6" stroke-linecap="round"><path d="M50 4V16M50 84V96M4 50H16M84 50H96M17.5 17.5L26 26M74 74L82.5 82.5M17.5 82.5L26 74M74 26L82.5 17.5"/></g><circle cx="50" cy="50" r="26" fill="{c}"/><circle cx="50" cy="50" r="18" fill="{c2}" opacity=".45"/>',
        "copo": f'<g stroke="{c}" stroke-width="5" stroke-linecap="round" fill="none"><path d="M50 6V94M12 28L88 72M12 72L88 28"/><path d="M40 12L50 22L60 12M40 88L50 78L60 88M10 40L22 36L18 24M90 60L78 64L82 76M10 60L22 64L18 76M90 40L78 36L82 24"/></g><circle cx="50" cy="50" r="6" fill="{c}"/>',
        "marmota": f'<ellipse cx="50" cy="66" rx="30" ry="32" fill="{c}"/><circle cx="50" cy="32" r="20" fill="{c}"/><circle cx="35" cy="18" r="6" fill="{c}"/><circle cx="65" cy="18" r="6" fill="{c}"/><ellipse cx="50" cy="40" rx="11" ry="8" fill="#E9D3B4"/><circle cx="42" cy="28" r="3" fill="#2B1D12"/><circle cx="58" cy="28" r="3" fill="#2B1D12"/><ellipse cx="50" cy="36" rx="4" ry="3" fill="#2B1D12"/><ellipse cx="50" cy="72" rx="16" ry="20" fill="#E9D3B4" opacity=".6"/>',
        "ovalado": f'<g transform="rotate(-30 50 50)"><ellipse cx="50" cy="50" rx="44" ry="26" fill="{c}"/><path d="M14 38 Q50 30 86 38 M14 62 Q50 70 86 62" fill="none" stroke="#FFFFFF" stroke-width="3" opacity=".9"/><path d="M34 50 H66" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round"/><path d="M40 44 V56 M46 44 V56 M52 44 V56 M58 44 V56" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round"/></g>',
        "mascara": f'<path d="M8 40 Q50 22 92 40 Q92 70 70 74 Q58 76 50 62 Q42 76 30 74 Q8 70 8 40 Z" fill="{c}"/><ellipse cx="31" cy="50" rx="10" ry="7" fill="#1B0B33"/><ellipse cx="69" cy="50" rx="10" ry="7" fill="#1B0B33"/><path d="M76 34 Q86 12 94 4 Q90 22 82 38 Z" fill="{c2}"/><path d="M82 36 Q94 22 98 16 Q92 32 86 42 Z" fill="#F2C94C"/>',
        "vela": '<rect x="38" y="42" width="24" height="58" rx="3" fill="#FFFFFF" stroke="#C9B6E4" stroke-width="2"/><rect x="49" y="34" width="2" height="9" fill="#5E4C75"/><path d="M50 10 C59 22 59 30 50 36 C41 30 41 22 50 10 Z" fill="#F2C94C"/>',
    }[tipo]
    return f'<svg viewBox="0 0 100 100" focusable="false">{f}</svg>'


def escena_html(tema, semilla):
    r = random.Random(semilla)
    piezas = []
    for item in tema["escena"]:
        tipo, x, y, w = item[:4]
        c = item[4] if len(item) > 4 and item[4] else "#FFFFFF"
        c2 = item[5] if len(item) > 5 and item[5] else "#FFFFFF"
        anim = item[6] if len(item) > 6 and item[6] else ""
        mov = f";--a:{anim};--d:{3 + r.random() * 3:.1f}s;--del:-{r.random() * 3:.1f}s" if anim else ""
        piezas.append(f'<div class="dec" style="left:{x}%;bottom:{16 + y}px;width:{w}px{mov}">{svg_figura(tipo, c, c2)}</div>')
    return f'<div class="escena" aria-hidden="true">{"".join(piezas)}<div class="suelo"></div></div>'


def particulas_html(tema, semilla, cuantas=20):
    p = tema["particulas"]
    r = random.Random(semilla)
    spans = []
    for k in range(cuantas):
        s = p["min"] + r.random() * (p["max"] - p["min"])
        dur = 9 + r.random() * 10
        spans.append(f'<span class="pt" style="--x:{r.random() * 100:.1f}%;--s:{s:.1f}px;--c:{p["colores"][k % len(p["colores"])]};'
                     f'--r:{FORMAS[p["forma"]]};--o:{p["opacidad"]};--a:{p["anim"]};--d:{dur:.1f}s;--del:-{r.random() * dur:.1f}s"></span>')
    return f'<div class="cielo" aria-hidden="true">{"".join(spans)}</div>'


def _lum(hexa):
    h = hexa.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b


def azulejo_svg(fondo, dibujo, punto):
    """Azulejo pintado de la marca (el mismo de plantillas/estilo.css) con los colores de cada fecha."""
    from urllib.parse import quote
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'><rect width='48' height='48' fill='{fondo}'/>"
           f"<g fill='{dibujo}'><path d='M0 0h11a11 11 0 0 1-11 11z'/><path d='M48 0v11a11 11 0 0 1-11-11z'/>"
           "<path d='M0 48v-11a11 11 0 0 1 11 11z'/><path d='M48 48h-11a11 11 0 0 1 11-11z'/>"
           "<ellipse cx='24' cy='13.5' rx='4.2' ry='7.5'/><ellipse cx='24' cy='34.5' rx='4.2' ry='7.5'/>"
           "<ellipse cx='13.5' cy='24' rx='7.5' ry='4.2'/><ellipse cx='34.5' cy='24' rx='7.5' ry='4.2'/></g>"
           f"<g fill='none' stroke='{dibujo}' stroke-width='1.2'><path d='M24 2v4M24 42v4M2 24h4M42 24h4'/>"
           "<circle cx='24' cy='24' r='16.5' stroke-dasharray='2 3'/></g>"
           f"<circle cx='24' cy='24' r='4.6' fill='{punto}'/><circle cx='24' cy='24' r='1.8' fill='{fondo}'/>"
           f"<g fill='{punto}'><circle cx='14' cy='14' r='1.6'/><circle cx='34' cy='14' r='1.6'/>"
           "<circle cx='14' cy='34' r='1.6'/><circle cx='34' cy='34' r='1.6'/></g>"
           "<rect x='.5' y='.5' width='47' height='47' fill='none' stroke='rgba(0,0,0,.14)'/></svg>")
    return "url(data:image/svg+xml," + quote(svg, safe="/:=,.-") + ")"  # sin comillas: va dentro de style="..."


def estilo_tema(t):
    if _lum(t["fondo"]) < .35:   # fondo oscuro: azulejo claro pintado con el color de la fecha
        az = azulejo_svg(t["texto"] if _lum(t["texto"]) > .75 else "#F8F9FC", t["fondo"], t["acento"])
    else:                        # fondo claro: azulejo blanco pintado con el acento
        az = azulejo_svg("#FFFFFF", t["acento"], t["texto"])
    return (f'--fondo:{t["fondo"]};--texto:{t["texto"]};--suave:{t["suave"]};--acento:{t["acento"]};'
            f'--suelo:{t["suelo"]};--linea:{rgba(t["suave"], .28)};--azulejo:{az}')


def taco_html(f, nombre, clase=""):
    """Hoja de taco de calendario (la misma pieza de la portada del calendario laboral)."""
    M, D = L["meses"], L["dias"]
    return (f'<div class="taco {clase}" aria-hidden="true"><div><p class="m">{M[f.month - 1]} {f.year}</p><p class="d">{f.day}</p>'
            f'<p class="s">{D[f.weekday()]}</p><p class="f">{esc(nombre)}</p></div></div>')


def tacos_html(items, n=8):
    """Próximas fechas como hojas de taco; 'faltan N días' se recalcula en el navegador."""
    M = L["meses"]
    hojas = "".join(f'<li><a href="{it["url"]}"><i>{M[it["fecha"].month - 1][:3]}</i><b>{it["fecha"].day}</b>'
                    f'<span>{esc(it["corto"])}</span><em data-f="{it["fecha"].isoformat()}">{dias_txt(it.get("dias_ref", it["dias"]))}</em></a></li>'
                    for it in items[:n])
    hoy_t, man_t = T("Es hoy", "Today"), T("Mañana", "Tomorrow")
    js = ("<script>(function(){var a=new Date(),h=new Date(a.getFullYear(),a.getMonth(),a.getDate());"
          "document.querySelectorAll('.tacos em[data-f]').forEach(function(e){var p=e.getAttribute('data-f').split('-'),"
          "n=Math.round((new Date(+p[0],+p[1]-1,+p[2])-h)/864e5);"
          f"e.textContent=n<=0?'{hoy_t}':n===1?'{man_t}':" + T("'Faltan '+n+' días'", "'In '+n+' days'") + "})})()</script>")
    return f'<ul class="tacos">{hojas}</ul>{js}'


TEMA_NEUTRO = {"fondo": "#1B3A9E", "texto": "#FFFFFF", "suave": "#C8D3F2", "acento": "#F2C36B", "suelo": "#142C7A", "fuente": "serif"}  # banda cobalto de plantillas/estilo.css


# ---------- Piezas de página ----------
def ics(nombre, f, fin, url):
    fin = (fin or f) + timedelta(days=1)
    uid = f"{f.isoformat()}-{hashlib.sha1(nombre.encode()).hexdigest()[:10]}@calendariohoy"
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Calendario Hoy//Cuenta regresiva//ES\r\nCALSCALE:GREGORIAN\r\n"
            f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:{f.strftime('%Y%m%d')}T000000Z\r\n"
            f"DTSTART;VALUE=DATE:{f.strftime('%Y%m%d')}\r\nDTEND;VALUE=DATE:{fin.strftime('%Y%m%d')}\r\n"
            f"SUMMARY:{nombre}\r\nURL:{url}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


def jsonld(miga, faq, pagina_web=None):
    miga = [m for i, m in enumerate(miga) if i == 0 or m[1] != miga[i - 1][1]]
    datos = ([pagina_web] if pagina_web else []) + [{"@context": "https://schema.org", "@type": "BreadcrumbList",
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(miga)]}]
    if faq:
        datos.append({"@context": "https://schema.org", "@type": "FAQPage",
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    return "".join(f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>' for d in datos)


SCRIPT = """<script>
(function(){
var b=document.body,f=b.getAttribute('data-fecha'),I=%I18N%;
document.addEventListener('visibilitychange',function(){document.documentElement.classList.toggle('quieto',document.hidden)});
var Z=%ZONAS%,tz='';try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
var mio=null;for(var k in Z){if(Z[k].indexOf(tz)>=0)mio=k}
var av=document.getElementById('aviso'),alt=%ALT%,pp=b.getAttribute('data-pais');
if(av&&mio&&alt[mio]&&mio!==pp){var a=document.createElement('a');a.href=alt[mio][1];a.textContent=I.aviso.replace(/%P/g,alt[mio][0]);av.appendChild(a)}
document.querySelectorAll('[data-pais-fila]').forEach(function(el){if(el.getAttribute('data-pais-fila')===mio)el.setAttribute('aria-current','true')});
if(!f)return;
var p=f.split('-'),obj=new Date(+p[0],+p[1]-1,+p[2]);
function pinta(){
 var ahora=new Date(),hoy=new Date(ahora.getFullYear(),ahora.getMonth(),ahora.getDate());
 var n=Math.round((obj-hoy)/864e5),ms=Math.max(0,obj-ahora),h=Math.floor(ms/36e5);
 var t=n<=0?I.hoy:n===1?I.uno:[I.varios[0],String(n),I.varios[2]];
 var num=document.getElementById('num');if(num&&n>=0){num.innerHTML='';if(t[0])num.appendChild(document.createTextNode(t[0]+' '));var bb=document.createElement('b');bb.textContent=t[1];num.appendChild(bb);if(t[2])num.appendChild(document.createTextNode(' '+t[2]))}
 var r=document.getElementById('reloj-txt');if(r)r.textContent=n<=0?I.eldia:Math.floor(h/24)+' d '+(h%24)+' h '+Math.floor(ms%36e5/6e4)+' min';
}
pinta();setInterval(pinta,30000);
})();
</script>"""


def i18n_js():
    return json.dumps({
        "aviso": T("¿Estás en %P? Ver la fecha en %P", "In %P? See the date for %P"),
        "hoy": list(frase_dias(0)), "uno": list(frase_dias(1)), "varios": list(frase_dias(2)),
        "eldia": T("Hoy es el día", "It's today"),
    }, ensure_ascii=False)


def _gramatica(t):
    """Contracciones obligatorias en español: 'de el Día' -> 'del Día', 'a el Día' -> 'al Día'."""
    if LANG != "es":
        return t
    return t.replace(" de el ", " del ").replace(" a el ", " al ").replace("(de el ", "(del ")


def buscador_anio_html(regla, nombre, en_pais, anio, uk=False):
    """Caja '¿Y en otro año?': calcula la fecha en el navegador para reglas fija, enésimo y Pascua."""
    if regla.get("tipo") not in ("fija", "enesimo", "pascua") or regla.get("traslado") or regla.get("domingo"):
        return ""
    loc = "es-ES" if LANG == "es" else ("en-GB" if uk else "en-US")
    r = json.dumps(regla, separators=(",", ":"))
    cap = nombre[0].upper() + nombre[1:]
    plantilla = T(f"{cap} {{y}}{en_pais} cae el {{f}}.", f"{cap} {{y}}{en_pais} is on {{f}}.")
    return (f'<section class="anio-libre"><h2>{T("¿Y en otro año?", "Look up any year")}</h2>'
            f'<form onsubmit="return false"><label for="anio-x">{T("Año", "Year")}</label>'
            f'<input id="anio-x" type="number" inputmode="numeric" min="1583" max="9999" value="{anio + 2}">'
            f'<button type="submit" id="anio-b">{T("Calcular", "Find the date")}</button></form><p id="anio-r" aria-live="polite"></p></section>'
            "<script>(function(){var R=" + r + ",P=" + json.dumps(plantilla) + ",L=" + json.dumps(loc) + ";"
            "function pas(y){var a=y%19,b=Math.floor(y/100),c=y%100,d=Math.floor(b/4),e=b%4,f=Math.floor((b+8)/25),g=Math.floor((b-f+1)/3),"
            "h=(19*a+b-d-g+15)%30,i=Math.floor(c/4),k=c%4,l=(32+2*e+2*i-h-k)%7,m=Math.floor((a+11*h+22*l)/451),"
            "mo=Math.floor((h+l-7*m+114)/31),da=((h+l-7*m+114)%31)+1;return new Date(Date.UTC(y,mo-1,da))}"
            "function fe(y){if(R.tipo=='fija')return new Date(Date.UTC(y,R.mes-1,R.dia));"
            "if(R.tipo=='pascua'){var p=pas(y);p.setUTCDate(p.getUTCDate()+(R.desplazamiento||0));return p}"
            "var w=(R.dia_semana+1)%7;if(R.n>0){var p=new Date(Date.UTC(y,R.mes-1,1));var s=(w-p.getUTCDay()+7)%7+7*(R.n-1);p.setUTCDate(1+s+(R.desplazamiento||0));return p}"
            "var u=new Date(Date.UTC(y,R.mes,0));u.setUTCDate(u.getUTCDate()-((u.getUTCDay()-w+7)%7));return u}"
            "var i=document.getElementById('anio-x'),o=document.getElementById('anio-r');"
            "function go(){var y=parseInt(i.value,10);if(!(y>=1583&&y<=9999)){o.textContent='';return}"
            "var t=new Intl.DateTimeFormat(L,{weekday:'long',day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}).format(fe(y));"
            "o.textContent=P.replace('{y}',y).replace('{f}',t)}"
            "document.getElementById('anio-b').addEventListener('click',go);i.addEventListener('input',go);go()})();</script>")


META_MAX = 158


import imprimible_en as IMP  # noqa: E402  hojas PNG/PDF imprimibles del sitio en inglés (dic 2026)


def anio_imprimible(hoy):
    """Año de la hoja imprimible: el siguiente desde octubre (es cuando se busca 'X 2027 printable')."""
    return hoy.year + 1 if hoy.month >= 10 else hoy.year


def con_imagen(pagina_web, objeto):
    """Añade la hoja imprimible al WebPage del schema."""
    pagina_web["primaryImageOfPage"] = objeto
    pagina_web["image"] = objeto
    return pagina_web


def recortar_meta(desc, maximo=META_MAX):
    """Deja la meta description en frases completas que quepan en el snippet (~155-160 car.).
    Quita frases del final; si lo que queda es corto (<100), corta por palabra con puntos suspensivos."""
    desc = " ".join(desc.split())
    if len(desc) <= maximo:
        return desc
    frases = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9¿¡])", desc)
    out = ""
    for fr in frases:
        cand = f"{out} {fr}".strip()
        if len(cand) > maximo:
            break
        out = cand
    if len(out) >= 100:
        return out
    return desc[:maximo - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def pagina(ctx, tema, titulo, desc, canonical, cuerpo, miga, faq, fecha=None, pais="", alternativas=None, extra_head="", pagina_web=None):
    sitio, base = ctx["sitio"], ctx["base"]
    fuente = "f-serif"  # dic 2026: todas las fechas con Young Serif (Anton se veía a plantilla)
    css = f"{ctx['assets']}/cuentas.css?v={ctx['css_v']}"
    pre = (f'<link rel="preload" href="{ctx["assets"]}/anton.woff2" as="font" type="font/woff2" crossorigin>' if fuente == "f-anton"
           else f'<link rel="preload" href="{ctx["assets"]}/fuentes/youngserif.woff2" as="font" type="font/woff2" crossorigin>')
    script = SCRIPT.replace("%ZONAS%", json.dumps(ctx["zonas"])).replace("%ALT%", json.dumps(alternativas or {}, ensure_ascii=False)).replace("%I18N%", i18n_js())
    u = ctx["rutas"]
    if LANG == "es":
        menu = [(f"{u['sitio']}/hoy-es-festivo/", "¿Hoy es festivo?"), (f"{u['sitio']}/", "Calendario laboral"), (f"{u['sitio']}/calculadora-dias-habiles/", "Días hábiles"), (f"{u['es_base']}/", "Cuenta regresiva"), (f"{u['es_base']}/insertar/", "Ponla en tu web")]
        confianza = [(f"{u['sitio']}/{s}/", n) for s, n in L["confianza"]]
    else:
        menu = [(f"{u['en_root']}/is-today-a-holiday/", "Is today a holiday?"), (f"{u['en_base']}/", "Countdowns"), (f"{u['en_root']}/statutory-holidays/", "Canada stat holidays"), (f"{u['en_root']}/uk-bank-holidays/", "UK bank holidays"),
                (f"{u['en_root']}/us-federal-holidays/", "US federal holidays"),
                (f"{u['en_base']}/embed/", "Add to your site"), (f"{u['es_base']}/", "En español")]
        confianza = [(f"{u['en_root']}/{s}/", n) for s, n in (("about", "About"), ("how-we-verify-dates", "How we verify dates"), ("privacy", "Privacy"), ("terms", "Terms"), ("contact", "Contact"))]
    _h = datetime.now(ZoneInfo("UTC")).date()
    if _h.month == 12 or (_h.month == 1 and _h.day <= 6):  # temporada: enlace a los festivos de Navidad en el menú
        menu.insert(1, (f"{u['sitio']}/festivos-navidad/", "Navidad") if LANG == "es" else (f"{u['en_root']}/christmas-holidays/", "Christmas holidays"))
    enlaces = []
    for href, nombre in menu:
        cur = ' aria-current="page"' if href == canonical else ""
        enlaces.append(f'<a href="{href}"{cur}>{nombre}</a>')
    nav = f'<nav aria-label="{T("Secciones", "Sections")}">{"".join(enlaces)}</nav>'
    pie = "".join(f'<a href="{h}">{n}</a>' for h, n in confianza)
    datos_fecha = f' data-fecha="{fecha.isoformat()}"' if fecha else ""
    if LANG == "en":
        desc = recortar_meta(desc)
    marca_url = f"{sitio}/" if LANG == "es" else f"{base}/"
    marca_txt = "calendariohoy" if LANG == "es" else "calendar today"
    return _gramatica(f"""<!DOCTYPE html>
<html lang="{L['html_lang']}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titulo)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}"><meta name="theme-color" content="{tema['fondo']}">{ADSENSE_META}{PINTEREST_META}<link rel="preload" href="{ctx['assets']}/fuentes/firasans-400.woff2" as="font" type="font/woff2" crossorigin><link rel="icon" href="{ctx['assets']}/favicon.svg" type="image/svg+xml"><link rel="icon" href="{ctx['assets']}/favicon-48.png" sizes="48x48"><link rel="icon" href="{ctx['assets']}/icon-192.png" sizes="192x192"><link rel="apple-touch-icon" href="{ctx['assets']}/apple-touch-icon.png">
<meta property="og:type" content="website"><meta property="og:title" content="{esc(titulo)}"><meta property="og:url" content="{canonical}">
{pre}<link rel="stylesheet" href="{css}">{extra_head}{jsonld(miga, faq, pagina_web)}</head>
<body class="{fuente}" style="{estilo_tema(tema)}"{datos_fecha} data-pais="{pais}">
{cuerpo['cielo']}
<header class="w cab"><a class="marca" href="{marca_url}"><i aria-hidden="true"></i>{marca_txt}</a>{nav}</header>
<main>
{cuerpo['main']}
</main>
<footer class="w pie">{pie}<span>{L['pie']}</span></footer>
{script}
{ADSENSE_JS if L['html_lang'].startswith('es') else ''}
{cf_beacon(_CFG_CF.get('cf_beacon' if LANG == 'es' else 'cf_beacon_en', ''))}
</body></html>
""")


def lista_html(filas):
    return f'<ul class="lista">{"".join(filas)}</ul>'


def fila(url, titulo, sub, derecha, pais_fila="", actual=False):
    attr = (f' data-pais-fila="{pais_fila}"' if pais_fila else "") + (' aria-current="page"' if actual else "")
    der = f"<strong>{esc(derecha)}</strong>" if derecha else ""
    return f'<li><a href="{url}"{attr}><span>{esc(titulo)}<small>{esc(sub)}</small></span>{der}</a></li>'


def lista_proximas(items, actual_url):
    return lista_html([fila(it["url"], it["corto"], larga(it["fecha"]), dias_txt(it.get("dias_ref", it["dias"])), actual=it["url"] == actual_url) for it in items])


def relacionadas_html(ev_id, pais, por_ev, base, root=""):
    """'Fechas relacionadas': enlaza a la versión del mismo país si existe; si no, a la página general.
    En inglés añade al final las páginas fuera de los eventos que tienen relación (ENLACES_EXTRA_EN)."""
    filas = []
    for rid in RELACIONADAS.get(ev_id, []):
        pg = por_ev.get((rid, pais)) or por_ev.get((rid, None)) or por_ev.get((rid, "*"))
        if not pg:
            continue
        sub = (larga(pg["fecha"]) if not pg.get("resumen") else T("Fecha según el país", "Date by country"))
        der = "" if pg.get("estado") or pg.get("resumen") else dias_txt(pg.get("dias_ref", pg["dias"]))
        filas.append(fila(pg["url"], pg["corto"], sub, der))
    if LANG == "en" and root:
        for clave in ENLACES_EXTRA_EN.get(ev_id, []):
            slug, nombre, sub = PAGINAS_EXTRA_EN[clave]
            filas.append(fila(f"{root}/{slug}/", nombre, sub, ""))
    return f'<section><h2>{T("Fechas relacionadas", "Related dates")}</h2>{lista_html(filas)}</section>' if filas else ""


def faq_html(faq):
    return (f'<section class="faq"><h2>{T("Preguntas frecuentes", "Frequently asked questions")}</h2>'
            + "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faq) + "</section>")


def fuentes_html(ev, hoy):
    items = "".join(f'<li><a href="{u}" rel="nofollow noopener">{esc(t)}</a></li>' for t, u in ev.get("fuentes", []))
    rev = ev.get("revisado")
    revisado = T(f"Regla verificada el {larga(date.fromisoformat(rev))}. ", f"Rule checked on {larga(date.fromisoformat(rev))}. ") if rev else ""
    lista = f'<ul>{items}</ul>' if items else ""
    return (f'<div class="fuentes"><h2>{T("Fuentes y actualización", "Sources and updates")}</h2>{lista}'
            f'<p>{revisado}{T("Página actualizada el", "Page updated on")} <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>. '
            f'{T("Las fechas se calculan con la regla de cada país y se recalculan cada día.", "Dates are calculated from each country’s rule and recalculated every day.")}</p></div>')


_CONTENIDO_EN = None


def contenido_en(clave, grupo="eventos"):
    """Texto propio de una página en inglés (data/cuentas/en/contenido.json): secciones, faq y fuentes. {} si no hay o en español."""
    global _CONTENIDO_EN
    if LANG != "en":
        return {}
    if _CONTENIDO_EN is None:
        _CONTENIDO_EN = json.loads((RAIZ / "data/cuentas/en/contenido.json").read_text(encoding="utf-8"))
    return _CONTENIDO_EN[grupo].get(clave, {})


def contenido_lugar(grupo, slug, anios):
    """Texto propio de una provincia de Canadá o nación del Reino Unido (contenido-lugares.json), sin las secciones de otros años."""
    cont = json.loads((RAIZ / "data/cuentas/en/contenido-lugares.json").read_text(encoding="utf-8"))[grupo][slug]
    return {**cont, "secciones": [s for s in cont["secciones"] if s.get("anio", anios[0]) in anios]}


def _rico(t, root):
    """**negrita**, *cursiva* y [enlace](/ruta/) a HTML, con el texto escapado."""
    t = esc(t)
    t = re.sub(r"\[([^\]]+)\]\((/[^)]*)\)", lambda m: f'<a href="{root}{m[2]}">{m[1]}</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", t)


CSS_TXT = ('<style>.txt p,.txt li{line-height:1.65}.txt p{margin:0 0 12px}.txt ul{margin:0 0 12px;padding-left:20px}.txt li{margin:0 0 7px}'
           '.txt-t{overflow-x:auto;margin:4px 0 14px}.txt-t table{border-collapse:collapse;width:100%;font-size:15px}'
           '.txt-t th,.txt-t td{padding:9px 14px 9px 0;border-bottom:1px solid var(--linea);text-align:left;vertical-align:top}'
           '.txt-t thead th{font-size:13px;color:var(--suave)}.txt-t tbody th{font-weight:600}.papel>.w>.txt{margin-top:36px;max-width:80ch}.papel>.w>.txt .txt-t{max-width:none}</style>')


def secciones_html(cont, root, mitad=None):
    """Secciones de contenido.json: párrafos, listas y tablas (la primera fila es la cabecera).
    mitad=0 o 1 da la primera o la segunda parte, para repartir el texto entre las dos columnas."""
    secs = cont.get("secciones", [])
    if mitad is not None:
        corte = (len(secs) + 1) // 2
        secs = secs[corte:] if mitad else secs[:corte]
    if not secs:
        return ""
    out = ""
    for s in secs:
        out += f'<section class="txt"><h2>{esc(s["h2"])}</h2>'
        for b in s["bloques"]:
            if isinstance(b, str):
                out += f"<p>{_rico(b, root)}</p>"
            elif "lista" in b:
                out += "<ul>" + "".join(f"<li>{_rico(x, root)}</li>" for x in b["lista"]) + "</ul>"
            else:
                cab, *filas = b["tabla"]
                out += ('<div class="txt-t"><table><thead><tr>' + "".join(f'<th scope="col">{_rico(c, root)}</th>' for c in cab) + "</tr></thead><tbody>"
                        + "".join(f'<tr><th scope="row">{_rico(f[0], root)}</th>' + "".join(f"<td>{_rico(c, root)}</td>" for c in f[1:]) + "</tr>" for f in filas)
                        + "</tbody></table></div>")
        out += "</section>"
    return CSS_TXT + out


def con_fuentes(ev, cont):
    """Evento con las fuentes del texto propio añadidas a las de la fecha (sin repetir URL)."""
    if not cont.get("fuentes"):
        return ev
    vistas = {x[1] for x in ev.get("fuentes", [])}
    return {**ev, "fuentes": ev.get("fuentes", []) + [x for x in cont["fuentes"] if x[1] not in vistas]}


def redireccion_html(destino, titulo):
    """Página puente para una URL fusionada (GitHub Pages no permite un 301)."""
    return (f'<!DOCTYPE html>\n<html lang="{L["html_lang"]}"><head><meta charset="utf-8"><title>{esc(titulo)}</title>{PINTEREST_META}'
            f'<link rel="canonical" href="{destino}"><meta http-equiv="refresh" content="0; url={destino}"></head>'
            f'<body><p>This page has moved: <a href="{destino}">{esc(titulo)}</a></p></body></html>\n')


# Páginas por país fusionadas en la del evento: mismo día en los dos países (dic 2026)
FUSIONADAS_EN = {"fathers-day": ["us", "uk"]}


def hitos_html(hitos, hoy):
    """Fechas clave como fichas: etiqueta, día y mes, y cuánto falta."""
    if not hitos:
        return ""
    D, M = L["dias"], L["meses"]
    fichas = []
    for h in sorted(hitos, key=lambda h: h[1]):
        etiqueta, fh, url = h[0], h[1], (h[2] if len(h) > 2 else "")
        nd = (fh - hoy).days
        dia = T(f"{fh.day} de {M[fh.month - 1]}", f"{M[fh.month - 1]} {fh.day}" if _ESTILO_FECHA != "uk" else f"{fh.day} {M[fh.month - 1]}")
        cuando = T("hoy", "today") if nd == 0 else T("mañana", "tomorrow") if nd == 1 else (T("en ", "in ") + dias_txt(nd)) if nd > 0 else ""
        sub = f"{D[fh.weekday()]} {fh.year}" + (f"<i>{esc(cuando)}</i>" if cuando else "")
        cuerpo = f'<span>{esc(etiqueta)}</span><strong>{esc(dia)}</strong><small>{sub}</small>'
        fichas.append(f'<li><a href="{url}">{cuerpo}</a></li>' if url else f'<li>{cuerpo}</li>')
    return f'<ul class="hitos">{"".join(fichas)}</ul>'


def heroe(h1, dias, respuesta, extras, ics_url, taco=""):
    a, n, d = frase_dias(dias)
    reloj = T("Hoy es el día", "It's today") if dias <= 0 else f"{dias} d"
    num = (f"{a} " if a else "") + f"<b>{n}</b>" + (f" {d}" if d else "")
    return (f'<section class="w heroe{" con-taco" if taco else ""}"><div class="heroe-t"><h1>{esc(h1)}</h1>'
            f'<p class="num" id="num">{num}</p>'
            f'<p class="detalle respuesta">{esc(respuesta)}</p>' + extras +
            f'<p class="reloj"><span>{T("Exacto", "Exactly")}: <span id="reloj-txt">{reloj}</span></span><a class="ics" href="{ics_url}" download>{T("Añadir a mi calendario", "Add to my calendar")}</a></p>'
            f'<p class="aviso" id="aviso"></p></div>{taco}</section>')


# ---------- Contador para insertar ----------
CONTADOR_JS = r"""(function(){
var nodos=document.querySelectorAll('.calendariohoy-contador:not([data-listo])'),cache={};
function cargar(u){if(!cache[u])cache[u]=fetch(u).then(function(r){return r.json()});return cache[u]}
nodos.forEach(function(el){
 el.setAttribute('data-listo','1');
 cargar(el.getAttribute('data-datos')).then(function(D){
  var e=D.eventos[el.getAttribute('data-id')];if(!e)return;
  var p=e.fecha.split('-'),obj=new Date(+p[0],+p[1]-1,+p[2]),a=new Date(),hoy=new Date(a.getFullYear(),a.getMonth(),a.getDate());
  var n=Math.round((obj-hoy)/864e5),t=n<=0?D.i18n.hoy:n===1?D.i18n.uno:[D.i18n.varios[0],String(n),D.i18n.varios[2]];
  var link=el.querySelector('a');var caja=document.createElement('div');
  caja.setAttribute('style','font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;background:'+e.fondo+';color:'+e.texto+';border-radius:14px;padding:16px 18px;max-width:420px;line-height:1.3');
  var num=document.createElement('div');num.setAttribute('style','font-size:40px;font-weight:800;letter-spacing:-.01em');
  if(t[0])num.appendChild(document.createTextNode(t[0]+' '));var b=document.createElement('span');b.style.color=e.acento;b.textContent=t[1];num.appendChild(b);if(t[2])num.appendChild(document.createTextNode(' '+t[2]));
  var txt=document.createElement('div');txt.setAttribute('style','font-size:16px;margin-top:4px');txt.textContent=e.frase;
  caja.appendChild(num);caja.appendChild(txt);
  if(link){link.setAttribute('style','display:inline-block;margin-top:8px;font-size:13px;color:'+e.texto);caja.appendChild(link)}
  el.innerHTML='';el.appendChild(caja);
 }).catch(function(){});
});
})();
"""


def snippet(ctx, ev_id, url, enlace_txt):
    return (f'<div class="calendariohoy-contador" data-datos="{ctx["base"]}/datos.json" data-id="{ev_id}">'
            f'<a href="{url}">{esc(enlace_txt)}</a></div>\n'
            f'<script src="{ctx["assets"]}/contador.js" async></script>')


# ---------- Generación de una sección ----------
# Fechas relacionadas: quien entra a una ve las que suelen buscarse junto a ella (dic 2026, #36 de la lista)
RELACIONADAS = {
    "thanksgiving": ["black-friday", "cyber-monday", "christmas"], "black-friday": ["thanksgiving", "cyber-monday", "christmas"],
    "cyber-monday": ["black-friday", "thanksgiving", "christmas"], "christmas": ["new-year", "thanksgiving", "black-friday"],
    "new-year": ["christmas", "mlk-day", "valentines"], "mlk-day": ["presidents-day", "new-year"], "presidents-day": ["mlk-day", "valentines"],
    "valentines": ["super-bowl", "presidents-day", "mardi-gras"], "mardi-gras": ["pancake-day", "easter", "st-patricks-day"],
    "pancake-day": ["mardi-gras", "easter", "mothers-day"], "st-patricks-day": ["mardi-gras", "easter", "valentines"],
    "easter": ["mardi-gras", "pancake-day", "mothers-day"], "mothers-day": ["fathers-day", "easter", "memorial-day"],
    "memorial-day": ["fourth-of-july", "labor-day", "mothers-day"], "fathers-day": ["mothers-day", "juneteenth", "fourth-of-july", "first-day-of-summer"],
    "juneteenth": ["fourth-of-july", "fathers-day"], "fourth-of-july": ["juneteenth", "memorial-day", "labor-day"],
    "labor-day": ["memorial-day", "fourth-of-july", "columbus-day", "first-day-of-fall"], "columbus-day": ["veterans-day", "halloween"],
    "halloween": ["bonfire-night", "thanksgiving", "christmas"], "bonfire-night": ["halloween", "christmas"],
    "veterans-day": ["columbus-day", "thanksgiving"], "super-bowl": ["valentines", "presidents-day", "mardi-gras"],
    "chinese-new-year": ["valentines", "super-bowl", "groundhog-day"], "groundhog-day": ["super-bowl", "valentines", "chinese-new-year"],
    "first-day-of-spring": ["easter", "st-patricks-day", "first-day-of-summer"], "first-day-of-summer": ["fourth-of-july", "fathers-day", "first-day-of-fall"],
    "first-day-of-fall": ["halloween", "labor-day", "first-day-of-winter"], "first-day-of-winter": ["christmas", "new-year", "first-day-of-spring"],
    "candelaria": ["reyes", "san-valentin", "carnaval"],
    "inicio-invierno": ["navidad", "anio-nuevo", "inicio-primavera"], "inicio-primavera": ["semana-santa", "dia-madre", "inicio-verano"],
    "inicio-verano": ["dia-padre", "inicio-otono", "inicio-invierno"], "inicio-otono": ["halloween", "inicio-invierno", "inicio-primavera"],
    "navidad": ["anio-nuevo", "reyes", "vacaciones-invierno-sep"], "anio-nuevo": ["navidad", "reyes", "san-valentin"],
    "reyes": ["navidad", "anio-nuevo", "candelaria"], "vacaciones-invierno-sep": ["navidad", "anio-nuevo", "reyes"],
    "san-valentin": ["amor-amistad", "carnaval", "dia-mujer"], "carnaval": ["semana-santa", "dia-mujer", "san-valentin"],
    "dia-mujer": ["dia-hombre", "dia-madre", "carnaval"], "semana-santa": ["vacaciones-semana-santa-sep", "carnaval", "dia-madre"],
    "vacaciones-semana-santa-sep": ["semana-santa", "dia-madre"], "dia-madre": ["dia-padre", "dia-nino", "dia-mujer"],
    "dia-padre": ["dia-madre", "dia-hombre", "dia-nino"], "dia-nino": ["dia-madre", "dia-padre", "halloween"],
    "dia-hombre": ["dia-mujer", "dia-padre"], "amor-amistad": ["san-valentin", "halloween", "navidad"],
}


# Enlaces del cuerpo a páginas que no son eventos y casi no reciben enlaces internos (diagnóstico SEO 19 dic 2026:
# daylight-saving-time y ramadan con 1, calculadora y luna llena con 2). Solo desde eventos con relación real de fecha o tema.
PAGINAS_EXTRA_EN = {
    "dst": ("daylight-saving-time", "Daylight saving time", "When the clocks change in the US and the UK"),
    "ramadan": ("ramadan", "Ramadan 2027", "Start date, Eid al-Fitr and countdown"),
    "luna": ("full-moon-calendar", "Full moon calendar", "Every full moon of the year, with US times"),
    "calc": ("days-until-calculator", "Days until calculator", "Count the days to any other date"),
    "hoy": ("is-today-a-holiday", "Is today a holiday?", "Live answer for the US, Canada and the UK"),
}
ENLACES_EXTRA_EN = {
    # Cambio de hora: EE. UU. en marzo y noviembre; Reino Unido el último domingo de marzo y de octubre
    "first-day-of-spring": ["dst", "luna"], "st-patricks-day": ["dst"], "easter": ["dst", "luna"],
    "first-day-of-fall": ["dst", "luna"], "halloween": ["dst", "calc"], "bonfire-night": ["dst"], "veterans-day": ["dst"],
    "first-day-of-summer": ["luna"], "first-day-of-winter": ["luna"],
    # Ramadán 2027 empieza el 8 feb: coincide con Mardi Gras, Pancake Day y el Año Nuevo chino (calendario lunar)
    "mardi-gras": ["ramadan"], "pancake-day": ["ramadan"], "chinese-new-year": ["ramadan", "luna"],
    # Cuentas regresivas con más búsquedas: llevan a la calculadora para cualquier otra fecha
    "christmas": ["calc", "hoy"], "new-year": ["calc", "hoy"], "thanksgiving": ["calc"], "fourth-of-july": ["calc"],
    "valentines": ["calc"], "mothers-day": ["calc"], "fathers-day": ["calc"],
}


_US_CSS = ('<style>.res-t{overflow-x:auto;margin:10px 0 4px}.res-t table{border-collapse:collapse;font-size:15px;min-width:460px;width:100%}'
           '.res-t th,.res-t td{padding:9px 10px 9px 0;border-bottom:1px solid var(--linea);text-align:left;white-space:nowrap}'
           '.res-t thead th{font-size:13px;color:var(--suave);font-weight:600}.res-t tbody th{font-weight:600}.res-f{font-size:14px;color:var(--suave)}</style>')
_US_SIN_BOLSA = {"columbus", "veterans"}  # NYSE y Nasdaq abren (calendario NYSE 2026-2028)
_CIERRES_CACHE = {}


def _estados_txt(si, no):
    """'in 15 states: A, B…' / 'in 41 states, all except A…' según cuál de las dos listas sea corta; '' si no cierra ninguno."""
    y_ = lambda lst: lst[0] if len(lst) == 1 else ", ".join(lst[:-1]) + " and " + lst[-1]
    total = len(si) + len(no)
    if not si:
        return ""
    if not no:
        return f"in all {total} states"
    if len(no) <= 12 and len(no) < len(si):
        return f"in {len(si)} states, all except {y_(no)}"
    if len(si) <= 16:
        return f"in {y_(si)}" if len(si) <= 3 else f"in {len(si)} states: {y_(si)}"
    return f"in {len(si)} of the {total} states"


def _us_cierres_html(ev_slug, anios, u, hoy):
    """Qué cierra en un festivo federal de EE. UU.: oficinas federales, bancos (Fed K.8), bolsa (NYSE), correo y oficinas estatales."""
    fed = next((x for x in US_FEDERALES if x[4] == ev_slug), None)
    if not fed or LANG != "en":
        return ""
    fid, legal, comun = fed[0], fed[1], fed[2]
    corta = lambda d: f"{L['dias'][d.weekday()][:3]}, {L['meses'][d.month - 1][:3]} {d.day}"
    filas = ""
    for fy in anios:
        fo = _us_observado(fy)
        if fy.weekday() == 6:
            banco = corta(fy + timedelta(days=1))
        elif fy.weekday() == 5:
            banco = "None (open Fri)"
        else:
            banco = corta(fy)
        bolsa = "Open" if fid in _US_SIN_BOLSA else corta(fo)
        filas += f'<tr><th scope="row">{fy.year}</th><td>{esc(corta(fy))}</td><td>{esc(corta(fo))}</td><td>{esc(banco)}</td><td>{esc(bolsa)}</td></tr>'
    tabla = (f'<div class="res-t"><table><thead><tr><th>Year</th><th>Holiday</th><th>Federal offices closed</th><th>Banks closed</th><th>Stock market closed</th></tr></thead>'
             f'<tbody>{filas}</tbody></table></div>')
    f0 = anios[0]
    fo0 = _us_observado(f0)
    if "d" not in _CIERRES_CACHE:
        _CIERRES_CACHE["d"] = _hoy_datos(u, hoy)
    datos = _CIERRES_CACHE["d"]
    cerrados, abiertos = [], []
    for k, v in datos.items():
        if not k.startswith("us-") or k == "us-banks":
            continue
        (cerrados if any(i in v["d"] for i in {f0.isoformat(), fo0.isoformat()}) else abiertos).append(v["c"])
    if not cerrados and not abiertos:
        estados = ""
    elif not cerrados:
        estados = f"In {f0.year}, no state closes its state offices for it."
    else:
        estados = f"In {f0.year}, state government offices close {_estados_txt(cerrados, abiertos)}."
    bolsa_txt = ("The New York Stock Exchange and Nasdaq stay open: it is one of the federal holidays that Wall Street does not observe."
                 if fid in _US_SIN_BOLSA else "The New York Stock Exchange and Nasdaq close on the same weekday as federal offices.")
    texto = (f"{comun} is a federal holiday (its legal name is {legal}). Federal offices close, and the U.S. Postal Service does not deliver regular mail. "
             f"Banks that follow the Federal Reserve schedule close too, except when the holiday falls on a Saturday: then federal offices take the Friday off "
             f"but banks stay open. {bolsa_txt} {estados} Schools and private employers set their own schedules.")
    return (f'<section><h2>What is closed on {esc(fed[2])}</h2><p>{esc(texto)}</p>{tabla}'
            f'<p class="res-f">Sources: <a href="https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/" rel="nofollow noopener">OPM</a>, '
            f'<a href="https://www.federalreserve.gov/aboutthefed/k8.htm" rel="nofollow noopener">Federal Reserve K.8</a>, '
            f'<a href="https://www.nyse.com/markets/hours-calendars" rel="nofollow noopener">NYSE holidays</a> and each '
            f'<a href="{u["en_root"]}/us-state-holidays/">state page</a>.</p></section>')


_ANIO_NUEVO_LUGARES = [  # (inglés, español, zona IANA), de este a oeste
    ("Kiritimati (Kiribati)", "Kiritimati (Kiribati)", "Pacific/Kiritimati"),
    ("Chatham Islands (New Zealand)", "Islas Chatham (Nueva Zelanda)", "Pacific/Chatham"),
    ("Auckland, New Zealand", "Auckland, Nueva Zelanda", "Pacific/Auckland"),
    ("Sydney, Australia", "Sídney, Australia", "Australia/Sydney"),
    ("Tokyo, Japan", "Tokio, Japón", "Asia/Tokyo"),
    ("Beijing, China", "Pekín, China", "Asia/Shanghai"),
    ("New Delhi, India", "Nueva Delhi, India", "Asia/Kolkata"),
    ("Dubai, UAE", "Dubái, Emiratos Árabes", "Asia/Dubai"),
    ("Moscow, Russia", "Moscú, Rusia", "Europe/Moscow"),
    ("Paris, France", "Madrid, España", "Europe/Madrid"),
    ("London, UK", "Londres, Reino Unido", "Europe/London"),
    ("Rio de Janeiro, Brazil", "Buenos Aires, Argentina", "America/Argentina/Buenos_Aires"),
    ("New York, US", "Bogotá, Colombia", "America/Bogota"),
    ("Chicago, US", "Ciudad de México", "America/Mexico_City"),
    ("Denver, US", "Denver, EE. UU.", "America/Denver"),
    ("Los Angeles, US", "Los Ángeles, EE. UU.", "America/Los_Angeles"),
    ("Anchorage, Alaska", "Anchorage, Alaska", "America/Anchorage"),
    ("Honolulu, Hawaii", "Honolulú, Hawái", "Pacific/Honolulu"),
    ("Pago Pago, American Samoa", "Pago Pago, Samoa Americana", "Pacific/Pago_Pago"),
]
_ZONA_EN = {"Rio de Janeiro, Brazil": "America/Sao_Paulo", "New York, US": "America/New_York", "Chicago, US": "America/Chicago", "Paris, France": "Europe/Paris"}


def _anio_nuevo_html(f):
    """Año Nuevo en el mundo: a qué hora llega la medianoche en cada lugar, vista desde Nueva York y Londres (o Madrid y México)."""
    from datetime import datetime as _dt
    ref = [("New York", "America/New_York"), ("London", "Europe/London")] if LANG == "en" else [("Madrid", "Europe/Madrid"), ("Ciudad de México", "America/Mexico_City")]
    filas = []
    for en, es_, zona in _ANIO_NUEVO_LUGARES:
        z = _ZONA_EN.get(en, zona) if LANG == "en" else zona
        medianoche = _dt(f.year, f.month, f.day, tzinfo=ZoneInfo(z))
        celdas = []
        for _, rz in ref:
            t = medianoche.astimezone(ZoneInfo(rz))
            if LANG == "en":
                h = t.strftime("%I:%M %p").lstrip("0").replace(":00", "")
                dia = f"{L['dias'][t.weekday()][:3]} {L['meses'][t.month - 1][:3]} {t.day}"
            else:
                h = t.strftime("%H:%M")
                dia = f"{L['dias'][t.weekday()][:3]}. {t.day} {L['meses'][t.month - 1][:3]}."
            celdas.append(f"{h}<small>{dia}</small>")
        filas.append((en if LANG == "en" else es_, celdas, medianoche))
    cab = "".join(f"<th>{esc(T('Hora en ', 'Time in ') + n)}</th>" for n, _ in ref)
    tabla = ('<div class="an-w"><table class="an"><thead><tr><th>' + T("Lugar", "Place") + f"</th>{cab}</tr></thead><tbody>"
             + "".join(f'<tr><th scope="row">{esc(n)}</th>' + "".join(f"<td>{c}</td>" for c in cs) + "</tr>" for n, cs, _ in filas) + "</tbody></table></div>")
    primero, ultimo = filas[0], filas[-1]
    horas = round((ultimo[2] - primero[2]).total_seconds() / 3600)
    t0 = primero[2].astimezone(ZoneInfo(ref[0][1]))
    if LANG == "en":
        texto = (f"The first inhabited place to reach {f.year} is Kiritimati, in Kiribati, at {t0.strftime('%I:%M %p').lstrip('0').replace(':00', '')} on "
                 f"{L['dias'][t0.weekday()]}, {L['meses'][t0.month - 1]} {t0.day}, New York time. The last is American Samoa, {horas} hours later. "
                 "The uninhabited Baker and Howland Islands, at UTC−12, are the very last spots on the calendar.")
        faq = [("Which country celebrates New Year first?",
                f"Kiribati: its Line Islands, including Kiritimati, are at UTC+14 and reach midnight first. In New York that is {t0.strftime('%I:%M %p').lstrip('0').replace(':00', '')} "
                f"on {L['meses'][t0.month - 1]} {t0.day}. New Zealand follows about one to two hours later, then Australia's east coast."),
               ("Which is the last place to celebrate New Year?",
                f"American Samoa, at UTC−11, is the last inhabited place: midnight there comes {horas} hours after Kiritimati. Baker and Howland Islands, at UTC−12, are uninhabited.")]
        h2 = f"New Year {f.year} around the world"
    else:
        t0m = primero[2].astimezone(ZoneInfo(ref[0][1]))
        texto = (f"El primer lugar habitado que llega a {f.year} es Kiritimati, en Kiribati: a las {t0m.strftime('%H:%M')} del "
                 f"{L['dias'][t0m.weekday()]} {t0m.day} de {L['meses'][t0m.month - 1]} en Madrid. El último es Samoa Americana, {horas} horas después.")
        faq = [("¿Qué país recibe primero el Año Nuevo?",
                f"Kiribati: las islas de la Línea, como Kiritimati, están en UTC+14 y llegan primero a la medianoche. En Madrid son las {t0m.strftime('%H:%M')} del {t0m.day} de {L['meses'][t0m.month - 1]}. "
                "Le siguen Nueva Zelanda y la costa este de Australia."),
               ("¿Cuál es el último lugar en recibir el Año Nuevo?",
                f"Samoa Americana, en UTC−11, es el último lugar habitado: allí la medianoche llega {horas} horas después que en Kiritimati.")]
        h2 = f"Año Nuevo {f.year} en el mundo"
    css = ('<style>.an-w{overflow-x:auto;margin:10px 0 4px}.an{border-collapse:collapse;width:100%;font-size:15px}'
           '.an td,.an th{padding:9px 10px 9px 0;border-bottom:1px solid var(--linea);text-align:left;vertical-align:top}'
           '.an thead th{font-size:13px;color:var(--suave);font-weight:600}.an tbody th{font-weight:600}.an td small{display:block;font-size:12.5px;color:var(--suave)}</style>')
    return (css + f'<section><h2>{esc(h2)}</h2><p>{esc(texto)}</p>{tabla}</section>', faq)


def _resumen_extra(ev, orden, anio, nombre_p):
    """Regla de cada país y fechas de los próximos cinco años, para las páginas resumen de eventos con varios países."""
    M = L["meses"]

    def corta(f):
        return T(f"{f.day} {M[f.month - 1][:3]}.", f"{M[f.month - 1][:3]} {f.day}")
    reglas = "".join(f"<li><b>{esc(nombre_p(q))}:</b> {esc(describe(regla_para(ev, q)))}.</li>" for q, _ in orden)
    anios = list(range(anio, anio + 5))
    filas = ""
    for q, _ in orden:
        celdas = ""
        for y in anios:
            try:
                celdas += f"<td>{corta(fecha_de(regla_para(ev, q), y))}</td>"
            except Exception:
                celdas += "<td>—</td>"
        filas += f"<tr><th scope=\"row\">{esc(nombre_p(q))}</th>{celdas}</tr>"
    tabla = (f'<div class="res-t"><table><thead><tr><th>{T("País", "Country")}</th>' + "".join(f"<th>{y}</th>" for y in anios) + f"</tr></thead><tbody>{filas}</tbody></table></div>")
    css = ('<style>.res-t{overflow-x:auto;margin:6px 0 4px}.res-t table{border-collapse:collapse;font-size:15px;min-width:460px;width:100%}'
           '.res-t th,.res-t td{padding:9px 10px 9px 0;border-bottom:1px solid var(--linea);text-align:left;white-space:nowrap}'
           '.res-t thead th{font-size:13px;color:var(--suave);font-weight:600}.res-t tbody th{font-weight:600}.res-reglas{padding-left:18px}.res-reglas li{margin:0 0 6px}</style>')
    return (css + f'<section><h2>{T("Cómo se fija la fecha en cada país", "How each country sets the date")}</h2><ul class="res-reglas">{reglas}</ul></section>'
            f'<section><h2>{T("Fechas de los próximos cinco años", "Dates for the next five years")}</h2>{tabla}</section>')

def generar(lang, cfg, args, salida_raiz):
    global _ESTILO_FECHA
    set_idioma(lang)
    u = rutas(cfg, args)
    sitio = u["sitio"]
    base = u["es_base"] if lang == "es" else u["en_base"]
    base_es = u["es_base"]
    separado = lang == "en" and u["separado"]
    salida = salida_raiz if separado else salida_raiz / L["seccion"]
    paises = json.loads((L["datos"] / "paises.json").read_text(encoding="utf-8"))
    eventos = json.loads((L["datos"] / "eventos.json").read_text(encoding="utf-8"))["eventos"]
    def hoy_de(zona):
        if args.hoy:
            return date.fromisoformat(args.hoy)
        if getattr(args, "ahora", None):
            return datetime.fromisoformat(args.ahora).astimezone(ZoneInfo(zona)).date()
        return datetime.now(ZoneInfo(zona)).date()
    hoy_general = hoy_de(L["zona"])
    ctx = {"sitio": sitio, "base": base, "base_es": base_es, "rutas": u, "assets": u["es_base"] if lang == "es" else u["en_assets"],
           "css_v": cfg["_css_v"], "zonas": {k: v["zonas_js"] for k, v in paises.items()}}
    nombre_p = lambda p: paises[p].get("etiqueta", paises[p]["nombre"])

    def local(ev, p):
        """Nombre propio del evento en un país (p. ej. "Carnaval de Barranquilla" en Colombia)."""
        o = ev.get("por_pais", {}).get(p) if p else None
        return {**ev, **o} if o else ev

    def etiqueta(ev, q):
        o = ev.get("por_pais", {}).get(q)
        return f"{nombre_p(q)}: {o['corto']}" if o and o.get("corto") else nombre_p(q)

    for ev in eventos:
        for p, lim in ev.get("revisar", {}).items():
            if hoy_general >= date.fromisoformat(lim):
                print(f"::warning::Revisar la regla de {ev['corto']} ({p}) antes de {lim} en {L['datos']}/eventos.json")

    if separado:
        limpiar_raiz_en(salida)
    elif salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True, exist_ok=True)

    pags = []
    for ev in eventos:
        if "todos" in ev["reglas"]:
            pags.append({"ev": ev, "pais": None, "url": f"{base}/{ev['slug']}/", "ruta": ev["slug"]})
        elif len(ev["reglas"]) == 1:
            (p,) = ev["reglas"].keys()
            pags.append({"ev": ev, "pais": p, "url": f"{base}/{ev['slug']}/", "ruta": ev["slug"], "unico": True})
        else:
            pags.append({"ev": ev, "pais": None, "url": f"{base}/{ev['slug']}/", "ruta": ev["slug"], "resumen": True})
            for p in ev["reglas"]:
                pags.append({"ev": ev, "pais": p, "url": f"{base}/{ev['slug']}/{paises[p]['slug']}/", "ruta": f"{ev['slug']}/{paises[p]['slug']}"})
    for pg in pags:
        ev, p = pg["ev"], pg["pais"]
        hoy = hoy_de(paises[p]["zona"]) if p else hoy_general
        if pg.get("resumen"):
            pg["fechas"] = {q: proxima(r, hoy_de(paises[q]["zona"])) for q, r in ev["reglas"].items()}
            pg["fecha"] = min(pg["fechas"].values())
        else:
            pg["fecha"] = proxima(regla_para(ev, p), hoy, ev.get("fin"))
            fin_pg = fin_para(ev, pg["fecha"]) or pg["fecha"]
            pg["estado"] = "pasado" if fin_pg < hoy else ("curso" if pg["fecha"] < hoy else "")
        pg["dias"] = (pg["fecha"] - hoy).days
        # En listas que mezclan países, todos cuentan desde el mismo "hoy" (zona del sitio):
        # así dos fechas iguales (Pancake Day en Reino Unido y Mardi Gras en EE. UU.) muestran los mismos días.
        pg["dias_ref"] = (pg["fecha"] - hoy_general).days
        pg["hoy"] = hoy
        pg["corto"] = local(ev, p)["corto"] + (f" ({nombre_p(p)})" if p and not pg.get("unico") else "")
    proximas = sorted([pg for pg in pags if not pg.get("resumen") and not pg.get("estado")], key=lambda x: (x["dias_ref"], x["corto"]))
    por_ev = {(pg["ev"]["id"], pg["pais"]): pg for pg in pags}
    por_ev.update({(pg["ev"]["id"], "*"): pg for pg in pags if pg["url"] == f"{base}/{pg['ev']['slug']}/"})  # página principal de cada fecha

    urls, datos_widget = [], {}
    for i, pg in enumerate(pags):
        ev_base, p, f, n, hoy = pg["ev"], pg["pais"], pg["fecha"], pg["dias"], pg["hoy"]
        ev = local(ev_base, p)
        _ESTILO_FECHA = paises[p].get("estilo_fecha") if p else None
        tema = ev["tema"]
        anio = f.year
        pais_n = paises[p]["nombre"] if p else ""
        en_pais = (f" en {pais_n}" if LANG == "es" else f" in {pais_n}") if p else ""
        nombre_cap = ev["nombre"][0].upper() + ev["nombre"][1:]
        cuando = ev.get("enfoque") == "cuando"
        cont = contenido_en(pg["ruta"] if p and not pg.get("unico") else ev_base["id"])
        destino = salida / pg["ruta"]
        destino.mkdir(parents=True, exist_ok=True)
        miga = [(L["marca_inicio"], f"{sitio}/" if LANG == "es" else f"{base}/"), (L["marca_seccion"], f"{base}/"), (ev_base["corto"], f"{base}/{ev['slug']}/")]
        if p and not pg.get("unico"):
            miga.append((nombre_p(p), pg["url"]))

        if pg.get("resumen"):
            orden = sorted(pg["fechas"].items(), key=lambda kv: kv[1])
            h1 = T(f"¿Cuándo es {ev['nombre']} {anio}? Fecha en cada país", f"When is {ev['nombre']} {anio}? Date by country")
            titulo = T(f"¿Cuándo es {ev['nombre']} {anio}? Fecha por país y cuánto falta", f"When is {ev['nombre']} {anio}? Dates by country and countdown")
            q1, f1 = orden[0]
            respuesta = T(f"{nombre_cap} {anio} cambia según el país. La fecha más cercana es la de {etiqueta(ev, q1)}, {larga(f1)}.",
                          f"{nombre_cap} {anio} depends on the country. The nearest date is in {nombre_p(q1)}: {larga(f1)}.")
            filas = [fila(f"{base}/{ev['slug']}/{paises[q]['slug']}/", etiqueta(ev, q), larga(fq),
                          dias_txt((fq - hoy_general).days), q) for q, fq in orden]
            extra_sec = hitos_html([(etiqueta(ev, q), fq, f"{base}/{ev['slug']}/{paises[q]['slug']}/") for q, fq in orden] +
                                   [(s_.get("corto", s_["nombre"]), proxima(s_["regla"], hoy)) for s_ in secundarias_para(ev, None)], hoy)
            desc = T(f"{nombre_cap} cambia según el país. ", f"{nombre_cap} depends on the country. ") + "; ".join(f"{nombre_p(q)}: {larga(fq)}" for q, fq in orden[:3]) + "."
            faq = [(T(f"¿{nombre_cap} es el mismo día en todos los países?", f"Is {ev['nombre']} on the same day everywhere?"), ev["texto"]),
                   (T(f"¿Qué país {ev.get('verbo_primero', 'celebra primero')} {ev['nombre']}?", f"Which country celebrates {ev['nombre']} first?"),
                    T(f"De los países de esta página, el primero es {nombre_p(orden[0][0])}: {larga(orden[0][1])}.",
                      f"Of the countries on this page, {nombre_p(orden[0][0])} is first: {larga(orden[0][1])}."))] + \
                  [tuple(x) for x in ev.get("faq_extra", []) + cont.get("faq", [])]
            main_html = (f'<section class="w heroe"><h1>{esc(h1)}</h1>'
                         f'<p class="num" id="num">{esc(ev["corto"])}</p>'
                         f'<p class="detalle respuesta">{esc(respuesta)}</p>{extra_sec}<p class="aviso" id="aviso"></p></section>'
                         + escena_html(tema, i) +
                         f'<div class="papel"><div class="w cuerpo"><div><section><h2>{T("Fecha en cada país", "Date in each country")}</h2>{lista_html(filas)}</section>'
                         f'{_resumen_extra(ev, orden, anio, nombre_p)}{secciones_html(cont, u["en_root"])}</div>'
                         f'<div>{faq_html(faq)}{fuentes_html(con_fuentes(ev, cont), hoy)}</div></div>'
                         + f'<section class="w proximas"><h2>{T("Próximas cuentas regresivas", "Upcoming countdowns")}</h2>{tacos_html([x for x in proximas if x["url"] != pg["url"]], 6)}</section>' + '</div>')
            fecha_js = None
        else:
            regla = regla_para(ev, p)
            fin = fin_para(ev, f)
            estado = pg.get("estado", "")
            ser = "son" if ev.get("plural") else "es"
            if LANG == "es":
                ini = larga(f).rsplit(" de ", 1)[0] if fin and fin.year == f.year else larga(f)
                cuando_txt = f"del {ini} al {larga(fin)}" if fin else f"el {larga(f)}"
            else:
                cuando_txt = f"from {larga(f)} to {larga(fin)}" if fin else f"on {larga(f)}"
            regla_txt = describe(regla)
            if LANG == "es":
                lugar = f"En {pais_n}, " if p else ""
                sujeto = ev["nombre"] if p else nombre_cap
                anio_txt = ev.get("anio_txt", "{anio}").format(anio=anio, ciclo=f"{anio}-{anio + 1}" if f.month >= 8 else f"{anio - 1}-{anio}")
                regla_frase = ev.get("frase_regla") or (f"se celebra {regla_txt}." if not regla_txt.startswith("desde") else f"va {regla_txt}.")
                if estado == "pasado":
                    respuesta = f"{lugar}{sujeto} {anio_txt} {'fueron' if ev.get('plural') else 'fue'} {cuando_txt}. {ev.get('texto_pasado', '')}".strip()
                elif estado == "curso":
                    respuesta = f"{lugar}{sujeto} {anio_txt} {'van' if ev.get('plural') else 'va'} {cuando_txt}: ya {'empezaron' if ev.get('plural') else 'empezó'}. {regla_frase[0].upper() + regla_frase[1:]}"
                else:
                    respuesta = (f"{lugar}{sujeto} {anio_txt} {ser + ' hoy' if n <= 0 else ser} {cuando_txt}: " + regla_frase +
                                 ("" if n <= 0 else f" Faltan {dias_txt(n)}."))
            else:
                lugar = f"In {pais_n}, " if p else ""
                respuesta = (f"{lugar}{ev['nombre']} {anio} is {'today' if n <= 0 else cuando_txt}. " +
                             f"It is held {regla_txt}." + ("" if n <= 0 else f" {dias_txt(n)} to go."))
            respuesta = respuesta[0].upper() + respuesta[1:]
            if ev.get("h1"):
                h1 = ev["h1"].format(anio=anio, en_pais=en_pais, ciclo=f"{anio}-{anio + 1}" if f.month >= 8 else f"{anio - 1}-{anio}")
                titulo = h1 + T(" Fechas y cuánto falta", " Dates and countdown")
            elif cuando:
                h1 = T(f"¿Cuándo es {ev['nombre']} {anio}{en_pais}?", f"When is {ev['nombre']} {anio}{en_pais}?")
                titulo = T(f"¿Cuándo es {ev['nombre']} {anio}{en_pais}? Fecha y cuánto falta", f"When is {ev['nombre']} {anio}{en_pais}? Date and countdown")
            else:
                h1 = T(f"¿Cuántos días faltan para {ev['nombre']} {anio}{en_pais}?", f"How many days until {ev['nombre']} {anio}{en_pais}?")
                dia_c = T(f"{L['dias'][f.weekday()]} {f.day} de {L['meses'][f.month - 1]}", f"{L['dias'][f.weekday()]}, {L['meses'][f.month - 1][:3]} {f.day}")
                titulo = T(f"¿Cuántos días faltan para {ev['nombre']} {anio}{en_pais}? ({dia_c})", f"How Many Days Until {ev['nombre']} {anio}{en_pais}? ({dia_c})")
            seo = ev.get("seo", {}).get(str(anio)) if not p or pg.get("unico") else None
            if seo:
                titulo = seo["titulo"]
            # sin "Faltan N días" en la descripción: Google la muestra días después y la cifra quedaría vieja
            desc = seo["desc"] if seo else re.sub(r" (Faltan [^.]*|[\d,]+ days? to go|1 day to go|Tomorrow)\.", "", respuesta) + T(" Cuenta regresiva en días, horas y minutos.", " Live countdown in days, hours and minutes.")
            sec_items = []
            for s_ in secundarias_para(ev, p):
                fs = proxima(s_["regla"], hoy)
                if fs != f and fs >= hoy:
                    sec_items.append((s_["nombre"], fs, (fs - hoy).days, s_.get("corto", s_["nombre"])))
            hitos = []
            if (sec_items or fin) and estado != "pasado":
                if fin:
                    hitos += [(T("Empiezan" if ev.get("plural") else "Empieza", "Starts"), f), (T("Terminan" if ev.get("plural") else "Termina", "Ends"), fin)]
                else:
                    hitos.append((ev["corto"], f))
                hitos += [(cor, fs) for _, fs, _, cor in sec_items]
            nota_traslado = ""
            if p and p in ev.get("traslado_emiliani", {}):
                lunes = traslado_lunes(f)
                nombre_fest = ev["traslado_emiliani"][p]
                nota_traslado = (f"{nombre_fest} cae el {larga(lunes)}: por la Ley 51 de 1983 el festivo se pasa al lunes. "
                                 f"La celebración se mantiene el {larga(f)}." if lunes != f else
                                 f"{nombre_fest} cae el mismo día, {larga(f)}, porque es lunes.")
                if lunes != f:
                    hitos.append((T("Festivo (lunes)", "Public holiday"), lunes))
                    if len(hitos) == 1:
                        hitos.insert(0, (ev["corto"], f))
                    nota_corta = "El festivo se pasa al lunes por la Ley 51 de 1983."
                else:
                    nota_corta = nota_traslado
            extras = hitos_html(hitos, hoy) + (f'<p class="nota">{esc(nota_corta)}</p>' if nota_traslado else "")
            nota = ev.get("notas", {}).get(p or "", "")
            texto = ev["texto"] + (f" {nota}" if nota else "")
            anios, y = [], f.year
            while len(anios) < 5 and y <= f.year + 6:
                fy = fecha_de(regla, y)
                if fy and fy >= f:
                    anios.append(fy)
                y += 1

            def rango(fy):
                fz = fin_para(ev, fy)
                if not fz:
                    return larga(fy)
                return T(f"del {larga(fy)} al {larga(fz)}", f"{larga(fy)} to {larga(fz)}")
            filas_anios = "".join(f"<li><span>{fy.year}</span>{esc(rango(fy))}</li>" for fy in anios)
            fija = regla["tipo"] == "fija"
            faq = [(T(f"¿Qué día cae {ev['nombre']} {anio}{en_pais}?", f"What day is {ev['nombre']} {anio}{en_pais}?"),
                    T(f"Cae el {larga(f)}.", f"It falls on {larga(f)}.") + ((T(f" Termina el {larga(fin)}.", f" It ends on {larga(fin)}.")) if fin else "")),
                   (T(f"¿Cuántos días faltan para {ev['nombre']}{en_pais}?", f"How many days until {ev['nombre']}{en_pais}?"),
                    T("Es hoy.", "It's today.") if n <= 0 else T(f"Faltan {dias_txt(n)}, es decir {semanas_txt(n)}, contando desde el {larga(hoy)}.",
                                                                   f"{dias_txt(n)}, or {semanas_txt(n)}, counting from {larga(hoy)}.")),
                   (T(f"¿Cómo se calcula la fecha de {ev['nombre']}{en_pais}?", f"How is the date of {ev['nombre']}{en_pais} worked out?"),
                    T(f"{ev.get('verbo_regla', 'Se celebra')} {regla_txt}. Por eso " + ("no cambia de día del mes." if fija else "cambia de día cada año."),
                      f"It is held {regla_txt}. That is why it " + ("is always on the same date." if fija else "moves every year.")))]
            if cont:  # el día y la regla ya están en la cabecera y en "Key facts": no repetirlos como preguntas en 30 páginas
                faq = faq[0 if ev["id"] == "easter" else 1:2]  # la fecha de Pascua la cita llms.txt (geo.py)
            elif ev.get("plural"):
                faq = faq[1:2] if not estado else []
            if nota_traslado:
                faq.append((f"¿{nombre_cap} es festivo{en_pais}?", nota_traslado))
            if not ev.get("h1") and not cuando and not ev.get("plural") and 1 < n <= 200:
                # Preguntas que la gente hace en Google ("cuántos domingos faltan para navidad", "how many sleeps until christmas")
                domingos = sum(1 for k in range(1, n) if (hoy + timedelta(days=k)).weekday() == 6)
                findes = sum(1 for k in range(1, n) if (hoy + timedelta(days=k)).weekday() == 5)
                faq.append((T(f"¿Cuántos domingos faltan para {ev['nombre']}{en_pais}?", f"How many Sundays until {ev['nombre']}{en_pais}?"),
                            T(f"Quedan {domingos} {'domingo' if domingos == 1 else 'domingos'} y {findes} {'fin de semana' if findes == 1 else 'fines de semana'} "
                              f"antes del {larga(f)}, sin contar hoy.",
                              f"There {'is' if domingos == 1 else 'are'} {domingos} {'Sunday' if domingos == 1 else 'Sundays'} and {findes} "
                              f"{'weekend' if findes == 1 else 'weekends'} before {larga(f)}, not counting today.")))
                if ev["id"] == "christmas":
                    faq.append(("How many sleeps until Christmas?",
                                f"{n} sleeps, counting tonight, until Christmas morning on {larga(f)}." ))
            faq += [tuple(x) for x in ev.get("faq_extra", []) + cont.get("faq", [])]
            an_html = ""
            if ev["id"] in ("new-year", "anio-nuevo") and not estado:
                an_html, an_faq = _anio_nuevo_html(f)
                faq += an_faq
            otras = ""
            if p and not pg.get("unico"):
                ff = {q: proxima(r, hoy_de(paises[q]["zona"])) for q, r in ev["reglas"].items() if q != p}
                otras = (f'<section><h2>{esc(ev_base["corto"])} {T("en otros países", "in other countries")}</h2>' + lista_html(
                    [fila(f"{base}/{ev['slug']}/{paises[q]['slug']}/", etiqueta(ev_base, q), larga(fq),
                          dias_txt((fq - hoy_de(paises[q]["zona"])).days), q) for q, fq in sorted(ff.items(), key=lambda kv: kv[1])]) + "</section>")
            datos = [(T("Fecha", "Date"), larga(f))] + ([(T("Termina", "Ends"), larga(fin))] if fin else []) + \
                    [(T("Regla", "Rule"), regla_txt), ((T("Estado", "Status"), T("terminaron" if ev.get("plural") else "ya pasó", "over") if estado == "pasado" else T("en curso", "under way"))
                     if estado else (T("Faltan", "Days left"), T("hoy es el día", "it's today") if n <= 0 else f"{dias_txt(n)} ({semanas_txt(n)})"))] + \
                    [(nm, larga(fs)) for nm, fs, _, _ in sec_items]
            ics_nombre = f"{ev['corto']}{en_pais if p and not pg.get('unico') else ''}"
            (destino / "evento.ics").write_text(ics(ics_nombre, f, fin, pg["url"]), encoding="utf-8")
            hero = heroe(h1, n, respuesta, extras, f"{pg['url']}evento.ics", taco_html(f, ev["corto"], "taco-ev"))
            if estado:
                hero = hero.replace(hero[hero.index('<p class="num"'):hero.index('</p>', hero.index('<p class="num"')) + 4],
                                    f'<p class="num" id="num">{"Terminaron" if estado == "pasado" and ev.get("plural") else "Ya pasó" if estado == "pasado" else "En curso"}</p>')
            main_html = (hero + escena_html(tema, i) +
                         f'<div class="papel"><div class="w cuerpo"><div><section><h2>{T("Datos", "Key facts")}</h2><ul class="datos">'
                         + "".join(f"<li><span>{esc(k)}</span>{esc(v)}</li>" for k, v in datos)
                         + f'</ul><p style="margin-top:16px">{esc(texto)}</p></section>'
                         + secciones_html(cont, u["en_root"], 0)
                         + (f'<section><h2>{esc(ev["corto"])}{esc(en_pais)} {T("en los próximos años", "in the coming years")}</h2><ul class="datos">{filas_anios}</ul></section>' if len(anios) > 1 else "")
                         + (_US_CSS + cierres if (cierres := _us_cierres_html(ev["slug"], anios, u, hoy_general)) else "")
                         + (f'<section><h2>Days off around Christmas and New Year</h2><p>Is Christmas Eve a holiday? Are banks open on December 26 or New Year’s Eve? '
                            f'<a href="{u["en_root"]}/christmas-holidays/">See every day from December 24 to January 4</a> for the US, the UK and Canada.</p></section>'
                            if LANG == "en" and ev["slug"] in ("christmas", "new-year") else "")
                         + (f'<section><h2>¿Qué días son festivos en Navidad en España?</h2><p>Nochebuena y Nochevieja no son festivos; San Esteban, solo en algunas comunidades. '
                            f'<a href="{sitio}/festivos-navidad/">Ver día por día del 24 de diciembre al 6 de enero</a>.</p></section>'
                            if LANG == "es" and ev["slug"] in ("navidad", "ano-nuevo", "dia-de-reyes") and p in (None, "es") else "")
                         + an_html
                         + buscador_anio_html(regla, ev["nombre"], en_pais, anio, _ESTILO_FECHA == "uk")
                         + otras + relacionadas_html(ev["id"], p, por_ev, base, u["en_root"]) + '</div><div>' + secciones_html(cont, u["en_root"], 1) + faq_html(faq) + fuentes_html(con_fuentes(ev, cont), hoy) + '</div></div>'
                         + f'<section class="w proximas"><h2>{T("Próximas cuentas regresivas", "Upcoming countdowns")}</h2>{tacos_html([x for x in proximas if x["url"] != pg["url"]], 6)}</section>' + '</div>')
            fecha_js = None if estado else f
            wid = ev["slug"] + (f"-{paises[p]['slug']}" if p and not pg.get("unico") else "")
            if not estado:
                datos_widget[wid] = {"nombre": pg["corto"], "fecha": f.isoformat(), "url": pg["url"], "fondo": tema["fondo"], "texto": tema["texto"],
                                     "acento": tema["acento"], "frase": T(f"para {ev['nombre']}{en_pais}: {larga(f)}", f"until {ev['nombre']}{en_pais}: {larga(f)}")}
                for viejo in FUSIONADAS_EN.get(ev["id"], []) if LANG == "en" else []:  # contadores ya insertados en otras webs
                    datos_widget[f"{wid}-{viejo}"] = {**datos_widget[wid], "alias": wid}
        alternativas = {}
        if not pg.get("unico") and len(ev["reglas"]) > 1:
            alternativas = {q: [nombre_p(q), f"{base}/{ev['slug']}/{paises[q]['slug']}/"] for q in ev["reglas"]}
        pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": pg["url"],
                      "inLanguage": L["html_lang"], "dateModified": hoy.isoformat(), "description": desc}
        cuerpo = {"cielo": particulas_html(tema, i), "main": main_html}
        (destino / "index.html").write_text(
            pagina(ctx, tema, titulo, desc, pg["url"], cuerpo, miga, faq, fecha_js, p or "", alternativas, pagina_web=pagina_web), encoding="utf-8")
        urls.append([pg["url"], hoy_general.isoformat()])
        for viejo in FUSIONADAS_EN.get(ev["id"], []) if LANG == "en" else []:
            (destino / viejo).mkdir(exist_ok=True)
            (destino / viejo / "index.html").write_text(redireccion_html(pg["url"], h1), encoding="utf-8")
    _ESTILO_FECHA = None

    # Portada de la sección
    tema = dict(TEMA_NEUTRO)
    primero = proximas[0]
    alterno = (f'<link rel="alternate" hreflang="es" href="{base_es}/"><link rel="alternate" hreflang="en" href="{u["en_base"]}/">'
               f'<link rel="alternate" hreflang="x-default" href="{base_es}/">')
    h1 = T("Cuenta regresiva: cuándo son y cuántos días faltan para las fechas que esperas",
           "Countdowns: when is it and how many days until the dates you’re waiting for")
    num = T(f'{esc(primero["corto"])} en <b>{dias_txt(primero["dias_ref"])}</b>', f'{esc(primero["corto"])} in <b>{dias_txt(primero["dias_ref"])}</b>')
    intro = T("Cada fecha se calcula con su regla: día fijo, domingo concreto del mes o Pascua. Cuando cambia según el país, tiene una página para cada uno.",
              "Every date is calculated from its rule: a fixed day, a set weekday of the month or Easter. When it differs by country, each country has its own page.")
    main_html = (f'<section class="w heroe con-taco"><div class="heroe-t"><h1>{h1}</h1><p class="num">{num}</p><p class="detalle respuesta">{intro}</p><p class="aviso" id="aviso"></p></div>'
                 f'{taco_html(primero["fecha"], primero["corto"])}</section>'
                 f'<div class="papel"><section class="w proximas"><h2>{T("Próximas fechas", "Coming up")}</h2>'
                 f'<p>{T("Toca una fecha para ver la cuenta exacta, la regla que la fija y los próximos años.", "Tap a date for the exact count, the rule behind it and the next few years.")}</p>'
                 f'{tacos_html(proximas, 12)}</section>'
                 f'<div class="w cuerpo"><div><section><h2>{T("Todas las fechas", "Every date")}</h2>{lista_proximas(proximas, "")}</section></div>'
                 f'<div><section><h2>{T("Fechas que cambian por país", "Dates that differ by country")}</h2>'
                 + lista_html([fila(pg["url"], pg["ev"]["corto"], T(f'{len(pg["ev"]["reglas"])} países', f'{len(pg["ev"]["reglas"])} countries'), "") for pg in pags if pg.get("resumen")])
                 + ("" if LANG == "es" else '</section><section><h2>Public holidays by country</h2>' + lista_html([
                     fila(f"{u["en_root"]}/is-today-a-holiday/", "Is today a holiday?", "Live answer for the US, banks, Canada and the UK", ""),
                     fila(f"{u["en_root"]}/christmas-holidays/", "Christmas and New Year holidays", "Is Dec 24, 26 or 31 a holiday? What is open, day by day", ""),
                     fila(f"{u["en_root"]}/long-weekends/", "Long weekend planner", "Which days to take off to get the longest breaks", ""),
                     fila(f"{u["en_root"]}/days-until-calculator/", "Days until calculator", "Count the days to any date or between two dates", ""),
                     fila(f"{u["en_root"]}/us-federal-holidays/", "US federal holidays", "All 11, with the days off when they fall on a weekend", ""),
                     fila(f"{u["en_root"]}/social-security-payment-schedule/", "Social Security payment schedule", "Every payment date by birthday, with SSI", ""),
                     fila(f"{u["en_root"]}/canada-benefit-payment-dates/", "Canada benefit payment dates", "CPP, OAS, child benefit and the GST credit (CGEB)", ""),
                     fila(f"{u["en_root"]}/aish-payment-dates/", "AISH payment dates", "AISH, ADAP and Alberta Income Support", ""),
                     fila(f"{u["en_root"]}/odsp-payment-dates/", "ODSP payment dates", "Ontario Disability Support Program", ""),
                     fila(f"{u["en_root"]}/ontario-works-payment-dates/", "Ontario Works payment dates", "Every Ontario Works payday by benefit month", ""),
                     fila(f"{u["en_root"]}/military-pay-dates/", "Military pay dates", "Active duty, retired and annuitant paydays (DFAS)", ""),
                     fila(f"{u["en_root"]}/va-payment-dates/", "VA payment dates", "Disability compensation and pension", ""),
                     fila(f"{u["en_root"]}/daylight-saving-time/", "Daylight saving time", "When the clocks change in the US and the UK", ""),
                     fila(f"{u["en_root"]}/full-moon-calendar/", "Full moon calendar", "The next full moon and every full moon of the year, with names", ""),
                     fila(f"{u["en_root"]}/ramadan/", "Ramadan and Eid al-Fitr", "Expected start, Eid and key nights, with a countdown", ""),
                     fila(f"{u["en_root"]}/us-state-holidays/", "US state holidays", "When state offices close in all 50 states", ""),
                     fila(f"{u["en_root"]}/statutory-holidays/", "Canada statutory holidays", "Every province and territory", ""),
                     fila(f"{u["en_root"]}/uk-bank-holidays/", "UK bank holidays", "England and Wales, Scotland, Northern Ireland", "")]))
                 + f'</section><section><h2>{T("Ponla en tu web", "Add a countdown to your site")}</h2><p>'
                 + T(f'Copia el código y muestra cualquiera de estas cuentas regresivas en tu página. <a href="{base}/insertar/">Ver el código</a>.',
                     f'Copy the code and show any of these countdowns on your own page. <a href="{base}/embed/">Get the code</a>.')
                 + '</p></section></div></div>'
                 + (f'<div class="w" style="padding-bottom:72px;position:relative;z-index:1">{txt}</div>' if (txt := secciones_html(contenido_en("portada", "portadas"), u["en_root"])) else "") + '</div>')
    miga = [(L["marca_inicio"], f"{sitio}/" if LANG == "es" else f"{base}/")] + ([(L["marca_seccion"], f"{base}/")] if f"{base}/" != (f"{sitio}/" if LANG == "es" else f"{base}/") else [])
    titulo = T("Cuenta regresiva: cuándo es y cuántos días faltan para Navidad, el Día del Padre y más",
               f"How Many Days Until? Countdowns to Christmas and Every Holiday {hoy_general.year}-{hoy_general.year + 1}")
    sig_txt = ", ".join(pg["corto"] for pg in proximas[:3])
    desc = T(f"Días que faltan para {primero['corto']} y las próximas fechas, calculados cada día.",
             f"Live countdowns: days until {sig_txt} and every holiday ahead, plus stat holidays and benefit pay dates. Updated daily.")
    (salida / "index.html").write_text(pagina(ctx, tema, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, None, extra_head=alterno), encoding="utf-8")
    urls.insert(0, [f"{base}/", hoy_general.isoformat()])

    # Contador para insertar: datos + página con el código
    (salida / "datos.json").write_text(json.dumps({"i18n": json.loads(i18n_js()), "eventos": datos_widget}, ensure_ascii=False), encoding="utf-8")
    ins = "insertar" if LANG == "es" else "embed"
    (salida / ins).mkdir(exist_ok=True)
    bloques = []
    for wid, d in sorted(datos_widget.items(), key=lambda kv: kv[1]["fecha"]):
        if d.get("alias"):
            continue
        cod = snippet(ctx, wid, d["url"], T(f"Cuenta regresiva: {d['nombre']}", f"Countdown: {d['nombre']}"))
        bloques.append(f'<li class="ins"><h3>{esc(d["nombre"])}</h3><div class="ins-prev">{cod.split(chr(10))[0]}</div>'
                       f'<label>{T("Código para copiar", "Code to copy")}<textarea readonly rows="4" onclick="this.select()">{esc(cod)}</textarea></label></li>')
    css_ins = '<style>.ins-lista{list-style:none;margin:0;padding:0;display:grid;gap:28px;grid-template-columns:repeat(auto-fill,minmax(min(100%,360px),1fr))}.ins{background:#fff;border:1px solid var(--junta);border-top:4px solid var(--rojo);border-radius:3px;padding:18px 18px 20px;box-shadow:0 10px 18px -14px rgba(19,32,58,.45)}.ins h3{margin:0 0 10px;font:400 22px/1.2 "Young Serif",Georgia,serif}.ins textarea{width:100%;font:13px/1.4 ui-monospace,Menlo,Consolas,monospace;border:1px solid var(--linea);border-radius:3px;padding:10px;margin-top:6px;background:#F7F8FB;color:#14263A}.ins label{display:block;margin-top:10px;font-size:14px;color:var(--suave)}</style>'
    h1 = T("Pon una cuenta regresiva en tu web", "Add a countdown to your website")
    intro = T("Gratis y sin registro. Copia el código de la fecha que quieras y pégalo en tu página: el número de días se actualiza solo cada día.",
              "Free, no sign-up. Copy the code for the date you want and paste it into your page: the number of days updates by itself every day.")
    main_html = (f'<section class="w heroe"><h1 class="num">{h1}</h1><p class="detalle respuesta">{intro}</p></section>'
                 f'<div class="papel"><div class="w texto-p"><ul class="ins-lista">{"".join(bloques)}</ul></div></div>'
                 f'<script src="{ctx["assets"]}/contador.js" async></script>')
    miga_i = miga + [(h1, f"{base}/{ins}/")]
    (salida / ins / "index.html").write_text(pagina(ctx, tema, h1, intro, f"{base}/{ins}/", {"cielo": "", "main": main_html}, miga_i, None,
                                                    extra_head=css_ins + ('<meta name="robots" content="noindex, follow">' if LANG == "en" else "")), encoding="utf-8")
    if LANG == "es":  # en inglés es solo una herramienta para otras webs: fuera de Google y del sitemap (dic 2026)
        urls.append([f"{base}/{ins}/", hoy_general.isoformat()])
    (salida / "urls.json").write_text(json.dumps(urls, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{lang}: {len(urls)} páginas en {salida}")
    return urls


PAGINAS_EN = {
    "about": ("About Calendar Today", "Calendar Today is a free reference for holiday dates and countdowns in the United States, Canada and the United Kingdom, checked against official sources and rebuilt every day."),
    "how-we-verify-dates": ("How we verify dates", "Where every date on Calendar Today comes from, how it is checked before it is published, and how often it is reviewed."),
    "privacy": ("Privacy policy", "This site does not ask you to create an account and does not collect personal data through forms. The countdown is calculated in your browser using your device’s clock and time zone; that information is not sent to us. The site is hosted on GitHub Pages, which may keep standard server logs. To count visits we use Cloudflare Web Analytics, which does not use cookies or local storage and does not track individual visitors; it records the page, the referring site, the country and the type of device. The site shows ads from Google AdSense. Google, as a third-party vendor, and its partners use cookies to serve ads based on your previous visits to this and other websites. You can turn off personalized advertising in Google Ads Settings (adssettings.google.com) and read how Google uses data at policies.google.com/technologies/partner-sites. Visitors from the European Economic Area, the United Kingdom and Switzerland are asked for consent before non-essential cookies are used, through Google’s certified consent message, and can change their choice at any time."),
    "terms": ("Terms of use", "The rules for using Calendar Today and its free countdown widget, and what the dates on this site can and cannot be used for."),
    "contact": ("Contact", "Spotted a date that does not match the official rule? Email calendars261@gmail.com with the page address and the source you are using. Every report is checked against the rule and its sources."),
}


def _info_en_html(slug, u):
    """Cuerpo de las páginas informativas en inglés. None = un solo párrafo con el texto de PAGINAS_EN."""
    r = u["en_root"]
    if slug == "about":
        secciones = [
            ("Who makes this site",
             f"<p>Calendar Today is made by the <b>Calendars team</b>, an independent project. It is not part of a government, a bank or a payroll company. "
             f"The site is free and may show ads. You can write to us at {ENLACE_CORREO}.</p>"
             "<p>On the same Friday the federal office can be closed, the bank open and the state office on a schedule of its own. A list with one date for the whole country hides that. "
             "Our pages keep those calendars apart and say who each one applies to.</p>"),
            ("What you will find here",
             f'<ul><li><a href="{r}/is-today-a-holiday/">Is today a holiday?</a> answers for your own date, for US federal offices, US banks, all 50 states, every Canadian province and the UK.</li>'
             f'<li>Full holiday calendars: <a href="{r}/us-federal-holidays/">US federal holidays</a>, <a href="{r}/us-state-holidays/">US state holidays</a>, '
             f'<a href="{r}/statutory-holidays/">Canadian statutory holidays</a> and <a href="{r}/uk-bank-holidays/">UK bank holidays</a>, with the observed day when a holiday falls on a weekend.</li>'
             f'<li>Payment calendars: <a href="{r}/social-security-payment-schedule/">Social Security and SSI</a>, <a href="{r}/military-pay-dates/">military pay</a>, <a href="{r}/va-payment-dates/">VA benefits</a>, <a href="{r}/canada-benefit-payment-dates/">Canada benefit payment dates</a>, <a href="{r}/aish-payment-dates/">AISH</a>, <a href="{r}/odsp-payment-dates/">ODSP</a> and <a href="{r}/ontario-works-payment-dates/">Ontario Works</a>.</li>'
             f'<li><a href="{u["en_base"]}/">Countdowns</a> to nearly thirty holidays and events, from Christmas to the first day of spring, each with the dates for the next few years.</li>'
             f'<li>A <a href="{r}/long-weekends/">long weekend planner</a> that works out which days to take off in your state, province or nation.</li>'
             f'<li>A <a href="{r}/days-until-calculator/">days until calculator</a> and a free <a href="{u["en_base"]}/embed/">countdown widget</a> for your own website.</li></ul>'),
            ("How the dates are worked out",
             "<p>Most holidays follow a written rule: a fixed date (July 4), a weekday of a month (the fourth Thursday of November) or a distance from Easter. "
             "We turn each rule into code and check the result against the dates that governments publish. Where a government publishes a list instead of a rule, "
             "such as a state personnel office or GOV.UK, we copy that list and link to it. Seasons come from the US Naval Observatory. "
             f'The full list of sources is on <a href="{r}/how-we-verify-dates/">How we verify dates</a>.</p>'),
            ("How often it is updated",
             "<p>Every page is rebuilt automatically once a day, so counts, tables of upcoming holidays and the answer to “is today a holiday” stay current. "
             "Lists that change every year, like state holiday schedules and benefit payment dates, are checked again when the new year’s official schedule is published.</p>"),
            ("What this site is not",
             "<p>Calendar Today is an independent site. It is not run by, or connected to, any government or bank. Holiday rules for a particular job can differ: "
             "your employer, union contract or school may give different days off. For pay or legal questions, check with your employer or the official source linked on each page.</p>"),
            ("Corrections",
             f"<p>If a date looks wrong, write to {ENLACE_CORREO} with the page and the source you are using. We check every report against the official rule and fix confirmed errors as soon as they are verified.</p>"),
            ("Also in Spanish",
             f'<p>Calendar Today is the English edition of <a href="{u["es_base"]}/">Calendario Hoy</a>, which covers public and local holidays in Spain and Latin America.</p>'),
        ]
        return "".join(f"<h2>{h}</h2>{b}" for h, b in secciones)
    if slug == "how-we-verify-dates":
        filas = [
            ("US federal holidays", '<a href="https://www.govinfo.gov/content/pkg/USCODE-2023-title5/html/USCODE-2023-title5-partIII-subpartE-chap61-subchapII-sec6103.htm" rel="nofollow noopener">5 U.S.C. 6103</a> and the <a href="https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/" rel="nofollow noopener">OPM federal holiday schedule</a>', "The eleven holidays and the rule that moves a weekend holiday to Friday or Monday"),
            ("US banks", '<a href="https://www.federalreserve.gov/aboutthefed/k8.htm" rel="nofollow noopener">Federal Reserve holiday schedule (K.8)</a>', "Bank closings, which differ from federal offices when a holiday falls on a Saturday"),
            ("US states", f'The law or personnel office of each of the 50 states, linked on <a href="{r}/us-state-holidays/">its own page</a>. Examples: <a href="{r}/us-state-holidays/california/">CalHR in California</a>, the <a href="{r}/us-state-holidays/texas/">State Auditor’s Office in Texas</a> and <a href="{r}/us-state-holidays/ohio/">Revised Code 124.19 in Ohio</a>', "Days when state offices close"),
            ("Social Security and SSI", '<a href="https://www.ssa.gov/pubs/EN-05-10031-2027.pdf" rel="nofollow noopener">SSA schedule of payments</a>', "Payment days by birth date and the SSI first-of-month rule"),
            ("Canada", "The Canada Labour Code and the employment standards law of each province and territory, linked on each province page", "Statutory holidays for federally regulated workplaces and for each province"),
            ("Canada benefits", '<a href="https://www.canada.ca/en/services/benefits/calendar.html" rel="nofollow noopener">canada.ca benefit payment dates</a>', "CPP, OAS, Canada Child Benefit and the other federal payments"),
            ("Alberta and Ontario benefits", '<a href="https://www.alberta.ca/aish-adap-and-income-support-payment-dates" rel="nofollow noopener">Alberta.ca payment dates</a> and Ontario.ca (<a href="https://www.ontario.ca/page/ontario-disability-support-program" rel="nofollow noopener">ODSP</a>, <a href="https://www.ontario.ca/page/ontario-works" rel="nofollow noopener">Ontario Works</a>)', "AISH, ADAP, Income Support, ODSP and Ontario Works; dates not yet published are calculated with the province’s rule and marked as expected"),
            ("Military and VA pay", '<a href="https://www.dfas.mil/RetiredMilitary/manage/payschedule/" rel="nofollow noopener">DFAS pay schedules</a> and <a href="https://www.law.cornell.edu/uscode/text/38/5120" rel="nofollow noopener">38 U.S.C. 5120</a>', "Active duty, retired and annuitant paydays and VA compensation and pension dates"),
            ("United Kingdom", '<a href="https://www.gov.uk/bank-holidays" rel="nofollow noopener">GOV.UK bank holidays</a>', "Bank holidays for England and Wales, Scotland and Northern Ireland, including substitute days"),
            ("Easter and the seasons", '<a href="https://aa.usno.navy.mil/faq/easter" rel="nofollow noopener">US Naval Observatory</a>, cross-checked with the <a href="https://www.weather.gov/lmk/seasons" rel="nofollow noopener">National Weather Service</a>', "Easter and every holiday that depends on it, equinoxes and solstices"),
            ("Dates set each year", "The organizer or the official calendar, named on each page (for example the NFL for the Super Bowl and Royal Museums Greenwich for Lunar New Year)", "Events that do not follow a fixed rule"),
        ]
        tabla = ('<table class="ca-t"><thead><tr><th>Area</th><th>Official source</th><th>Used for</th></tr></thead><tbody>'
                 + "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in filas) + "</tbody></table>")
        secciones = [
            ("Three kinds of dates",
             "<p><b>Rules.</b> Most holidays are written as a rule in law: a fixed date, a weekday of a month or a number of days after Easter. We code the rule once and it gives the date for any year.</p>"
             "<p><b>Official lists.</b> Some governments publish a list rather than a rule, or add one-off days. For those we copy the published list and link to it, and the page says until which year the list goes.</p>"
             "<p><b>Astronomical and announced dates.</b> Seasons depend on the position of the Sun, and some events, like the Super Bowl, are set each year by their organizer. Those dates are loaded by hand from the source and carry a review date.</p>"),
            ("Sources", tabla),
            ("Checks before anything is published",
             "<ul><li>The rules that most often go wrong are tested against dates already published by the official source: Easter, Mother’s Day in each country, Victoria Day, Canada Day on a Sunday, and the US federal and bank rules for weekend holidays.</li>"
             "<li>Those tests run automatically before every daily update. If any of them fails, nothing is published that day.</li>"
             "<li>Weekend rules are checked separately, because they are where most calendars go wrong: for example, US federal offices close on Friday, December 24, 2027 for Christmas, but banks stay open.</li>"
             "<li>When two sources disagree, the legal text wins and the page explains the difference.</li></ul>"),
            ("One date, step by step",
             "<p>Take a question that many calendars get wrong: is Friday, December 24, 2027 a day off?</p>"
             "<ul><li><b>The rule.</b> Christmas is December 25, which is a Saturday in 2027.</li>"
             "<li><b>Federal offices.</b> 5 U.S.C. 6103 moves a Saturday holiday to Friday, so they close on the 24th.</li>"
             "<li><b>Banks.</b> The Federal Reserve does not move Saturday holidays, so they open on the 24th.</li>"
             "<li><b>States.</b> Each one has its own weekend rule. We apply it state by state and compare the result with the published schedule when there is one.</li>"
             "<li><b>United Kingdom.</b> GOV.UK gives substitute days after the weekend: Monday 27 and Tuesday 28 December.</li></ul>"
             "<p>The same date ends up with a different answer on four pages, and all four are right.</p>"),
            ("Corrections we have made",
             "<p>When a date or a name was wrong, we say so here.</p>"
             '<table class="ca-t"><thead><tr><th>Date</th><th>Page</th><th>What changed</th></tr></thead><tbody>'
             f'<tr><td>Dec 24, 2026</td><td><a href="{r}/christmas-holidays/">Christmas and New Year holidays</a></td><td>Federal offices close on December 24, 2026 by executive order. The page said that they were open.</td></tr>'
             f'<tr><td>Dec 24, 2026</td><td><a href="{r}/us-state-holidays/california/">California</a></td><td>Cesar Chavez Day is now Farmworkers Day, after the state changed the name in March 2026.</td></tr>'
             f'<tr><td>Dec 24, 2026</td><td><a href="{r}/us-state-holidays/florida/">Florida</a>, <a href="{r}/us-state-holidays/ohio/">Ohio</a> and <a href="{r}/us-state-holidays/illinois/">Illinois</a></td><td>Added the closing on December 31, 2027 for New Year’s Day 2028, which falls on a Saturday.</td></tr>'
             "</tbody></table>"),
            ("Reviews",
             "<p>Each page shows the date it was last updated. Dates loaded by hand have a scheduled review, for example the day after each equinox or solstice, "
             "and every December the next year’s official lists are checked as they come out.</p>"),
            ("Report a mistake", f"<p>Email {ENLACE_CORREO} with the page address and your source. Confirmed errors are fixed as soon as they are verified.</p>"),
        ]
        return "".join(f"<h2>{h}</h2>{b}" for h, b in secciones)
    if slug == "terms":
        partes = [
            ("Using this site",
             "<p>Calendar Today is free to use and does not require an account. By using it you accept these terms. If you do not agree with them, please do not use the site.</p>"),
            ("Not an official source",
             "<p>Calendar Today is an independent site. It is not run by, endorsed by or connected to the U.S. government, the Social Security Administration, "
             "the Government of Canada or any of its provinces, the UK government, the Federal Reserve, any bank or any stock exchange. "
             "Names of holidays, agencies and programs are used only to describe the dates they set.</p>"),
            ("Information only",
             f'<p>Dates are worked out from published rules and checked against official sources, as explained in <a href="{r}/how-we-verify-dates/">How we verify dates</a>. '
             "Even so, a mistake is possible, and rules can change after a page is updated. The site gives general information, not legal, payroll, tax or financial advice. "
             "Before you make a decision that depends on a date, such as a payment, a deadline, a trade or time off, confirm it with the official source linked on each page "
             "or with your employer. Calendar Today is not responsible for losses caused by relying on a date shown here.</p>"),
            ("The countdown widget",
             f'<p>The <a href="{u["en_base"]}/embed/">countdown widget</a> is free for personal and commercial sites. You may place it on any page that is lawful, '
             "and you may change its size and position. Please keep the link back to Calendar Today that comes with the code, and do not change the widget "
             "so that it shows a wrong date or suggests it is an official government tool. The widget is offered as it is: it may change or stop working, "
             "and it may be removed from a site that uses it in a misleading way.</p>"),
            ("Content and links",
             "<p>The text, design and code of this site belong to Calendar Today. You may quote short parts with a link to the page. "
             "Dates and holiday rules themselves are public facts and are free for anyone to use. Links to other sites are given as sources; "
             "Calendar Today does not control those sites and is not responsible for their content.</p>"),
            ("Advertising and privacy",
             f'<p>The site may show ads from Google AdSense. How cookies and visit data are handled is explained in the <a href="{r}/privacy/">privacy policy</a>.</p>'),
            ("Changes and contact",
             f"<p>These terms may be updated; the date of the last change is shown below. Questions about them can be sent to {ENLACE_CORREO}.</p>"
             "<p>Last updated: December 7, 2026.</p>"),
        ]
        return "".join(f"<h2>{esc(t)}</h2>{c}" for t, c in partes)
    if slug == "contact":
        return (f"<p>Email the Calendars team at {ENLACE_CORREO}. It is the only address for this site: we do not have a phone line, and we never ask for money, passwords or identity documents.</p>"
                "<h2>Report a wrong date</h2><p>These three things let us check it quickly:</p>"
                "<ul><li>The address of the page.</li><li>The date or name that you think is wrong, and the one you expected.</li>"
                "<li>Where you saw it: a law, a government page or an official schedule. A photo of an official notice helps too.</li></ul>"
                f'<p>We compare every report with the official source. If you are right, we correct the page and add it to the <a href="{r}/how-we-verify-dates/">list of corrections</a>.</p>'
                "<h2>What we cannot help with</h2>"
                "<ul><li><b>A payment that has not arrived.</b> We publish the calendar, but we cannot see any account. Contact the agency that pays it: "
                f'<a href="{r}/social-security-payment-schedule/">Social Security</a>, <a href="{r}/va-payment-dates/">VA</a>, <a href="{r}/canada-benefit-payment-dates/">Canada benefits</a>, <a href="{r}/odsp-payment-dates/">ODSP</a> and the others have their official link on each page.</li>'
                "<li><b>Your own days off.</b> Your contract, your union agreement or your employer decides them.</li>"
                "<li><b>Opening hours.</b> We know when government offices and banks close, not the hours of a particular branch or shop.</li></ul>"
                f'<h2>Using our dates or the widget</h2><p>Dates are public facts and you can use them. If you quote a table or a text, please link to the page. The <a href="{u["en_base"]}/embed/">countdown widget</a> is free on any site, and every holiday page has a calendar file that you can add to your phone.</p>')
    return None


CORREO = "calendars261@gmail.com"
ENLACE_CORREO = f'<a href="mailto:{CORREO}">{CORREO}</a>'


def paginas_en(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    base = u["en_base"]
    ctx = {"sitio": u["sitio"], "base": base, "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    urls = []
    for slug, (titulo, texto) in PAGINAS_EN.items():
        d = (salida_raiz if u["separado"] else salida_raiz / "en") / slug
        d.mkdir(parents=True, exist_ok=True)
        url = f"{u['en_root']}/{slug}/"
        cuerpo = _info_en_html(slug, u) or f"<p>{esc(texto).replace(CORREO, ENLACE_CORREO)}</p>"
        intro = f'<p class="detalle respuesta">{esc(texto)}</p>' if _info_en_html(slug, u) else ""
        main_html = (f'<section class="w heroe"><h1 class="num">{esc(titulo)}</h1>{intro}</section>'
                     f'<div class="papel"><div class="w texto-p">{cuerpo}</div></div>')
        css_info = ('<style>.texto-p table{width:100%;border-collapse:collapse;font-size:15px;margin:6px 0 10px}'
                    '.texto-p th,.texto-p td{text-align:left;vertical-align:top;padding:10px 12px 10px 0;border-bottom:1px solid var(--linea)}'
                    '.texto-p p+p{margin-top:12px}.texto-p th{font-size:13px;color:var(--suave);font-weight:600;border-bottom:2px solid currentColor}'
                    '.texto-p td:first-child{font-weight:600;white-space:nowrap}.texto-p ul{padding-left:20px}.texto-p li{margin:0 0 8px}'
                    '@media (max-width:700px){.texto-p td:first-child{white-space:normal}}</style>')
        miga = [(L["marca_inicio"], f"{base}/"), (titulo, url)]
        (d / "index.html").write_text(pagina(ctx, dict(TEMA_NEUTRO), f"{titulo} | Calendar Today", texto[:150], url,
                                             {"cielo": "", "main": main_html}, miga, None, extra_head=css_info), encoding="utf-8")
        urls.append([url, date.today().isoformat() if not args.hoy else args.hoy])
    return urls


# ---------- Festivos oficiales de Canadá por provincia ----------
TEMA_CA = {"fondo": "#FBF3F1", "texto": "#2B1715", "suave": "#6E4B47", "acento": "#C1272D", "suelo": "#F1D9D4", "fuente": "serif"}
CSS_CA = ('<style>.ca-anio{margin:0 0 28px}.ca-anio h2{margin-bottom:10px}.ca-t{width:100%;border-collapse:collapse;font-size:15px}'
          '.ca-t th,.ca-t td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--linea);vertical-align:top}'
          '.ca-t th{font-size:13px;color:var(--suave);font-weight:600}.ca-t td small{display:block;color:var(--suave);font-size:13px;margin-top:2px}'
          '.ca-t tr.pasado td{color:var(--suave)}.ca-t tr.prox td:first-child{box-shadow:inset 3px 0 0 var(--acento);padding-left:12px}'
          '.ca-m{overflow-x:auto}.ca-m table{border-collapse:collapse;font-size:13px;min-width:640px}.ca-m th,.ca-m td{padding:6px 7px;border-bottom:1px solid var(--linea);text-align:center}'
          '.ca-m th:first-child,.ca-m td:first-child{text-align:left;white-space:nowrap}.ca-m td.si{color:var(--acento);font-weight:700}'
          '.ca-pronto{display:grid;grid-template-columns:1.4fr 1fr;border:2px solid var(--tinta,#1d1d1b);background:#fff;margin:0 0 32px;border-radius:3px}'
          '.ca-pronto>div{padding:16px 18px}.ca-pronto>div+div{border-left:2px dashed var(--linea)}'
          '.papel .ca-pronto h2{font:600 14px/1.35 "Fira Sans",system-ui,sans-serif;margin:0 0 8px;color:var(--suave);padding:0;border:0}.papel .ca-pronto h2::before,.papel .ca-pronto h2::after{content:none;display:none}'
          '.ca-pronto p{margin:0;font-family:"Young Serif",Georgia,serif;font-size:clamp(19px,2.2vw,23px);line-height:1.3}'
          '.ca-pronto p small{display:block;font-family:inherit;font-size:14px;color:var(--suave);margin-top:4px;font-family:system-ui,sans-serif}'
          '.ca-pronto .si{color:var(--acento)}@media (max-width:640px){.ca-pronto{grid-template-columns:1fr}.ca-pronto>div+div{border-left:0;border-top:2px dashed var(--linea)}}'
          '.ca-sig{font-size:clamp(19px,2.6vw,26px);margin:0 0 2px;line-height:1.3}.ca-sig b{color:var(--acento)}.ca-no{list-style:none;margin:0;padding:0}.ca-no li{padding:10px 0;border-bottom:1px solid var(--linea)}.ca-no b{display:block}</style>')


def _ca_ics(nombre_cal, filas, url):
    ev = []
    for nombre, f in filas:
        uid = f"{f.isoformat()}-{hashlib.sha1((nombre_cal + nombre).encode()).hexdigest()[:10]}@calendartoday"
        ev.append(f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:{f.strftime('%Y%m%d')}T000000Z\r\nDTSTART;VALUE=DATE:{f.strftime('%Y%m%d')}\r\n"
                  f"DTEND;VALUE=DATE:{(f + timedelta(days=1)).strftime('%Y%m%d')}\r\nSUMMARY:{nombre}\r\nURL:{url}\r\nEND:VEVENT\r\n")
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Calendar Today//Statutory holidays//EN\r\nCALSCALE:GREGORIAN\r\n"
            f"X-WR-CALNAME:{nombre_cal}\r\n" + "".join(ev) + "END:VCALENDAR\r\n")


def _ca_ley(j):
    """'the Employment Standards Act' / 'The Saskatchewan Employment Act' (sin doble artículo)."""
    return j["ley"] if j["ley"].startswith("The ") else f"the {j['ley']}"


def _ca_puentes(festivos_fechas, desde, hasta):
    """Fines de semana largos: el bloque libre natural de cada festivo entre semana y, si conviene,
    el puente pidiendo 1 o 2 días hábiles. Devuelve [(nombre, inicio, fin, dias_libres, [dias_a_pedir])]."""
    libres = {f for _, f in festivos_fechas}
    libre = lambda d: d.weekday() >= 5 or d in libres

    def bloque(a, b):
        while libre(a - timedelta(days=1)):
            a -= timedelta(days=1)
        while libre(b + timedelta(days=1)):
            b += timedelta(days=1)
        return a, b
    vistos, out = set(), []
    for nombre, f in sorted(festivos_fechas, key=lambda x: x[1]):
        if not (desde <= f <= hasta) or f.weekday() >= 5:
            continue
        a, b = bloque(f, f)
        mejor = (b - a).days + 1, [], a, b
        for lado in (1, -1):
            for k in (1, 2):
                borde = b if lado == 1 else a
                pedir = [borde + timedelta(days=lado * i) for i in range(1, k + 1)]
                if any(libre(d) for d in pedir) or not libre(pedir[-1] + timedelta(days=lado)):
                    continue
                na, nb = bloque(min(pedir[0], pedir[-1], a), max(pedir[0], pedir[-1], b))
                total = (nb - na).days + 1
                if (b - a).days + 1 >= 3 or total < 4:
                    continue  # ya es fin de semana largo sin pedir días, o no compensa
                actual = (mejor[0] - len(mejor[1]), -len(mejor[1])) if mejor[1] else (-1, 0)
                if (total - k, -k) > actual:
                    mejor = total, sorted(pedir), na, nb
        total, pedir, a, b = mejor
        if total < 3 or (a, b) in vistos:
            continue
        vistos.add((a, b))
        en_bloque = [n_ for n_, f_ in sorted(festivos_fechas, key=lambda x: x[1]) if a <= f_ <= b]
        out.append((" and ".join(dict.fromkeys(en_bloque)), a, b, total, pedir))
    return out


def _ca_lista(j, festivos):
    """Festivos de una jurisdicción como (id, nombre local, regla, id_alterno)."""
    out = []
    for x in j["festivos"]:
        fid, nombre, alt = (x, None, None) if isinstance(x, str) else (x[0], x[1], x[2] if len(x) > 2 else None)
        out.append((fid, nombre or festivos[fid]["nombre"], festivos[fid]["regla"], alt))
    return out


def _ca_pronto(puentes, fest_f, hoy, lugar, corta):
    """Próximo fin de semana largo sin pedir días y si el próximo lunes es festivo. Devuelve (html, faq_largo, nat)."""
    nat = next((p_ for p_ in puentes if not p_[4] and p_[2] >= hoy), None)
    lunes = hoy + timedelta(days=(0 - hoy.weekday()) % 7)
    fest_lunes = next((nm for nm, f in fest_f if f == lunes), None)
    larga_c = lambda d: f"{L['dias'][d.weekday()]}, {L['meses'][d.month - 1]} {d.day}"
    if nat:
        nm, a, b, tot, _ = nat
        faltan = (a - hoy).days
        cuando = "starts today" if faltan <= 0 else ("starts tomorrow" if faltan == 1 else f"starts in {faltan} days")
        finde = [(n_, f_) for n_, f_ in fest_f if a <= f_ <= b and f_.weekday() >= 5]
        aviso = "".join(f" {n_} falls on a {L['dias'][f_.weekday()]}; a substitute day off may apply." for n_, f_ in finde)
        bloque1 = (f'<div><h2>Next long weekend {esc(lugar)}</h2><p>{esc(nm)}<small>{esc(larga_c(a))} to {esc(larga_c(b))}: '
                   f'{tot} days off, {cuando}.{esc(aviso)}</small></p></div>')
        faq = (f"When is the next long weekend {lugar}?",
               f"{nm}: {larga_c(a)} to {larga_c(b)}, {tot} days off in a row with no vacation days needed.")
    else:
        bloque1, faq = "", None
    hoy_txt = "today" if lunes == hoy else larga_c(lunes)
    resp = (f'<span class="si">Yes</span>: {esc(fest_lunes)}' if fest_lunes else "No")
    bloque2 = (f'<div><h2>Is {esc(hoy_txt)} a stat holiday?</h2><p>{resp}<small>'
               + ("Statutory holiday " + esc(lugar) + "." if fest_lunes else "Regular working day " + esc(lugar) + ".") + "</small></p></div>")
    return f'<section class="ca-pronto">{bloque1}{bloque2}</section>', faq, nat


def generar_canada(cfg, args, salida_raiz):
    """Páginas 'statutory holidays' por provincia y territorio (sitio en inglés)."""
    set_idioma("en")
    u = rutas(cfg, args)
    datos = json.loads((L["datos"] / "canada.json").read_text(encoding="utf-8"))
    festivos, jurs = datos["festivos"], datos["jurisdicciones"]
    revisado = date.fromisoformat(datos["revisado"])
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/statutory-holidays"
    salida = raiz_en / "statutory-holidays"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    def hoy_de(zona):
        if args.hoy:
            return date.fromisoformat(args.hoy)
        if getattr(args, "ahora", None):
            return datetime.fromisoformat(args.ahora).astimezone(ZoneInfo(zona)).date()
        return datetime.now(ZoneInfo(zona)).date()
    hoy_general = hoy_de("America/Toronto")
    anios = [hoy_general.year, hoy_general.year + 1] if hoy_general.month >= 9 else [hoy_general.year]
    anios_txt = " and ".join(str(a) for a in anios)
    inicio = (L["marca_inicio"], f"{u['en_base']}/")
    urls = []
    ids_de = lambda k: {x if isinstance(x, str) else x[0] for x in k["festivos"]}
    provs_j = [k for k in jurs if k["slug"] != "federal"]
    frec = {}
    for k in provs_j:
        for fid in ids_de(k):
            frec[fid] = frec.get(fid, 0) + 1
    fed_j = next((k for k in jurs if k["slug"] == "federal"), None)

    def comparar_html(j):
        """Lo que distingue a la provincia del resto de Canadá y de la lista federal (contenido propio de cada página)."""
        if j["slug"] == "federal" or not fed_j:
            return ""
        mitad = len(provs_j) / 2
        mios = ids_de(j)
        nom_local = {fid: nm for fid, nm, _r, _a in _ca_lista(j, festivos)}
        nm = lambda fid: nom_local.get(fid) or festivos[fid]["nombre"]
        y_ = lambda lst: lst[0] if len(lst) == 1 else ", ".join(lst[:-1]) + " and " + lst[-1]
        propios = [nm(f_) for f_ in sorted(mios, key=lambda x: frec[x]) if frec[f_] <= mitad]
        faltan = [festivos[f_]["nombre"] for f_ in festivos if f_ not in mios and frec.get(f_, 0) > mitad]
        cuentas = sorted(((len(k["festivos"]), k["nombre"]) for k in provs_j), reverse=True)
        mas = [n_ for c, n_ in cuentas if c == cuentas[0][0]]
        menos = [n_ for c, n_ in cuentas if c == cuentas[-1][0]]
        n = len(j["festivos"])
        pos = 1 + sum(1 for c, _ in cuentas if c > n)
        frases = [f"{j['nombre']} has {n} statutory holidays. That ranks {pos} of {len(provs_j)} provinces and territories: "
                  f"{y_(mas)} {'has' if len(mas) == 1 else 'have'} the most ({cuentas[0][0]}), {y_(menos)} the fewest ({cuentas[-1][0]})."]
        if propios:
            frases.append(f"Less common elsewhere: {y_(propios)}, which fewer than half of the provinces and territories give as a statutory holiday.")
        if faltan:
            frases.append(f"Most provinces and territories have {y_(faltan)}, but {j['nombre']} does not.")
        fed_ids = ids_de(fed_j)
        solo_fed = [festivos[f_]["nombre"] for f_ in festivos if f_ in fed_ids and f_ not in mios]
        solo_prov = [nm(f_) for f_ in festivos if f_ in mios and f_ not in fed_ids]
        fed_txt = f"Bank, airline and other federally regulated staff in {j['nombre']} have a different list."
        if solo_fed:
            fed_txt += f" It adds {y_(solo_fed)}."
        if solo_prov:
            fed_txt += f" It leaves out {y_(solo_prov)}."
        frases.append(fed_txt)
        return (f'<section><h2>How {esc(j["nombre"])} compares with the rest of Canada</h2>'
                + "".join(f'<p style="margin:0 0 12px">{esc(x)}</p>' for x in frases)
                + f'<p style="font-size:14px;color:var(--suave)">See the <a href="{base}/federal/">federal list</a> and '
                  f'<a href="{base}/">every province and territory</a>.</p></section>')

    def nombre_j(j):
        return j.get("titulo", j["nombre"])

    def url_j(j):
        return f"{base}/{j['slug']}/"

    def fechas_j(j, y):
        """[(nombre, fecha, fecha_alterna, id)] del año y, ordenadas."""
        filas = []
        for fid, nombre, regla, alt in _ca_lista(j, festivos):
            f = fecha_de(regla, y)
            fa = fecha_de(festivos[alt]["regla"], y) if alt else None
            filas.append((nombre, f, fa, fid))
        return sorted(filas, key=lambda r: r[1])

    def proximo_j(j, hoy):
        for y in (hoy.year, hoy.year + 1):
            for r in fechas_j(j, y):
                if r[1] >= hoy:
                    return r
        return None

    def fecha_txt(f, fa):
        return f"{larga(f)} or {larga(fa)}" if fa else larga(f)

    resumen = []
    for j in jurs:
        hoy = hoy_de(j["zona"])
        n = len(j["festivos"])
        nom = nombre_j(j)
        cont = contenido_lugar("canada", j["slug"], anios)
        es_fed = j["slug"] == "federal"
        lugar = "for federally regulated workplaces" if es_fed else f"in {j['nombre']}"
        prox = proximo_j(j, hoy)
        dias = (prox[1] - hoy).days
        resumen.append((j, n, prox, dias))
        titulo = (f"Federal Statutory Holidays in Canada {anios_txt}: Canada Labour Code List" if es_fed
                  else f"{j['nombre']} Statutory Holidays {anios_txt}: Dates and Full List")
        h1 = (f"Federal statutory holidays in Canada {anios_txt}" if es_fed else f"{j['nombre']} statutory holidays {anios_txt}")
        sig = f"Next: {prox[0]}, {fecha_txt(prox[1], prox[2])}"
        respuesta = f"{'Federally regulated employers give' if es_fed else j['nombre'] + ' has'} {n} {j['termino']} under {_ca_ley(j)}."
        siguientes = []
        for y in (hoy.year, hoy.year + 1):
            siguientes += [(r[0], r[1]) for r in fechas_j(j, y) if r[1] >= hoy]
        extras = hitos_html(siguientes[:3], hoy)
        destino = salida / j["slug"]
        destino.mkdir(parents=True)
        todas = [(r[0], r[1]) for y in anios for r in fechas_j(j, y)]
        (destino / "holidays.ics").write_text(_ca_ics(f"{nom} statutory holidays", todas, url_j(j)), encoding="utf-8")
        hero = heroe(h1, dias, respuesta, extras, f"{url_j(j)}holidays.ics", taco_html(prox[1], prox[0])).replace("Add to my calendar", "Add all to my calendar")
        hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next: <b>{esc(prox[0])}</b>, {esc(fecha_txt(prox[1], prox[2]))}</p><p class="num"', 1)
        if j.get("intro"):
            hero = hero.replace('</p><ul class="hitos">', f' {esc(j["intro"])}</p><ul class="hitos">', 1)

        tablas = ""
        for y in anios:
            filas = []
            for nombre, f, fa, fid in fechas_j(j, y):
                nota = j.get("notas", {}).get(fid, "")
                if fid == "canada-day" and f.day == 2:
                    nota = (nota + " " if nota else "") + "July 1 falls on a Sunday, so the holiday is Monday, July 2."
                clase = ' class="pasado"' if (fa or f) < hoy else (' class="prox"' if f == prox[1] else "")
                filas.append(f'<tr{clase}><td>{esc(nombre)}' + (f"<small>{esc(nota)}</small>" if nota else "") +
                             f'</td><td>{esc(fecha_txt(f, fa))}</td></tr>')
            tablas += (f'<section class="ca-anio"><h2>{esc("Federal" if es_fed else j["nombre"])} statutory holidays {y}</h2>'
                       f'<table class="ca-t"><thead><tr><th>Holiday</th><th>Date</th></tr></thead><tbody>{"".join(filas)}</tbody></table></section>')
        y_img = anio_imprimible(hoy) if anio_imprimible(hoy) in anios else anios[-1]
        marcas = [{"fecha": f, "nombre": nombre + (f" (or {L['meses'][fa.month - 1][:3]} {fa.day})" if fa else "")} for nombre, f, fa, fid in fechas_j(j, y_img)]
        nombre_img = f"canada-federal-statutory-holidays-{y_img}-calendar" if es_fed else f"{j['slug']}-statutory-holidays-{y_img}-calendar"
        lugar_img = "Canada, federal" if es_fed else j["nombre"]
        fig, head_img, obj_img = IMP.hoja(
            destino, url_j(j), nombre_img, familia="ca", anio=y_img, etiqueta="Statutory holidays", lugar=lugar_img,
            marcas=marcas, cifra=len(marcas), cifra_txt="stat holidays", fuente=f"Based on {_ca_ley(j)}.",
            alt=f"{lugar_img} statutory holidays {y_img} calendar to print, with all {len(marcas)} stat holidays marked",
            titulo_fig=f"Printable {lugar_img} statutory holidays {y_img} calendar")
        tablas += fig
        hasta = hoy + timedelta(days=365)
        fest_f = [(r[0], r[1]) for y in (hoy.year, hoy.year + 1) for r in fechas_j(j, y)]
        puentes = _ca_puentes(fest_f, hoy, hasta)
        corta = lambda d: f"{L['dias'][d.weekday()]}, {L['meses'][d.month - 1]} {d.day}"
        filas_p = "".join(
            f'<tr><td>{esc(nm)}<small>{esc(corta(a))} to {esc(corta(b))}</small></td><td>{tot} days</td>'
            f'<td>{esc(" and ".join(corta(d) for d in pd)) if pd else "None"}</td></tr>' for nm, a, b, tot, pd in puentes)
        puentes_html = (f'<section class="ca-anio"><h2>Long weekends {esc(lugar)} in the next 12 months</h2>'
                        f'<table class="ca-t"><thead><tr><th>Long weekend</th><th>Days off</th><th>Vacation days to take</th></tr></thead>'
                        f'<tbody>{filas_p}</tbody></table><p style="margin-top:8px;font-size:14px;color:var(--suave)">Vacation days are a suggestion '
                        f'to link the holiday with the weekend; they depend on your employer. When a holiday falls on a Saturday or Sunday, a substitute day off '
                        f'may apply under {esc(_ca_ley(j))}; it is not counted here. '
                        f'<a href="{u["en_root"]}/long-weekends/?in=ca-{j["slug"]}">Plan your year with your own days of leave</a>.</p></section>') if puentes else ""
        pronto_html, faq_largo, nat_prox = _ca_pronto(puentes, fest_f, hoy, lugar, corta)
        resumen[-1] = resumen[-1] + (nat_prox,)
        no_html = ""
        if j["no"]:
            no_html = (f'<section><h2>Not statutory holidays {esc(lugar)}</h2><ul class="ca-no">' +
                       "".join(f"<li><b>{esc(a)}</b>{esc(b)}</li>" for a, b in j["no"]) + "</ul></section>")
        nombres = [r[0] for r in fechas_j(j, anios[0])]
        faq = [(f"How many statutory holidays are there {lugar}?",
                f"There are {n} {j['termino']} {lugar} under {_ca_ley(j)}: " + ", ".join(nombres) + "."),
               (f"What is the next statutory holiday {lugar}?",
                f"{prox[0]}, on {fecha_txt(prox[1], prox[2])}" + ("." if dias <= 0 else f", {dias_txt(dias)} from {larga(hoy)}."))]
        if faq_largo:
            faq.append(faq_largo)
        ids = {x if isinstance(x, str) else x[0] for x in j["festivos"]}
        for fid, pregunta in (("boxing-day", "Boxing Day"), ("remembrance", "Remembrance Day"), ("ndtr", "the National Day for Truth and Reconciliation")):
            if fid in ids:
                fr = next(r for r in fechas_j(j, anios[0]) if r[3] == fid)
                faq.append((f"Is {pregunta} a statutory holiday {lugar}?", f"Yes. In {anios[0]} it falls on {larga(fr[1])}."))
            else:
                exp = next((b for a, b in j["no"] if festivos[fid]["nombre"].split(" (")[0] in a), None)
                if exp:
                    faq.append((f"Is {pregunta} a statutory holiday {lugar}?", f"No. {exp}"))
        naturales = [p_ for p_ in puentes if not p_[4]]
        if puentes:
            faq.append((f"What are the long weekends {lugar} in the next 12 months?",
                        (f"There are {len(naturales)} long weekends with no vacation days needed: " +
                         "; ".join(f"{nm} ({corta(a)} to {corta(b)})" for nm, a, b, _, _ in naturales) + "." if naturales else "") +
                        (f" Taking one or two vacation days turns {len(puentes) - len(naturales)} more holidays into a 4 or 5 day break."
                         if len(puentes) > len(naturales) else "")))
        faq += [tuple(x) for x in cont["faq"]]
        otras = lista_html([fila(url_j(k), nombre_j(k), f"{len(k['festivos'])} holidays", "") for k in jurs if k is not j])
        fuentes = "".join(f'<li><a href="{x}" rel="nofollow noopener">{esc(t)}</a></li>' for t, x in con_fuentes(j, cont)["fuentes"])
        main_html = (hero + f'<div class="papel"><div class="w cuerpo"><div>{pronto_html}{tablas}{puentes_html}{no_html}</div><div>{secciones_html(cont, u["en_root"])}{comparar_html(j)}{faq_html(faq)}'
                     f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>List checked against the official source on {larga(revisado)}. '
                     f'Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>. Dates are calculated from each holiday’s legal rule.</p></div>'
                     f'<section><h2>Other provinces and territories</h2>{otras}</section></div></div></div>')
        miga = [inicio, ("Canada statutory holidays", f"{base}/"), (nom if not es_fed else "Federal", url_j(j))]
        desc = f"{sig}. {respuesta} Full list with dates, long weekends, what is not a stat holiday, and a calendar file."
        pagina_web = con_imagen({"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": url_j(j), "inLanguage": "en",
                                 "dateModified": hoy.isoformat(), "description": desc}, obj_img)
        (destino / "index.html").write_text(pagina(ctx, TEMA_CA, titulo, desc, url_j(j), {"cielo": "", "main": main_html}, miga, faq,
                                                   prox[1], extra_head=CSS_CA + head_img, pagina_web=pagina_web), encoding="utf-8")
        urls.append([url_j(j), hoy_general.isoformat()])

    # Portada: Canadá entero
    provs = [r for r in resumen if r[0]["slug"] != "federal"]
    fed = next(r for r in resumen if r[0]["slug"] == "federal")
    comunes = [fid for fid in festivos if all(fid in {x if isinstance(x, str) else x[0] for x in r[0]["festivos"]} for r in provs)]
    nombres_comunes = [festivos[f]["nombre"] for f in comunes]
    minimo, maximo = min(r[1] for r in provs), max(r[1] for r in provs)
    con_min = [r[0]["nombre"] for r in provs if r[1] == minimo]
    con_max = [r[0]["nombre"] for r in provs if r[1] == maximo]
    prox_nac = min(((fecha_de(festivos[f]["regla"], y), festivos[f]["nombre"]) for f in comunes for y in (hoy_general.year, hoy_general.year + 1)
                    if fecha_de(festivos[f]["regla"], y) >= hoy_general))
    dias = (prox_nac[0] - hoy_general).days

    def y_lista(xs):
        return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
    respuesta = (f"Each province and territory sets its own list: from {minimo} holidays in {y_lista(con_min)} to {maximo} in {y_lista(con_max)}. "
                 f"Federally regulated employers give {fed[1]}. The next holiday everywhere in Canada is {prox_nac[1]}, {larga(prox_nac[0])}.")
    h1 = f"Statutory holidays in Canada {anios_txt} by province and territory"
    titulo = f"Statutory Holidays in Canada {anios_txt}: Every Province and Territory"
    filas_p = lista_html([fila(url_j(j), nombre_j(j), f"{j['termino'][0].upper() + j['termino'][1:]} under {_ca_ley(j)}", f"{n} holidays") for j, n, p, d, *_ in resumen])
    orden_ids = sorted({x if isinstance(x, str) else x[0] for r in resumen for x in r[0]["festivos"]},
                       key=lambda f: fecha_de(festivos[f]["regla"], anios[0]))
    cab = "".join(f'<th scope="col"><a href="{url_j(j)}">{esc(j["corto"])}</a></th>' for j, *_ in resumen)
    cuerpo_m = ""
    for fid in orden_ids:
        celdas = ""
        for j, *_ in resumen:
            si = fid in {x if isinstance(x, str) else x[0] for x in j["festivos"]}
            celdas += f'<td class="si">✓</td>' if si else "<td>·</td>"
        cuerpo_m += f'<tr><th scope="row">{esc(festivos[fid]["nombre"])}</th>{celdas}</tr>'
    matriz = (f'<section><h2>Which holidays apply where</h2><div class="ca-m"><table><thead><tr><th>Holiday</th>{cab}</tr></thead>'
              f'<tbody>{cuerpo_m}</tbody></table></div><p style="margin-top:10px;font-size:14px;color:var(--suave)">Quebec gives Good Friday or Easter Monday, '
              f'at the employer’s choice, and calls Victoria Day National Patriots’ Day. Names change by province: Family Day is Louis Riel Day in Manitoba, '
              f'Heritage Day in Nova Scotia and Islander Day in Prince Edward Island.</p></section>')
    pago = json.loads((L["datos"] / "contenido-lugares.json").read_text(encoding="utf-8"))["comparar_pago"]
    por_slug = {r[0]["slug"]: r[0] for r in resumen}
    filas_pg = "".join(f'<tr><th scope="row"><a href="{url_j(por_slug[s])}">{esc("Federal" if s == "federal" else por_slug[s]["nombre"])}</a></th><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td></tr>'
                       for s, a, b, c in pago)
    matriz += (CSS_TXT + '<section class="txt"><h2>Holiday pay, province by province</h2>'
               '<p>Having the same holiday does not mean being paid the same for it. We read the employment standards rules of all 14 jurisdictions and put the three things that change side by side: '
               'how the day is paid if you stay home, how long you must have worked, and what you get if you work it.</p>'
               f'<div class="txt-t"><table><thead><tr><th scope="col">Where</th><th scope="col">Pay for the day off</th><th scope="col">Time in the job</th><th scope="col">If you work that day</th></tr></thead><tbody>{filas_pg}</tbody></table></div>'
               '<p>This is a summary. Most places also require you to work your scheduled shifts before and after the holiday, and unions, managers and some trades have rules of their own. '
               'Open your province for examples in dollars and the official source.</p></section>')
    boxing = [r[0] for r in resumen if "boxing-day" in {x if isinstance(x, str) else x[0] for x in r[0]["festivos"]}]
    faq = [("How many statutory holidays are there in Canada?",
            f"It depends on where you work. Provinces and territories have between {minimo} and {maximo}, and federally regulated employers give {fed[1]}."),
           ("Which statutory holidays apply in every province?",
            f"{y_lista(nombres_comunes)}. In Quebec, Good Friday can be replaced by Easter Monday at the employer’s choice."),
           ("Is Boxing Day a statutory holiday in Canada?",
            "Only for " + y_lista(["federally regulated employers" if j["slug"] == "federal" else j["nombre"] for j in boxing]) + "."),
           ("Do federal statutory holidays apply to everyone?",
            "No. The Canada Labour Code list covers federally regulated workplaces such as banks, airlines and the federal public service. "
            "Most other employees follow the list of their province or territory.")]
    corta_i = lambda d: f"{L['dias'][d.weekday()][:3]}, {L['meses'][d.month - 1][:3]} {d.day}"
    filas_lw = "".join(
        f'<tr><td><a href="{url_j(j)}">{esc(nombre_j(j) if j["slug"] != "federal" else "Federal")}</a></td>'
        f'<td>{esc(r[0])}<small>{esc(corta_i(r[1]))} to {esc(corta_i(r[2]))}</small></td><td>{r[3]} days</td></tr>'
        for j, n, p, d, r in sorted(resumen, key=lambda x: (x[4][1] if x[4] else date.max, x[0]["nombre"])) if r)
    meses_html = ""
    inicio_m = date(hoy_general.year, hoy_general.month, 1)
    todos = [r_[0] for r_ in resumen if r_[0]["slug"] != "federal"]
    por_fecha = {}
    for j, *_ in resumen:
        for y in (hoy_general.year, hoy_general.year + 1):
            for nm, f, fa, fid in fechas_j(j, y):
                if inicio_m <= f < date(inicio_m.year + 1, inicio_m.month, 1):
                    por_fecha.setdefault((f, fid), {"nombres": set(), "donde": []})
                    por_fecha[(f, fid)]["nombres"].add(nm)
                    por_fecha[(f, fid)]["donde"].append(j)
    filas_m = []
    for (f, fid), v in sorted(por_fecha.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        provs_ = [j for j in v["donde"] if j["slug"] != "federal"]
        fed_ = any(j["slug"] == "federal" for j in v["donde"])
        if len(provs_) == len(todos):
            donde = "Everywhere" if fed_ else "All provinces and territories"
        else:
            donde = ", ".join(j["corto"] for j in provs_) + (" and federal" if fed_ else "")
        nombre_m = " / ".join(sorted(v["nombres"], key=len)[:3])
        filas_m.append(f'<tr><td>{esc(L["meses"][f.month - 1])} {f.year}</td><td>{esc(corta_i(f))}</td><td>{esc(nombre_m)}</td><td>{esc(donde)}</td></tr>')
    if filas_m:
        meses_html = (f'<section class="ca-anio"><h2>Statutory holidays by month</h2><table class="ca-t"><thead><tr><th>Month</th><th>Date</th>'
                      f'<th>Holiday</th><th>Where</th></tr></thead><tbody>{"".join(filas_m)}</tbody></table><p style="margin-top:8px;font-size:14px;color:var(--suave)">'
                      f'The next 12 months. Federal means federally regulated workplaces such as banks and airlines.</p></section>')
        enero = [x for x in sorted(por_fecha) if x[0].month == 1 and x[0] >= hoy_general][:3]
        if enero:
            faq.append((f"What are the statutory holidays in January in Canada?",
                        "; ".join(f"{' / '.join(sorted(por_fecha[x]['nombres'], key=len)[:2])} on {corta_i(x[0])}, {x[0].year} "
                                  f"({'everywhere' if len([j for j in por_fecha[x]['donde'] if j['slug'] != 'federal']) == len(todos) else ', '.join(j['corto'] for j in por_fecha[x]['donde'] if j['slug'] != 'federal')})"
                                  for x in enero) + "."))
    largo_html = (f'<section class="ca-anio"><h2>Next long weekend in each province and territory</h2><table class="ca-t"><thead><tr><th>Where</th>'
                  f'<th>Long weekend</th><th>Days off</th></tr></thead><tbody>{filas_lw}</tbody></table><p style="margin-top:8px;font-size:14px;color:var(--suave)">'
                  f'Only breaks of three or more days in a row with no vacation days. Recalculated every day.</p></section>') if filas_lw else ""
    cercano = min((r for *_, r in resumen if r), key=lambda r: r[1], default=None)
    if cercano:
        donde = [nombre_j(j) if j["slug"] != "federal" else "federally regulated workplaces" for j, n, p, d, r in resumen if r and r[1] == cercano[1]]
        quien = "every province and territory" if len(donde) >= len(provs) else y_lista(donde)
        faq.insert(0, ("When is the next long weekend in Canada?",
                       f"The next one is the {cercano[0].split(' and ')[0]} weekend, {corta_i(cercano[1])} to {corta_i(cercano[2])}, in {quien}. "
                       "After that, each province has its own list, so check the table for yours."))
    main_html = (f'<section class="w heroe con-taco"><div class="heroe-t"><h1>{esc(h1)}</h1><p class="num" id="num">{prox_nac[1]} in <b>{dias_txt(dias)}</b></p>'
                 f'<p class="detalle respuesta">{esc(respuesta)}</p><p class="aviso" id="aviso"></p></div>{taco_html(prox_nac[0], prox_nac[1])}</section>'
                 f'<div class="papel"><div class="w cuerpo"><div><section><h2>Choose your province or territory</h2>{filas_p}</section>{largo_html}{meses_html}<p style="margin-top:24px">When CPP, OAS, the child benefit and the GST credit (now CGEB) are paid: <a href="{u["en_root"]}/canada-benefit-payment-dates/">Canada benefit payment dates</a>.</p></div>'
                 f'<div>{faq_html(faq)}<div class="fuentes"><h2>Sources and updates</h2><p>Each page links to the official employment standards source of its province or '
                 f'territory. Lists checked on {larga(revisado)}; dates recalculated every day.</p></div></div></div>'
                 f'<div class="w" style="padding-bottom:72px;position:relative;z-index:1">{matriz}</div></div>')
    miga = [inicio, ("Canada statutory holidays", f"{base}/")]
    desc = respuesta
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en",
                  "dateModified": hoy_general.isoformat(), "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_CA, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              extra_head=CSS_CA, pagina_web=pagina_web), encoding="utf-8")
    urls.insert(0, [f"{base}/", hoy_general.isoformat()])
    print(f"Canada: {len(urls)} páginas en {salida}")
    return urls


# ---------- Estados Unidos: festivos federales (5 U.S.C. 6103 y regla de OPM para fines de semana) ----------
TEMA_US = {"fondo": "#EEF1F7", "texto": "#14213D", "suave": "#4A5A7A", "acento": "#B22234", "suelo": "#D3DAE8", "fuente": "serif"}
US_FEDERALES = [  # (id, nombre legal, nombre común, regla, slug de su cuenta regresiva)
    ("new-year", "New Year's Day", "New Year's Day", {"tipo": "fija", "mes": 1, "dia": 1}, "new-year"),
    ("mlk", "Birthday of Martin Luther King, Jr.", "Martin Luther King Jr. Day", {"tipo": "enesimo", "mes": 1, "dia_semana": 0, "n": 3}, "mlk-day"),
    ("washington", "Washington's Birthday", "Presidents' Day", {"tipo": "enesimo", "mes": 2, "dia_semana": 0, "n": 3}, "presidents-day"),
    ("memorial", "Memorial Day", "Memorial Day", {"tipo": "enesimo", "mes": 5, "dia_semana": 0, "n": -1}, "memorial-day"),
    ("juneteenth", "Juneteenth National Independence Day", "Juneteenth", {"tipo": "fija", "mes": 6, "dia": 19}, "juneteenth"),
    ("independence", "Independence Day", "Independence Day", {"tipo": "fija", "mes": 7, "dia": 4}, "fourth-of-july"),
    ("labor", "Labor Day", "Labor Day", {"tipo": "enesimo", "mes": 9, "dia_semana": 0, "n": 1}, "labor-day"),
    ("columbus", "Columbus Day", "Columbus Day", {"tipo": "enesimo", "mes": 10, "dia_semana": 0, "n": 2}, "columbus-day"),
    ("veterans", "Veterans Day", "Veterans Day", {"tipo": "fija", "mes": 11, "dia": 11}, "veterans-day"),
    ("thanksgiving", "Thanksgiving Day", "Thanksgiving Day", {"tipo": "enesimo", "mes": 11, "dia_semana": 3, "n": 4}, "thanksgiving"),
    ("christmas", "Christmas Day", "Christmas Day", {"tipo": "fija", "mes": 12, "dia": 25}, "christmas"),
]


def _us_observado(f):
    """Sábado: viernes anterior (5 U.S.C. 6103(b)). Domingo: lunes siguiente (EO 11582)."""
    return f - timedelta(days=1) if f.weekday() == 5 else (f + timedelta(days=1) if f.weekday() == 6 else f)


def generar_us(cfg, args, salida_raiz):
    """Página 'US federal holidays' (sitio en inglés)."""
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/us-federal-holidays"
    salida = raiz_en / "us-federal-holidays"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    anios = [hoy.year, hoy.year + 1] if hoy.month >= 9 else [hoy.year]
    anios_txt = " and ".join(str(a) for a in anios)
    corta = lambda d: f"{L['dias'][d.weekday()][:3]}, {L['meses'][d.month - 1][:3]} {d.day}"

    def lista(y):
        return [(comun, legal, fecha_de(r, y), _us_observado(fecha_de(r, y)), slug) for _, legal, comun, r, slug in US_FEDERALES]
    todas = [x for y in (hoy.year - 1, hoy.year, hoy.year + 1, hoy.year + 2) for x in lista(y)]
    futuras = sorted((x for x in todas if x[3] >= hoy), key=lambda x: x[3])
    prox = futuras[0]
    dias = (prox[3] - hoy).days
    titulo = f"US Federal Holidays {anios_txt}: Dates and Days Off"
    h1 = f"US federal holidays {anios_txt}"
    sabados = sorted({x for y in anios for x in lista(y) + lista(y + 1)[:1] if x[2].weekday() == 5 and x[3].year in anios}, key=lambda x: x[3])
    domingos = [x for y in anios for x in lista(y) if x[2].weekday() == 6]
    respuesta = (f"There are 11 federal holidays every year, set by 5 U.S.C. 6103. When one falls on a weekend, federal employees get "
                 f"the Friday before (for a Saturday) or the Monday after (for a Sunday) off.")
    extras = hitos_html([(x[0], x[3]) for x in futuras[:3]], hoy)
    ics = [(x[0] + (" (observed)" if x[3] != x[2] else ""), x[3]) for x in todas if x[3].year in anios]
    (salida / "federal-holidays.ics").write_text(_ca_ics("US federal holidays", ics, f"{base}/"), encoding="utf-8")
    hero = heroe(h1, dias, respuesta, extras, f"{base}/federal-holidays.ics", taco_html(prox[3], prox[0])).replace("Add to my calendar", "Add all to my calendar")
    sig = prox[0] + (" (observed)" if prox[3] != prox[2] else "")
    hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next: <b>{esc(sig)}</b>, {esc(larga(prox[3]))}</p><p class="num"', 1)
    enlace = lambda x: f'<a href="{u["en_root"]}/{x[4]}/">{esc(x[0])}</a>'
    tablas = ""
    for y in anios:
        filas = []
        for x in lista(y):
            comun, legal, f, fo, slug = x
            nota = f"<small>Legal name: {esc(legal)}</small>" if legal != comun else ""
            if fo != f:
                nota += f"<small>{esc(L['dias'][f.weekday()])}, so the day off moves to {esc(L['dias'][fo.weekday()])}</small>"
            clase = ' class="pasado"' if fo < hoy else (' class="prox"' if (fo, comun) == (prox[3], prox[0]) else "")
            filas.append(f'<tr{clase}><td>{enlace(x)}{nota}</td><td>{esc(larga(f))}</td><td>{esc(larga(fo)) if fo != f else "Same day"}</td></tr>')
        # Año Nuevo del año siguiente en sábado: el día libre cae el 31 de diciembre de este año
        sig_ano = lista(y + 1)[0]
        if sig_ano[3].year == y:
            filas.append(f'<tr{" class=pasado" if sig_ano[3] < hoy else ""}><td>{enlace(sig_ano)} {y + 1}<small>January 1, {y + 1} is a Saturday, so the day off is in {y}</small></td>'
                         f'<td>{esc(larga(sig_ano[2]))}</td><td>{esc(larga(sig_ano[3]))}</td></tr>')
        tablas += (f'<section class="ca-anio"><h2>Federal holidays {y}</h2><table class="ca-t"><thead><tr><th>Holiday</th><th>Date</th>'
                   f'<th>Day off for federal employees</th></tr></thead><tbody>{"".join(filas)}</tbody></table></section>')
    sab_txt = "; ".join(f"{x[0]}{' ' + str(x[2].year) if x[2].year != x[3].year else ''} on {corta(x[3])} {x[3].year}" for x in sabados)
    cierres = (f'<section class="ca-anio"><h2>Saturday holidays: who is open on the Friday</h2><p>When a federal holiday falls on a Saturday, federal offices close on the Friday before, '
               f'but <b>Federal Reserve banks stay open</b> that Friday and the <b>Postal Service delivers mail as normal</b>. '
               + (f"In these dates that happens with {esc(sab_txt)}. " if sabados else "")
               + 'When a holiday falls on a Sunday, federal offices and Federal Reserve banks close on the Monday after.</p></section>')
    y_img = anio_imprimible(hoy) if anio_imprimible(hoy) in anios else anios[-1]
    marcas = [{"fecha": x[3], "nombre": x[0] + (f" {x[2].year}" if x[2].year != y_img else "") + (" (observed)" if x[3] != x[2] else ""), "real": x[2]}
              for y in (y_img, y_img + 1) for x in lista(y) if x[3].year == y_img]
    fig, head_img, obj_img = IMP.hoja(
        salida, f"{base}/", f"us-federal-holidays-{y_img}-calendar", familia="us", anio=y_img, etiqueta="Federal holidays", lugar="United States",
        marcas=marcas, cifra=len(marcas), cifra_txt="days off", fuente="Days off for federal employees. Based on 5 U.S.C. 6103 and the OPM schedule.",
        notas="Ringed dates: the holiday itself, when the day off moves to Friday or Monday." if any(m_["real"] != m_["fecha"] for m_ in marcas) else None,
        alt=f"US federal holidays {y_img} calendar to print, with the {len(marcas)} federal days off marked",
        titulo_fig=f"Printable US federal holidays {y_img} calendar")
    tablas += fig
    hasta = hoy + timedelta(days=365)
    puentes = _ca_puentes([(x[0], x[3]) for x in todas], hoy, hasta)
    filas_p = "".join(f'<tr><td>{esc(nm)}<small>{esc(corta(a))} to {esc(corta(b))}</small></td><td>{tot} days</td>'
                      f'<td>{esc(" and ".join(corta(d) for d in pd)) if pd else "None"}</td></tr>' for nm, a, b, tot, pd in puentes)
    puentes_html = (f'<section class="ca-anio"><h2>Federal long weekends in the next 12 months</h2><table class="ca-t"><thead><tr><th>Long weekend</th>'
                    f'<th>Days off</th><th>Vacation days to take</th></tr></thead><tbody>{filas_p}</tbody></table><p style="margin-top:8px;font-size:14px;color:var(--suave)">'
                    f'Based on the federal employee days off. Private employers set their own holidays.</p></section>') if puentes else ""
    nat = next((p_ for p_ in puentes if not p_[4]), None)
    lunes = hoy + timedelta(days=(0 - hoy.weekday()) % 7)
    fest_l = next((x[0] for x in todas if x[3] == lunes), None)
    lunes_txt = "today" if lunes == hoy else larga(lunes).rsplit(",", 1)[0]
    resp_l = f'<span class="si">Yes</span>: {esc(fest_l)}' if fest_l else "No"
    nota_l = "Federal offices are closed." if fest_l else "Regular federal workday."
    bloque_nat = (f'<div><h2>Next federal long weekend</h2><p>{esc(nat[0])}<small>{esc(corta(nat[1]))} to {esc(corta(nat[2]))}: '
                  f'{nat[3]} days off.</small></p></div>') if nat else ""
    pronto = (f'<section class="ca-pronto">{bloque_nat}<div><h2>Is {esc(lunes_txt)} a federal holiday?</h2>'
              f'<p>{resp_l}<small>{nota_l}</small></p></div></section>')
    ult = anios[-1]
    faq = [(f"How many federal holidays are there in {ult}?",
            "There are 11: " + ", ".join(x[0] for x in lista(ult)) + "."),
           ("What is the next federal holiday?",
            f"{sig}, on {larga(prox[3])}" + ("." if dias <= 0 else f", {dias_txt(dias)} from {larga(hoy)}.")),
           *[(f"Are federal offices closed on {larga(date.fromisoformat(i_))}?",
              f"Yes. {x_[0]} is not one of the 11 federal holidays, but the President closed federal offices that day by executive order. "
              "Banks and the stock market follow their own calendars.") for i_, x_ in FED_ORDEN.items() if i_ >= hoy.isoformat()],
           ("What happens when a federal holiday falls on a weekend?",
            "If it falls on a Saturday, most federal employees get the Friday before off (5 U.S.C. 6103(b)). If it falls on a Sunday, they get the Monday after "
            "(Executive Order 11582)." + (f" In these years: {'; '.join(f'{x[0]} {x[2].year}, observed {corta(x[3])}' for x in sabados + domingos)}." if sabados or domingos else "")),
           ("Are banks closed on federal holidays?",
            "Federal Reserve banks close on the 11 federal holidays. When a holiday falls on a Saturday they stay open the Friday before; when it falls on a Sunday they close the Monday after. "
            "Each bank decides its own branch hours, but most follow the Federal Reserve."),
           ("Is mail delivered on federal holidays?",
            "No. Post offices close and regular mail is not delivered on federal holidays. When a holiday falls on a Saturday, post offices are open on the Friday before."),
           ("Is Good Friday a federal holiday?", "No. Good Friday is not on the federal list, although some states and employers give it off."),
           ("Is Inauguration Day a federal holiday?",
            "Only for federal employees in the Washington, DC area, on January 20 every four years after an election. The next one is January 20, 2029.")]
    if nat:
        faq.insert(2, ("When is the next federal long weekend?", f"{nat[0]}: {corta(nat[1])} to {corta(nat[2])}, {nat[3]} days off in a row."))
    fuentes = ('<li><a href="https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/" rel="nofollow noopener">OPM: Federal holidays</a></li>'
               '<li><a href="https://www.federalreserve.gov/aboutthefed/k8.htm" rel="nofollow noopener">Federal Reserve: Holidays observed</a></li>'
               '<li><a href="https://about.usps.com/newsroom/events/" rel="nofollow noopener">USPS: Holidays</a></li>')
    cierres += (f'<p style="margin-top:12px">Social Security and SSI payments also move when they fall on these holidays: see the '
                f'<a href="{u["en_root"]}/social-security-payment-schedule/">Social Security payment schedule</a>.</p>')
    main_html = (hero + f'<div class="papel"><div class="w cuerpo"><div>{pronto}{tablas}{cierres}{puentes_html}</div><div>{faq_html(faq)}'
                 f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>Dates calculated from the rules in 5 U.S.C. 6103 and checked against the OPM '
                 f'schedule on {larga(date(2026, 12, 4))}. Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p></div></div></div></div>')
    inicio = (L["marca_inicio"], f"{u['en_base']}/")
    miga = [inicio, ("US federal holidays", f"{base}/")]
    desc = f"Next: {sig}, {larga(prox[3])}. All 11 US federal holidays for {anios_txt} with the days off when they fall on a weekend, long weekends and a calendar file."
    pagina_web = con_imagen({"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-US",
                             "dateModified": hoy.isoformat(), "description": desc}, obj_img)
    (salida / "index.html").write_text(pagina(ctx, TEMA_US, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              prox[3], extra_head=CSS_CA + head_img, pagina_web=pagina_web), encoding="utf-8")
    print("US: 1 página en us-federal-holidays")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Estados Unidos: calendario de pagos del Seguro Social (SSA, publicación 05-10031) ----------
TEMA_SSA = {"fondo": "#EEF3EE", "texto": "#14261B", "suave": "#4A5F51", "acento": "#1F6B3A", "suelo": "#D5E2D7", "fuente": "serif"}


def _us_festivos_obs(y0, y1):
    return {_us_observado(fecha_de(r, y)) for y in range(y0, y1 + 1) for _, _, _, r, _ in US_FEDERALES}


def _ssa_habil(d, fest):
    """Sábado, domingo o festivo federal: se paga el día hábil anterior (20 CFR 404.1807)."""
    while d.weekday() >= 5 or d in fest:
        d -= timedelta(days=1)
    return d


def _ssa_miercoles(y, m, n):
    p = date(y, m, 1)
    return p + timedelta(days=(2 - p.weekday()) % 7 + 7 * (n - 1))


def _ssa_mes(y, m, fest):
    """Pagos que corresponden al mes m: SSI (día 1), grupo del día 3 y los tres miércoles."""
    return {"ssi": _ssa_habil(date(y, m, 1), fest), "tercero": _ssa_habil(date(y, m, 3), fest),
            "m1": _ssa_habil(_ssa_miercoles(y, m, 2), fest), "m2": _ssa_habil(_ssa_miercoles(y, m, 3), fest),
            "m3": _ssa_habil(_ssa_miercoles(y, m, 4), fest)}


def generar_ssa(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/social-security-payment-schedule"
    salida = raiz_en / "social-security-payment-schedule"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    fest = _us_festivos_obs(hoy.year - 1, hoy.year + 2)
    anios = [hoy.year + 1] if hoy.month >= 10 else [hoy.year]
    ult = anios[-1]
    corta = lambda d: f"{L['dias'][d.weekday()][:3]}, {L['meses'][d.month - 1][:3]} {d.day}"
    meses = [(y, m, _ssa_mes(y, m, fest)) for y in (hoy.year, hoy.year + 1, hoy.year + 2) for m in range(1, 13)]
    grupos = [("ssi", "SSI"), ("tercero", "Paid on the 3rd"), ("m1", "Born 1st–10th"), ("m2", "Born 11th–20th"), ("m3", "Born 21st–31st")]
    todos = sorted((v[k], k, y, m) for y, m, v in meses for k, _ in grupos)
    prox = [x for x in todos if x[0] >= hoy]
    p0 = prox[0]
    nombre_g = dict(grupos)
    dias = (p0[0] - hoy).days
    titulo = f"Social Security Payment Schedule {ult}: Dates by Birthday and SSI"
    h1 = f"Social Security payment schedule {ult}"
    respuesta = ("Retirement, disability and survivor benefits arrive on the 2nd, 3rd or 4th Wednesday of the month, depending on the beneficiary's "
                 "birthday. SSI arrives on the 1st. When a date falls on a weekend or federal holiday, it is paid the business day before.")
    sig = {}
    for k, nm in grupos:
        sig[k] = next(x for x in prox if x[1] == k)
    extras = hitos_html([(nombre_g[k], sig[k][0]) for k in ("m1", "m2", "m3")], hoy)
    hero = heroe(h1, dias, respuesta, extras, None, taco_html(p0[0], nombre_g[p0[1]]))
    hero = re.sub(r'<a class="ics" href="None"[^>]*>.*?</a>', '', hero)
    hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next payment: <b>{esc(nombre_g[p0[1]])}</b>, {esc(larga(p0[0]))}</p><p class="num"', 1)
    # Buscador: día de nacimiento -> próximas fechas
    datos_js = {k: [x[0].isoformat() for x in prox if x[1] == k][:14] for k, _ in grupos}
    buscador = ('<section class="anio-libre"><h2>Find my next payment</h2><form onsubmit="return false">'
                '<label for="ssa-d">Day of the month you were born</label><input id="ssa-d" type="number" inputmode="numeric" min="1" max="31" value="15">'
                '<label style="display:flex;gap:8px;align-items:center;font-weight:400"><input id="ssa-v" type="checkbox" style="width:auto"> '
                'I got benefits before May 1997, or I get both Social Security and SSI</label></form><p id="ssa-r" aria-live="polite"></p></section>'
                "<script>(function(){var D=" + json.dumps(datos_js, separators=(",", ":")) + ";"
                "var f=new Intl.DateTimeFormat('en-US',{weekday:'long',month:'long',day:'numeric',year:'numeric',timeZone:'UTC'});"
                "var d=document.getElementById('ssa-d'),v=document.getElementById('ssa-v'),o=document.getElementById('ssa-r');"
                "function go(){var n=parseInt(d.value,10);var k=v.checked?'tercero':(n<=10?'m1':(n<=20?'m2':'m3'));if(!v.checked&&!(n>=1&&n<=31)){o.textContent='';return}"
                "var x=D[k].slice(0,3).map(function(s){return f.format(new Date(s+'T00:00:00Z'))});"
                "o.textContent='Your next payments: '+x.join('; ')+'.'}"
                "d.addEventListener('input',go);v.addEventListener('change',go);go()})();</script>")
    tablas = ""
    for y in anios:
        filas = []
        for yy, m, v in meses:
            if yy != y:
                continue
            celdas = []
            for k in ("m1", "m2", "m3", "tercero", "ssi"):
                d = v[k]
                pasado = d < hoy
                movido = (d.month != m or d.year != y)
                txt = f"{L['meses'][d.month - 1][:3]} {d.day}" + (f", {d.year}" if d.year != y else "")
                nota = "<small>early</small>" if (k in ("ssi", "tercero") and d.day != (1 if k == "ssi" else 3)) else ""
                celdas.append(f'<td{" class=\"pasado\"" if pasado else ""}>{esc(txt)}{nota}</td>')
            filas.append(f'<tr><th scope="row">{esc(L["meses"][m - 1])}</th>{"".join(celdas)}</tr>')
        tablas += (f'<section class="ca-anio"><h2>Payment dates {y}</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Month</th><th>Born 1–10</th>'
                   f'<th>Born 11–20</th><th>Born 21–31</th><th>Paid on 3rd</th><th>SSI</th></tr></thead><tbody>{"".join(filas)}</tbody></table></div>'
                   f'<p style="margin-top:8px;font-size:14px;color:var(--suave)">"Early" means the usual day falls on a weekend or federal holiday, so the payment comes the business day before, '
                   f'sometimes in the previous month.</p></section>')
    dobles = [(y, m, v["ssi"]) for y, m, v in meses if (v["ssi"].year, v["ssi"].month) != (y, m) and v["ssi"].year == ult]
    dobles_txt = ", ".join(f"{L['meses'][d.month - 1][:3]} {d.day} (for {L['meses'][m - 1]}{' ' + str(y) if y != ult else ''})" for y, m, d in dobles)
    faq = [(f"When will I get my Social Security payment in {ult}?",
            "It depends on your birthday: the 2nd Wednesday of the month if you were born on the 1st to the 10th, the 3rd Wednesday for the 11th to the 20th, "
            "and the 4th Wednesday for the 21st to the 31st."),
           ("When is SSI paid?",
            "On the 1st of each month. When the 1st is a weekend or federal holiday, SSI is paid the business day before"
            + (f". In {ult} the early SSI payments are on {dobles_txt}, so those months get two payments and the next month none." if dobles else ".")),
           ("Who gets paid on the 3rd of the month?",
            "People who started getting Social Security before May 1997, and people who get both Social Security and SSI. Their SSI still arrives on the 1st."),
           ("What if my payment does not arrive?",
            "Social Security asks people to wait three more mailing days before contacting them."),
           (f"How much is the Social Security increase for {ult}?" if ult == 2027 else "When does the yearly increase start?",
            "The cost-of-living adjustment for 2027 is 3.6%. It starts with the January 2027 Social Security payments; SSI recipients see it in the payment issued on December 31, 2026."
            if ult == 2027 else "The cost-of-living adjustment starts with the January payments.")]
    fuentes = ('<li><a href="https://www.ssa.gov/pubs/EN-05-10031-2027.pdf" rel="nofollow noopener">SSA: Schedule of Social Security Benefit Payments 2027</a></li>'
               '<li><a href="https://www.ssa.gov/cola/" rel="nofollow noopener">SSA: Cost-of-living adjustment</a></li>'
               '<li><a href="https://www.ecfr.gov/current/title-20/chapter-III/part-404/subpart-T/section-404.1807" rel="nofollow noopener">20 CFR 404.1807</a></li>')
    main_html = (hero + f'<div class="papel"><div class="w ssa-tabla">{tablas}</div><div class="w cuerpo"><div>{buscador}</div><div>{faq_html(faq)}'
                 f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>Dates follow SSA rules and its {ult} schedule, with weekends and federal holidays moved to the '
                 f'business day before. Not affiliated with the Social Security Administration. Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                 f'<p style="margin-top:10px">Other federal paydays: <a href="{u["en_root"]}/va-payment-dates/">VA payment dates</a> and <a href="{u["en_root"]}/military-pay-dates/">military pay dates</a>.</p></div></div></div></div>')
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Social Security payment schedule", f"{base}/")]
    desc = (f"Next Social Security payment: {nombre_g[p0[1]]}, {larga(p0[0])}. Every {ult} payment date by birthday, SSI and the 3rd-of-month group, "
            "with the dates moved by weekends and holidays.")
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-US",
                  "dateModified": hoy.isoformat(), "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_SSA, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              p0[0], extra_head=CSS_CA + '<style>.ssa-tabla{padding-top:48px}.ssa-tabla .ca-t{width:100%}.ssa-tabla td,.ssa-tabla th{white-space:nowrap}@media (max-width:640px){.ssa-tabla td,.ssa-tabla th{padding:8px 5px;font-size:12.5px}.ssa-tabla td small{display:none}}</style>', pagina_web=pagina_web), encoding="utf-8")
    print("SSA: 1 página en social-security-payment-schedule")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Canadá: fechas de pago de prestaciones (canada.ca) ----------
def generar_ca_pagos(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/canada-benefit-payment-dates"
    salida = raiz_en / "canada-benefit-payment-dates"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/Toronto")
    datos = json.loads((L["datos"] / "canada-pagos.json").read_text(encoding="utf-8"))
    progs = [dict(p_, fechas=[date.fromisoformat(x) for x in p_["fechas"]]) for p_ in datos["programas"]]
    ult = max(f.year for p_ in progs for f in p_["fechas"])
    corta = lambda d: f"{L['meses'][d.month - 1][:3]} {d.day}"
    prox = {p_["id"]: next((f for f in p_["fechas"] if f >= hoy), None) for p_ in progs}
    futuras = sorted((f, p_["nombre"], p_["largo"]) for p_ in progs for f in p_["fechas"] if f >= hoy)
    if not futuras:
        return []
    p0 = futuras[0]
    dias = (p0[0] - hoy).days
    titulo = f"Canada Benefit Payment Dates {ult}: CPP, OAS, CCB and GST Credit (CGEB)"
    h1 = f"Canada benefit payment dates {ult}"
    respuesta = ("CPP and OAS arrive near the end of each month, the Canada child benefit around the 20th, and the Groceries and Essentials Benefit, "
                 "which replaced the GST/HST credit, four times a year. December payments come early because of the holidays.")
    principales = [p_ for p_ in progs if p_["id"] in ("cpp-oas", "ccb", "cgeb")]
    extras = hitos_html([(p_["nombre"], prox[p_["id"]]) for p_ in principales if prox[p_["id"]]], hoy)
    hero = heroe(h1, dias, respuesta, extras, f"{base}/benefit-payments.ics", taco_html(p0[0], p0[1]))
    hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next payment: <b>{esc(p0[1])}</b>, {esc(larga(p0[0]))}</p><p class="num"', 1)
    ics_ev = [(f"{p_['nombre']} payment", f) for p_ in progs for f in p_["fechas"] if f.year == ult and p_["id"] in ("cpp-oas", "ccb", "cgeb", "acwb", "cdb")]
    (salida / "benefit-payments.ics").write_text(_ca_ics("Canada benefit payments", ics_ev, f"{base}/"), encoding="utf-8")
    cols = [p_ for p_ in progs if p_["id"] in ("cpp-oas", "ccb", "cgeb", "acwb", "cdb")]
    filas = []
    for m in range(1, 13):
        celdas = []
        for p_ in cols:
            fs = [f for f in p_["fechas"] if f.year == ult and f.month == m]
            celdas.append(f'<td{" class=\"pasado\"" if fs and fs[0] < hoy else ""}>{esc(", ".join(corta(f) for f in fs)) if fs else "·"}</td>')
        filas.append(f'<tr><th scope="row">{esc(L["meses"][m - 1])}</th>{"".join(celdas)}</tr>')
    tabla = (f'<section class="ca-anio"><h2>All payment dates {ult}</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Month</th>'
             + "".join(f'<th>{esc(p_["nombre"])}</th>' for p_ in cols) + f'</tr></thead><tbody>{"".join(filas)}</tbody></table></div>'
             '<p style="margin-top:8px;font-size:14px;color:var(--suave)">CPP and OAS: Canada Pension Plan and Old Age Security (including GIS). CCB: Canada child benefit. '
             'CGEB: Canada Groceries and Essentials Benefit, formerly the GST/HST credit. ACWB: advance Canada workers benefit. CDB: Canada Disability Benefit.</p></section>')
    prov = [p_ for p_ in progs if p_["id"] in ("otb", "acfb")]
    prov_html = ('<section class="ca-anio"><h2>Provincial payments paid by the CRA</h2><table class="ca-t"><thead><tr><th>Benefit</th><th>Dates ' + str(ult) + '</th></tr></thead><tbody>'
                 + "".join(f'<tr><td>{esc(p_["largo"])}</td><td>{esc(", ".join(corta(f) for f in p_["fechas"] if f.year == ult))}</td></tr>' for p_ in prov)
                 + '</tbody></table></section>')
    cpp = next(p_ for p_ in progs if p_["id"] == "cpp-oas")
    ccb = next(p_ for p_ in progs if p_["id"] == "ccb")
    cgeb = next(p_ for p_ in progs if p_["id"] == "cgeb")
    dic = lambda p_: next((f for f in p_["fechas"] if f.year == ult and f.month == 12), None)
    faq = [(f"When are CPP and OAS paid in {ult}?", "; ".join(corta(f) for f in cpp["fechas"] if f.year == ult) + f", {ult}. Both arrive on the same day."),
           (f"When is the Canada child benefit paid in {ult}?", "; ".join(corta(f) for f in ccb["fechas"] if f.year == ult) + f", {ult}."),
           ("What happened to the GST/HST credit?",
            "It was replaced by the Canada Groceries and Essentials Benefit (CGEB) in July 2026. It is still paid four times a year: "
            + ", ".join(corta(f) for f in cgeb["fechas"] if f.year == ult) + f", {ult}."),
           ("Why are December payments early?",
            f"Because of the Christmas holidays: in {ult} CPP and OAS arrive on {corta(dic(cpp))} and the child benefit on {corta(dic(ccb))}."),
           ("What if my payment does not arrive?",
            "Check your direct deposit details and the payment status in My Service Canada Account (CPP, OAS, CDB) or your CRA account (CCB, CGEB, ACWB) before calling.")]
    fuentes = ('<li><a href="https://www.canada.ca/en/services/benefits/calendar.html" rel="nofollow noopener">Canada.ca: Benefits payment dates</a></li>'
               '<li><a href="https://www.canada.ca/en/revenue-agency/services/child-family-benefits/benefit-payment-dates.html" rel="nofollow noopener">CRA: Payment dates for benefits and credits</a></li>')
    main_html = (hero + f'<div class="papel"><div class="w ssa-tabla">{tabla}</div><div class="w cuerpo"><div>{prov_html}</div><div>{faq_html(faq)}'
                 f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>Dates copied from the Government of Canada payment calendar, checked on '
                 f'{larga(date.fromisoformat(datos["revisado"]))}. Not affiliated with the Government of Canada. Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                 f'<p style="margin-top:10px">Provincial programs: <a href="{u["en_root"]}/aish-payment-dates/">AISH payment dates</a>, <a href="{u["en_root"]}/odsp-payment-dates/">ODSP payment dates</a> and <a href="{u["en_root"]}/ontario-works-payment-dates/">Ontario Works payment dates</a>. '
                 f'Statutory holidays by province: <a href="{u["en_root"]}/statutory-holidays/">Canada statutory holidays</a>.</p></div></div></div></div>')
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Canada benefit payment dates", f"{base}/")]
    desc = (f"Next payment: {p0[1]}, {larga(p0[0])}. Every {ult} date for CPP, OAS, the Canada child benefit, the Groceries and Essentials Benefit "
            "(formerly GST/HST credit), ACWB and the Canada Disability Benefit.")
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-CA",
                  "dateModified": hoy.isoformat(), "description": desc}
    estilo = '<style>.ssa-tabla{padding-top:48px}.ssa-tabla .ca-t{width:100%}.ssa-tabla td,.ssa-tabla th{white-space:nowrap}@media (max-width:640px){.ssa-tabla td,.ssa-tabla th{padding:8px 5px;font-size:12.5px}}</style>'
    (salida / "index.html").write_text(pagina(ctx, TEMA_CA, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              p0[0], extra_head=CSS_CA + estilo, pagina_web=pagina_web), encoding="utf-8")
    print("Canadá pagos: 1 página en canada-benefit-payment-dates")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Fechas de pago de beneficios: AISH, ODSP, Ontario Works, pagas militares (DFAS) y VA ----------
CSS_BEN = ('<style>.ssa-tabla{padding-top:48px}.ssa-tabla .ca-t{width:100%}.ssa-tabla td,.ssa-tabla th{white-space:nowrap}'
           '.ben-montos{margin-top:32px}.ben-montos .ca-t{margin-top:10px}.ben-m{overflow-x:auto}.ben-t{font-size:14px}.ben-t.ben-ancha{min-width:600px}.ben-t th,.ben-t td{padding:8px 7px;border-bottom:1px solid var(--linea)}.ben-t thead th{font-size:12.5px}'
           '.ben-t td.est{font-style:italic;color:var(--suave)}.ben-t td.est::after{content:"*";color:var(--acento);font-style:normal;margin-left:1px}'
           '.ben-t tr.prox th,.ben-t tr.prox td{background:color-mix(in srgb,var(--acento) 9%,transparent)}.ben-t tr.prox th{box-shadow:inset 3px 0 0 var(--acento)}'
           '.ben-t tr.pasado th,.ben-t tr.pasado td{color:var(--suave);opacity:.75}.ben-ley{margin-top:10px;font-size:14px;color:var(--suave);max-width:72ch}'
           '.ben-reglas{list-style:none;margin:0;padding:0;counter-reset:r}.ben-reglas li{counter-increment:r;padding:14px 0 14px 44px;border-bottom:1px solid var(--linea);position:relative}'
           '.ben-reglas li::before{content:counter(r);position:absolute;left:0;top:12px;width:30px;height:30px;border:2px solid var(--acento);color:var(--acento);'
           'border-radius:50%;display:grid;place-items:center;font:700 14px/1 system-ui,sans-serif}.ben-reglas b{display:block;margin-bottom:2px}'
           '@media (max-width:640px){.ssa-tabla td,.ssa-tabla th{padding:8px 5px;font-size:12.5px}}</style>')


def _ben_fecha(celda):
    """Celda de beneficios.json: 'AAAA-MM-DD' (oficial) o {'f': 'AAAA-MM-DD', 'est': true} (calculada con la regla oficial)."""
    if isinstance(celda, dict):
        return date.fromisoformat(celda["f"]), bool(celda.get("est"))
    return date.fromisoformat(celda), False


def _ben_habiles_antes(d, n, fest):
    """n-ésimo día hábil antes de d (sin contar d). Regla de Alberta: 4 días hábiles antes del día 1."""
    k = 0
    while k < n:
        d -= timedelta(days=1)
        if d.weekday() < 5 and d not in fest:
            k += 1
    return d


def _us_festivos_banco(y0, y1):
    """Festivos de la Reserva Federal (K.8): el domingo pasa al lunes; el sábado no se traslada (los bancos abren el viernes)."""
    out = set()
    for y in range(y0, y1 + 1):
        for _, _, _, r, _ in US_FEDERALES:
            f = fecha_de(r, y)
            if f.weekday() == 6:
                out.add(f + timedelta(days=1))
            elif f.weekday() < 5:
                out.add(f)
    return out


def generar_beneficios(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    datos = json.loads((L["datos"] / "beneficios.json").read_text(encoding="utf-8"))
    urls = []
    for pg in datos["paginas"]:
        base = f"{u['en_root']}/{pg['slug']}"
        salida = raiz_en / pg["slug"]
        if salida.exists():
            shutil.rmtree(salida)
        salida.mkdir(parents=True)
        hoy = _hoy(args, pg["zona"])
        cols = pg["columnas"]
        filas = [(f["mes"], {c_["id"]: _ben_fecha(f["fechas"][c_["id"]]) for c_ in cols if c_["id"] in f["fechas"]}) for f in pg["filas"]]
        futuras = sorted((d, est, c_["nombre"], mes) for mes, fs in filas for c_ in cols if c_["id"] in fs for d, est in [fs[c_["id"]]] if d >= hoy)
        if not futuras:
            print(f"Beneficios: {pg['slug']} sin fechas futuras; se omite")
            continue
        p0 = futuras[0]
        dias = (p0[0] - hoy).days
        corta = lambda d: f"{L['dias'][d.weekday()][:3]}, {L['meses'][d.month - 1][:3]} {d.day}" + ("" if d.year == hoy.year else f", {d.year}")
        nombre_p0 = p0[2] if len(cols) > 1 else pg["corto"]
        prox_col = [(c_["nombre"] if len(cols) > 1 else pg["corto"], next((d for d, _, n, _ in futuras if n == c_["nombre"]), None)) for c_ in cols]
        extras = hitos_html([(n, d) for n, d in prox_col if d], hoy)
        hero = heroe(pg["h1"], dias, pg["respuesta"], extras, f"{base}/payment-dates.ics", taco_html(p0[0], pg["corto"]))
        aviso_est = " (expected)" if p0[1] else ""
        hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next payment: <b>{esc(nombre_p0)}</b>, {esc(larga(p0[0]))}{aviso_est}</p><p class="num"', 1)
        ics_ev = [(f"{pg['corto'] if len(cols) == 1 else c_['nombre']} payment" + (" (expected)" if fs[c_["id"]][1] else ""), fs[c_["id"]][0])
                  for _, fs in filas for c_ in cols if c_["id"] in fs and fs[c_["id"]][0] >= hoy - timedelta(days=31)]
        (salida / "payment-dates.ics").write_text(_ca_ics(pg["h1"].capitalize(), ics_ev, f"{base}/"), encoding="utf-8")
        mes_prox = p0[3]
        trs = []
        for mes, fs in filas:
            ult_f = max((d for d, _ in fs.values()), default=None)
            clase = "prox" if mes == mes_prox else ("pasado" if ult_f and ult_f < hoy else "")
            celdas = "".join(
                (f'<td class="est"><time datetime="{fs[c_["id"]][0].isoformat()}">{esc(corta(fs[c_["id"]][0]))}</time></td>' if fs[c_["id"]][1]
                 else f'<td><time datetime="{fs[c_["id"]][0].isoformat()}">{esc(corta(fs[c_["id"]][0]))}</time></td>') if c_["id"] in fs else "<td>TBC</td>"
                for c_ in cols)
            trs.append(f'<tr{f" class={chr(34)}{clase}{chr(34)}" if clase else ""}><th scope="row">{esc(mes)}</th>{celdas}</tr>')
        hay_est = any(est for _, fs in filas for _, est in fs.values())
        tabla = (f'<section class="ca-anio"><h2>Payment schedule</h2><div class="ben-m"><table class="ca-t ben-t{' ben-ancha' if len(cols) > 2 else ''}"><thead><tr><th>{esc(pg["col_mes"])}</th>'
                 + "".join(f'<th>{esc(c_["nombre"])}</th>' for c_ in cols) + f'</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
                 + f'<p class="ben-ley">{esc(pg["leyenda"])}' + (' <span style="color:var(--acento)">*</span> = expected date.' if hay_est else "") + '</p></section>')
        reglas = ('<section><h2>How the payment date works</h2><ol class="ben-reglas">'
                  + "".join(f"<li><b>{esc(t)}</b>{esc(x)}</li>" for t, x in pg["reglas"]) + "</ol></section>")
        mo = pg.get("montos")
        if mo:
            tabla_mo = ""
            if mo["filas"]:
                tabla_mo = ('<table class="ca-t ben-t"><thead><tr>' + "".join(f"<th>{esc(x)}</th>" for x in mo["columnas"]) + "</tr></thead><tbody>"
                            + "".join("<tr><th scope=\"row\">" + esc(f[0]) + "</th>" + "".join(f"<td>{esc(x)}</td>" for x in f[1:]) + "</tr>" for f in mo["filas"])
                            + "</tbody></table>")
            reglas += (f'<section class="ben-montos"><h2>{esc(mo["titulo"])}</h2><p>{esc(mo["intro"])}</p>{tabla_mo}'
                       f'<p class="ben-ley">{esc(mo["nota"])} Source: <a href="{esc(mo["fuente"][1])}" rel="nofollow noopener">{esc(mo["fuente"][0])}</a>, '
                       f'checked on {larga(date.fromisoformat(mo["revisado"]))}.</p></section>')
        fuentes = "".join(f'<li><a href="{esc(url)}" rel="nofollow noopener">{esc(t)}</a></li>' for t, url in pg["fuentes"])
        rel = " · ".join(f'<a href="{u["en_root"]}/{s}/">{esc(t)}</a>' for t, s in pg["relacionadas"])
        main_html = (hero + f'<div class="papel"><div class="w ssa-tabla">{tabla}</div><div class="w cuerpo"><div>{reglas}</div><div>{faq_html(pg["faq"])}'
                     f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>{esc(pg["nota_fuente"])} Checked on {larga(date.fromisoformat(pg["revisado"]))}. '
                     f'Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                     f'<p style="margin-top:10px">Related: {rel}.</p></div></div></div></div>')
        miga = [(L["marca_inicio"], f"{u['en_base']}/"), (pg["h1"].rsplit(" ", 1)[0].capitalize(), f"{base}/")]
        desc = f"Next payment: {nombre_p0}, {larga(p0[0])}{aviso_est}. " + pg["desc"]
        pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": pg["titulo"], "url": f"{base}/", "inLanguage": pg["idioma"],
                      "dateModified": hoy.isoformat(), "description": desc}
        tema = dict(pg["tema"])
        (salida / "index.html").write_text(pagina(ctx, tema, pg["titulo"], desc, f"{base}/", {"cielo": "", "main": main_html}, miga, pg["faq"],
                                                  p0[0], extra_head=CSS_CA + CSS_BEN, pagina_web=pagina_web), encoding="utf-8")
        urls.append([f"{base}/", hoy.isoformat()])
    print(f"Beneficios: {len(urls)} páginas")
    return urls


# ---------- Cambio de hora: EE. UU. y Reino Unido (#30 de la lista) ----------
TEMA_DST = {"fondo": "#EDEFF6", "texto": "#161B33", "suave": "#4B5275", "acento": "#C2541B", "suelo": "#D6DAEA", "fuente": "serif"}
_DST_REGLAS = {  # 15 U.S.C. 260a y Summer Time Order 2002 (GOV.UK)
    "us_ini": {"tipo": "enesimo", "mes": 3, "dia_semana": 6, "n": 2}, "us_fin": {"tipo": "enesimo", "mes": 11, "dia_semana": 6, "n": 1},
    "uk_ini": {"tipo": "enesimo", "mes": 3, "dia_semana": 6, "n": -1}, "uk_fin": {"tipo": "enesimo", "mes": 10, "dia_semana": 6, "n": -1},
}


def generar_dst(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/daylight-saving-time"
    salida = raiz_en / "daylight-saving-time"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    f_ = lambda k, y: fecha_de(_DST_REGLAS[k], y)
    etiquetas = {"us_ini": "US: clocks go forward", "us_fin": "US: clocks go back", "uk_ini": "UK: clocks go forward", "uk_fin": "UK: clocks go back"}
    cambios = sorted((f_(k, y), k) for y in (hoy.year, hoy.year + 1) for k in _DST_REGLAS if f_(k, y) >= hoy)
    p0, k0 = cambios[0]
    y_us = next(y for y in (hoy.year, hoy.year + 1) if f_("us_fin", y) >= hoy)
    anio = p0.year
    dias = (p0 - hoy).days
    corta = lambda d: f"{L['meses'][d.month - 1][:3]} {d.day}"
    us_i, us_f, uk_i, uk_f = f_("us_ini", anio), f_("us_fin", anio), f_("uk_ini", anio), f_("uk_fin", anio)
    if k0.endswith("_ini"):  # próximo cambio en primavera: la búsqueda es "cuándo se adelanta la hora"
        titulo = f"Daylight Saving Time {anio}: Clocks Go Forward {corta(us_i)} (US) and {corta(uk_i)} (UK)"
    else:
        titulo = f"Daylight Saving Time {anio} Ends: Clocks Go Back {corta(us_f)} (US) and {corta(uk_f)} (UK)"
    h1 = f"When is daylight saving time {anio}?"
    respuesta = (f"In the US, daylight saving time {anio} starts on Sunday, {L['meses'][us_i.month - 1]} {us_i.day}, at 2:00 a.m., when clocks go forward one hour, "
                 f"and ends on Sunday, {L['meses'][us_f.month - 1]} {us_f.day}, when they go back. In the UK the clocks go forward on {corta(uk_i)} and back on {corta(uk_f)}.")
    extras = hitos_html([(etiquetas[k], f_(k, anio)) for k in _DST_REGLAS if f_(k, anio) >= hoy], hoy)
    hero = heroe(h1, dias, respuesta, extras, f"{base}/clock-changes.ics", taco_html(p0, etiquetas[k0].split(": ")[1].capitalize()))
    hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next change: <b>{esc(etiquetas[k0])}</b>, {esc(larga(p0))}</p><p class="num"', 1)
    ics_ev = [(etiquetas[k], f_(k, y)) for y in (anio, anio + 1) for k in _DST_REGLAS]
    (salida / "clock-changes.ics").write_text(_ca_ics("Clock changes (US and UK)", ics_ev, f"{base}/"), encoding="utf-8")
    filas = "".join(f'<tr><th scope="row">{y}</th>' + "".join(f'<td>{esc(corta(f_(k, y)))}</td>' for k in ("us_ini", "us_fin", "uk_ini", "uk_fin")) + "</tr>"
                    for y in range(anio, anio + 5))
    tabla = ('<section class="ca-anio"><h2>Clock change dates, ' + f"{anio}–{anio + 4}" + '</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Year</th>'
             '<th>US starts</th><th>US ends</th><th>UK starts</th><th>UK ends</th></tr></thead><tbody>' + filas + '</tbody></table></div>'
             '<p style="margin-top:8px;font-size:14px;color:var(--suave)">US: second Sunday in March to first Sunday in November, at 2:00 a.m. local time. '
             'UK: last Sunday in March at 1:00 a.m. GMT to last Sunday in October at 2:00 a.m. BST.</p></section>')
    reglas_html = ('<section><h2>How the change works</h2><table class="ca-t"><thead><tr><th></th><th>Spring</th><th>Fall</th></tr></thead><tbody>'
                   f'<tr><td>United States</td><td>{esc(corta(us_i))}: 2:00 a.m. becomes 3:00 a.m.</td><td>{esc(corta(us_f))}: 2:00 a.m. becomes 1:00 a.m.</td></tr>'
                   f'<tr><td>United Kingdom</td><td>{esc(corta(uk_i))}: 1:00 a.m. becomes 2:00 a.m.</td><td>{esc(corta(uk_f))}: 2:00 a.m. becomes 1:00 a.m.</td></tr>'
                   '</tbody></table><p style="margin-top:12px">Hawaii and most of Arizona stay on standard time all year (the Navajo Nation in Arizona does change), '
                   'and so do Puerto Rico, the US Virgin Islands, Guam, the Northern Mariana Islands and American Samoa.</p></section>')
    faq = [(f"When does daylight saving time start in {anio}?",
            f"In the US on Sunday, {L['meses'][us_i.month - 1]} {us_i.day}, {anio}, at 2:00 a.m. local time. In the UK on Sunday, {L['meses'][uk_i.month - 1]} {uk_i.day}, at 1:00 a.m."),
           (f"When does daylight saving time end in {anio}?",
            f"In the US on Sunday, {L['meses'][us_f.month - 1]} {us_f.day}, {anio}. In the UK the clocks go back on Sunday, {L['meses'][uk_f.month - 1]} {uk_f.day}."),
           ("Do we lose or gain an hour?", "You lose an hour of sleep in March, when clocks go forward (spring forward), and get it back in the fall, when they go back (fall back)."),
           ("Why do the US and UK change on different days?",
            "The US moved its dates in 2007: second Sunday in March and first Sunday in November. The UK uses the last Sunday in March and October, like the rest of Europe, "
            "so for two or three weeks each spring and one week each fall the time difference is one hour smaller."),
           ("Does my phone change the time by itself?", "Yes, phones and computers set to update the time automatically change on their own. Ovens, car clocks and watches usually need to be changed by hand.")]
    fuentes = ('<li><a href="https://www.transportation.gov/regulations/daylight-saving-time-time-zones" rel="nofollow noopener">US Department of Transportation: Daylight saving time</a></li>'
               '<li><a href="https://www.law.cornell.edu/uscode/text/15/260a" rel="nofollow noopener">15 U.S.C. 260a: Advancement of time</a></li>'
               '<li><a href="https://www.gov.uk/when-do-the-clocks-change" rel="nofollow noopener">GOV.UK: When do the clocks change?</a></li>')
    main_html = (hero + f'<div class="papel"><div class="w ssa-tabla">{tabla}</div><div class="w cuerpo"><div>{reglas_html}</div><div>{faq_html(faq)}'
                 f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>Dates calculated from the rules in US law and the UK Summer Time Order. '
                 f'Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                 f'<p style="margin-top:10px">Public holidays: <a href="{u["en_root"]}/us-federal-holidays/">US federal holidays</a> and '
                 f'<a href="{u["en_root"]}/uk-bank-holidays/">UK bank holidays</a>.</p></div></div></div></div>')
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Daylight saving time", f"{base}/")]
    desc = (f"Next clock change: {etiquetas[k0]} on {larga(p0)}. Daylight saving time {anio} starts {corta(us_i)} and ends {corta(us_f)} in the US; "
            f"UK clocks change {corta(uk_i)} and {corta(uk_f)}.")
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-US",
                  "dateModified": hoy.isoformat(), "description": desc}
    estilo = '<style>.ssa-tabla{padding-top:48px}.ssa-tabla .ca-t{width:100%}.ssa-tabla td,.ssa-tabla th{white-space:nowrap}@media (max-width:640px){.ssa-tabla td,.ssa-tabla th{padding:8px 5px;font-size:12.5px}}</style>'
    (salida / "index.html").write_text(pagina(ctx, TEMA_DST, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              p0, extra_head=CSS_CA + estilo, pagina_web=pagina_web), encoding="utf-8")
    print("Cambio de hora: 1 página en daylight-saving-time")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Festivos estatales de EE. UU. (#20): días que cierran las oficinas del estado ----------
def _estado_dia(fe, regla_finde, sab_viernes=False):
    """Devuelve (fecha en que cierran o None, nota) según la regla de fin de semana de cada estado."""
    wd = fe.weekday()
    if wd < 5:
        return fe, ""
    if regla_finde == "no_se_mueve":
        return None, "falls on a " + L["dias"][wd] + "; no day off"
    if wd == 6:
        return fe + timedelta(days=1), "observed Monday"
    if regla_finde == "sab_viernes" or sab_viernes:
        return fe - timedelta(days=1), "observed Friday"
    return None, "falls on a Saturday; holiday credit, offices open Friday"


def _y_lista(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _estados_comparados_html(anio, resumen, cierran, u):
    """Comparación de los estados calculada con nuestros datos: cuántos cierran cada día y dónde hay más y menos festivos."""
    _enesimo = lambda y, mes, dia, n: fecha_de({"tipo": "enesimo", "mes": mes, "dia_semana": dia, "n": n}, y)
    por_n = {}
    for e, n, _, _ in resumen:
        por_n.setdefault(n, []).append(e)
    enlaza = lambda es_: _y_lista([f'<a href="{u["en_root"]}/us-state-holidays/{e["slug"]}/">{esc(e["nombre"])}</a>' for e in es_])
    mas, menos = max(por_n), min(por_n)
    comun = max(por_n, key=lambda n: len(por_n[n]))
    gracias = _enesimo(anio, 11, 3, 4)
    obs = lambda d: d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d
    navidad = obs(date(anio, 12, 25))
    dias = [("Presidents’ Day", _enesimo(anio, 2, 0, 3)), ("Good Friday", pascua(anio) - timedelta(days=2)), ("Juneteenth", obs(date(anio, 6, 19))),
            ("Columbus Day / Indigenous Peoples’ Day", _enesimo(anio, 10, 0, 2)), ("Veterans Day", obs(date(anio, 11, 11))),
            ("Day after Thanksgiving", gracias + timedelta(days=1)),
            ("Christmas Eve" if navidad.day != 24 else "Christmas, observed on the Friday", date(anio, 12, 24))]
    total = len(resumen)
    filas = ""
    for nombre, d in dias:
        no = [e for e, *_ in resumen if d not in cierran[e["nombre"]]]
        si = [e for e, *_ in resumen if d in cierran[e["nombre"]]]
        corto = "All of them" if not no else "None" if not si else f"Only {enlaza(si)}" if len(si) <= len(no) else f"All except {enlaza(no)}"
        filas += (f'<tr><th scope="row">{nombre}<small style="display:block;font-weight:400;color:var(--suave)">{larga(d)}</small></th>'
                  f'<td style="white-space:nowrap">{len(si)} of {total}</td><td>{corto}</td></tr>')
    return (CSS_TXT + '<div class="w" style="padding-bottom:72px;position:relative;z-index:1">'
            f'<section class="txt"><h2>How the {total} states compare in {anio}</h2>'
            f'<p>We counted the weekdays on which state offices close in {anio}, one state at a time. The most common number is {comun} days. '
            f'{enlaza(por_n[mas])} {"have" if len(por_n[mas]) > 1 else "has"} the most, with {mas}, and {enlaza(por_n[menos])} the fewest, with {menos}.</p>'
            '<p>New Year’s Day, Memorial Day, Labor Day and Thanksgiving are the easy ones. These are the dates where the answer depends on the state:</p>'
            f'<div class="txt-t"><table><thead><tr><th scope="col">Date</th><th scope="col">States that close</th><th scope="col">Which</th></tr></thead><tbody>{filas}</tbody></table></div></section>'
            '<section class="txt"><h2>What a state holiday does and does not close</h2>'
            '<ul><li><b>State offices</b> such as the DMV, tax offices and most state courts follow the state list.</li>'
            '<li><b>Banks and the mail</b> follow the federal calendar, not the state one. On a state-only holiday they open.</li>'
            '<li><b>Public schools</b> are decided by each district, which can open on a state holiday or close when the offices are open.</li>'
            '<li><b>Private employers</b> choose their own days. A state holiday does not by itself give anyone paid time off.</li></ul>'
            '<p>Weekends are the other trap. Most states move a Saturday holiday to Friday and a Sunday one to Monday, as the federal government does, but some do not move the Saturday ones at all. '
            'Each state page gives the rule and the law behind it.</p></section></div>')


def lista_estado(e, y):
    """Festivos de un estado en un año, con el día en que cierran las oficinas (None si no cierran)."""
    out = []
    if "lista" in e:  # estados con calendario oficial publicado: fechas tal cual
        notas = {"pase": "Saturday pass day; offices open, employees earn holiday leave",
                 "flotante": "floating holiday; offices open", "opcional": "optional holiday", "guardia": "skeleton crew; offices open"}
        for r in e["lista"].get(str(y), []):
            fe, c = date.fromisoformat(r["f"]), (date.fromisoformat(r["c"]) if r["c"] else None)
            out.append({"n": r["n"], "f": fe, "cierre": c, "nota": r.get("nota") or notas.get(r["e"], ""), "propio": r["p"], "estado": r["e"]})
        return out
    for h in e["festivos"]:
        fe = fecha_de(h["r"], y)
        est = h.get("estado", "cierre")
        if est == "cierre":
            cierre, nota = _estado_dia(fe, e["fin_de_semana"], h.get("sab_viernes"))
        else:
            cierre, nota = None, ("skeleton crew; offices open" if est == "guardia" else "optional holiday")
        out.append({"n": h["n"], "f": fe, "cierre": cierre, "nota": nota, "propio": h.get("propio"), "estado": est})
    if e["fin_de_semana"] == "sab_viernes" and date(y + 1, 1, 1).weekday() == 5:  # el 1 de enero en sábado se libra el 31 de diciembre
        out.append({"n": f"New Year's Day {y + 1}", "f": date(y + 1, 1, 1), "cierre": date(y, 12, 31), "nota": "observed Friday", "propio": None, "estado": "cierre"})
    return out


# Estados que comparten frontera (Alaska y Hawái no tienen vecinos)
VECINOS_US = {k: v.split() for k, v in {
    "AL": "FL GA MS TN", "AZ": "CA NV NM UT", "AR": "LA MS MO OK TN TX", "CA": "AZ NV OR", "CO": "KS NE NM OK UT WY",
    "CT": "MA NY RI", "DE": "MD NJ PA", "FL": "AL GA", "GA": "AL FL NC SC TN", "ID": "MT NV OR UT WA WY", "IL": "IN IA KY MO WI",
    "IN": "IL KY MI OH", "IA": "IL MN MO NE SD WI", "KS": "CO MO NE OK", "KY": "IL IN MO OH TN VA WV", "LA": "AR MS TX", "ME": "NH",
    "MD": "DE PA VA WV", "MA": "CT NH NY RI VT", "MI": "IN OH WI", "MN": "IA ND SD WI", "MS": "AL AR LA TN",
    "MO": "AR IL IA KS KY NE OK TN", "MT": "ID ND SD WY", "NE": "CO IA KS MO SD WY", "NV": "AZ CA ID OR UT", "NH": "ME MA VT",
    "NJ": "DE NY PA", "NM": "AZ CO OK TX", "NY": "CT MA NJ PA VT", "NC": "GA SC TN VA", "ND": "MN MT SD", "OH": "IN KY MI PA WV",
    "OK": "AR CO KS MO NM TX", "OR": "CA ID NV WA", "PA": "DE MD NJ NY OH WV", "RI": "CT MA", "SC": "GA NC",
    "SD": "IA MN MT NE ND WY", "TN": "AL AR GA KY MS MO NC VA", "TX": "AR LA NM OK", "UT": "AZ CO ID NV WY", "VT": "MA NH NY",
    "VA": "KY MD NC TN WV", "WA": "ID OR", "WV": "KY MD OH PA VA", "WI": "IL IA MI MN", "WY": "CO ID MT NE SD UT"}.items()}


def vecinos_html(e, anio, por_abrev, cierres, base, corta):
    """Tabla con los estados fronterizos: cuántos días cierran y en qué fechas no coinciden con este estado."""
    vec = [por_abrev[a] for a in VECINOS_US.get(e["abrev"], []) if a in por_abrev]
    if not vec:
        return ""
    aqui = cierres[e["abrev"]]
    fechas = lambda ds: ", ".join(corta(d).split(", ")[1] for d in sorted(ds)) or "None"
    filas = "".join(f'<tr><th scope="row"><a href="{base}/{o["slug"]}/">{esc(o["nombre"])}</a></th><td>{len(cierres[o["abrev"]])}</td>'
                    f'<td>{fechas(set(cierres[o["abrev"]]) - set(aqui))}</td><td>{fechas(set(aqui) - set(cierres[o["abrev"]]))}</td></tr>' for o in vec)
    return (CSS_TXT + f'<section class="txt"><h2>{esc(e["nombre"])} and its {"neighbor" if len(vec) == 1 else "neighbors"} in {anio}</h2><div class="txt-t"><table><thead><tr>'
            f'<th scope="col">State</th><th scope="col">Days</th><th scope="col">Closed there, open in {esc(e["nombre"])}</th><th scope="col">Closed only in {esc(e["nombre"])}</th>'
            f'</tr></thead><tbody>{filas}</tbody></table></div></section>')


def generar_estados(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/us-state-holidays"
    salida = raiz_en / "us-state-holidays"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    datos = json.loads((L["datos"] / "estados-us.json").read_text(encoding="utf-8"))
    anio = hoy.year + 1 if hoy.month >= 10 else hoy.year
    corta = lambda d: f"{L['dias'][d.weekday()][:3]}, {L['meses'][d.month - 1][:3]} {d.day}"
    estilo = '<style>.est-t{width:100%}.est-t td.no{color:var(--suave)}.est-t small{display:block;color:var(--suave);font-size:12.5px}</style>'
    textos = json.loads((L["datos"] / "contenido-estados.json").read_text(encoding="utf-8"))["estados"]
    por_abrev = {e["abrev"]: e for e in datos["estados"]}
    dias_cierre = {a: {x["cierre"] for x in lista_estado(e, anio) if x["cierre"]} for a, e in por_abrev.items()}
    salidas, resumen, cierran = [], [], {}
    for e in datos["estados"]:
        cont = textos[e["slug"]]
        cont = {**cont, "secciones": [s for s in cont["secciones"] if s.get("anio", anio) == anio]}
        def lista(y):
            return lista_estado(e, y)
        todas = [x for y in (hoy.year, hoy.year + 1) for x in lista(y)]
        prox = min((x for x in todas if x["cierre"] and x["cierre"] >= hoy), key=lambda x: x["cierre"])
        dias = (prox["cierre"] - hoy).days
        filas_y = lista(anio)
        cierres = [x for x in filas_y if x["cierre"]]
        dir_e = salida / e["slug"]
        dir_e.mkdir()
        url = f"{base}/{e['slug']}/"
        seo = e.get("seo", {}).get(str(anio))  # título y descripción propios (dic 2026); si no hay, la plantilla
        titulo = seo["titulo"] if seo else f"{e['nombre']} State Holidays {anio}: State Employee Holiday Schedule"
        h1 = f"{e['nombre']} state holidays {anio}"
        propios = []
        for x in filas_y:
            if x["propio"] and x["cierre"]:
                nn = sum(1 for z in filas_y if z["n"] == x["n"] and z["propio"] and z["cierre"])
                etiqueta = x["n"] + (f" ({nn} days)" if nn > 1 else "")
                if etiqueta not in propios:
                    propios.append(etiqueta)
        pases = [x["n"] for x in filas_y if x["estado"] == "pase"]
        flot = [x["n"] for x in filas_y if x["estado"] == "flotante"]
        extra = ((f"{_y_lista(pases)} {'fall' if len(pases) > 1 else 'falls'} on a Saturday: offices stay open and employees earn holiday leave instead. " if pases else "")
                 + (f"{_y_lista(flot)} {'are floating holidays' if len(flot) > 1 else 'is a floating holiday'} for some employees. " if flot else ""))
        nf = e["no_federales"]
        nf_txt = (f"{_y_lista(nf)} {'are not state holidays' if len(nf) > 1 else 'is not a state holiday'}") if nf else ""
        respuesta = (f"{e['nombre']} state offices close on {len(cierres)} days in {anio}. "
                     + (f"Days off that are not federal holidays: {_y_lista(propios)}. " if propios else "")
                     + (nf_txt + ". " if nf else "") + extra
                     + ("It has no state holidays of its own. " if not propios and not nf and not extra else ""))
        hitos = hitos_html([(x["n"], x["cierre"]) for x in sorted(todas, key=lambda x: x["cierre"] or date.max) if x["cierre"] and x["cierre"] >= hoy][:4], hoy)
        hero = heroe(h1, dias, respuesta.strip(), hitos, f"{url}{e['slug']}-state-holidays.ics", taco_html(prox["cierre"], prox["n"]))
        hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next day off for state employees: <b>{esc(prox["n"])}</b>, {esc(larga(prox["cierre"]))}</p><p class="num"', 1)
        (dir_e / f"{e['slug']}-state-holidays.ics").write_text(
            _ca_ics(f"{e['nombre']} state holidays", [(x["n"], x["cierre"]) for y in (anio, anio + 1) for x in lista(y) if x["cierre"]], url), encoding="utf-8")
        def tabla(y):
            fs = []
            for x in lista(y):
                if x["cierre"] and x["cierre"] != x["f"]:
                    est = f'Closed {esc(corta(x["cierre"]))}<small>{esc(x["nota"])}</small>'
                elif x["cierre"]:
                    est = "Closed"
                else:
                    est = f'<span class="no">{esc(x["nota"][0].upper() + x["nota"][1:])}</span>'
                fs.append(f'<tr{" class=\"pasado\"" if (x["cierre"] or x["f"]) < hoy else ""}><td>{esc(x["n"])}{" <small>" + esc(e["nombre"]) + " only</small>" if x["propio"] else ""}</td>'
                          f'<td>{esc(corta(x["f"]) + (", " + str(x["f"].year) if x["f"].year != y else ""))}</td><td>{est}</td></tr>')
            return (f'<section class="ca-anio"><h2>{e["nombre"]} state holidays {y}</h2><table class="ca-t est-t"><thead><tr><th>Holiday</th><th>Date</th>'
                    f'<th>State offices</th></tr></thead><tbody>{"".join(fs)}</tbody></table></section>')
        tablas = tabla(anio)
        marcas = [{"fecha": x["cierre"], "nombre": x["n"], "real": x["f"]} for x in cierres if x["cierre"].year == anio]
        movidos = any(m_["real"] != m_["fecha"] for m_ in marcas)
        fig, head_img, obj_img = IMP.hoja(
            dir_e, url, f"{e['slug']}-state-holidays-{anio}-calendar", familia="us", anio=anio, etiqueta="State holidays", lugar=e["nombre"],
            marcas=marcas, cifra=len(marcas), cifra_txt="days off", fuente=f"Days state offices close. Based on {e['ley']}.",
            notas="Ringed dates: the holiday itself, when the day off moves to another day." if movidos else None,
            alt=f"{e['nombre']} state holidays {anio} calendar to print, with the {len(marcas)} days state offices close marked",
            titulo_fig=f"Printable {e['nombre']} state holidays {anio} calendar")
        tablas += fig
        reglas_html = (f'<section><h2>Weekend rule in {e["nombre"]}</h2><p>{esc(e["regla_txt"])}</p>'
                       + (f'<p style="margin-top:10px">{esc(e["nota_fiscal"])}</p>' if e.get("nota_fiscal") else "")
                       + f'<p style="margin-top:10px">Private employers set their own days off. Banks and the mail follow the <a href="{u["en_root"]}/us-federal-holidays/">federal calendar</a>.</p></section>')
        faq = [(f"How many state holidays does {e['nombre']} have in {anio}?",
                f"State offices close on {len(cierres)} days in {anio}: " + "; ".join(f"{x['n']} ({corta(x['cierre'])})" for x in cierres) + ".")] + [tuple(x) for x in cont["faq"]]
        fuentes = "".join(f'<li><a href="{f_[1]}" rel="nofollow noopener">{esc(f_[0])}</a></li>' for f_ in con_fuentes(e, cont)["fuentes"])
        main_html = (hero + f'<div class="papel"><div class="w cuerpo"><div>{tablas}</div>'
                     f'<div>{secciones_html(cont, u["en_root"])}{vecinos_html(e, anio, por_abrev, dias_cierre, base, corta)}{reglas_html}{faq_html(faq)}'
                     f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>Based on {esc(e["ley"])}. Checked on {larga(date.fromisoformat(datos["revisado"]))}. '
                     f'Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                     f'<p style="margin-top:10px"><a href="{base}/">Compare all 50 states</a> or <a href="{u["en_root"]}/long-weekends/?in=us-{e["slug"]}">plan your long weekends in {esc(e["nombre"])}</a>.</p></div></div></div></div>')
        miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("US state holidays", f"{base}/"), (e["nombre"], url)]
        desc = (f"{e['nombre']} state offices close on {len(cierres)} days in {anio}. Next: {prox['n']}, {larga(prox['cierre'])}. "
                "Full list with weekend rules and the days that differ from federal holidays.")
        if seo:
            desc = seo["desc"]
        pagina_web = con_imagen({"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": url, "inLanguage": "en-US", "dateModified": hoy.isoformat(), "description": desc}, obj_img)
        (dir_e / "index.html").write_text(pagina(ctx, TEMA_US, titulo, desc, url, {"cielo": "", "main": main_html}, miga, faq,
                                                 prox["cierre"], extra_head=CSS_CA + estilo + head_img, pagina_web=pagina_web), encoding="utf-8")
        salidas.append([url, hoy.isoformat()])
        resumen.append((e, len(cierres), propios, prox))
        cierran[e["nombre"]] = {x["cierre"] for x in cierres}
    # Índice
    filas = [fila(f"{base}/{e['slug']}/", f"{e['nombre']} state holidays {anio}", f"{n} days off" + (f", including {_y_lista(pr)}" if pr else ""),
                         dias_txt((px["cierre"] - hoy).days)) for e, n, pr, px in resumen]
    titulo = f"US State Holidays {anio}: When State Offices Close, State by State"
    h1 = f"US state holidays {anio}"
    respuesta = ("Each state sets its own holidays for state employees. Some add days the federal government does not have, some skip federal ones, "
                 "and each state has its own rule for holidays that fall on a weekend.")
    main_html = (f'<section class="w heroe"><div class="heroe-t"><h1>{esc(h1)}</h1><p class="detalle respuesta">{esc(respuesta)}</p></div></section>'
                 f'<div class="papel"><div class="w cuerpo"><div><section><h2>Choose a state</h2>{lista_html(filas)}</section></div>'
                 f'<div><section><h2>How these lists are made</h2><p>Each state is checked against its own law or the official schedule its government publishes. When a state has not published its 2027 schedule yet, the page says so and follows the law. '
                 f'For federal holidays, see <a href="{u["en_root"]}/us-federal-holidays/">US federal holidays</a>.</p></section></div></div></div>')
    main_html = main_html[:-len("</div>")] + _estados_comparados_html(anio, resumen, cierran, u) + "</div>"
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("US state holidays", f"{base}/")]
    desc = (f"State holidays {anio} for state employees in all {len(resumen)} states: days state offices close, weekend rules and the days that differ from the federal calendar."
            if len(resumen) > 12 else
            f"State holidays {anio} for state employees in " + _y_lista([e["nombre"] for e, *_ in resumen]) + ", with weekend rules and days that differ from the federal calendar.")
    (salida / "index.html").write_text(pagina(ctx, TEMA_US, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, [], None,
                                              extra_head=CSS_CA + estilo), encoding="utf-8")
    salidas.append([f"{base}/", hoy.isoformat()])
    print(f"Estados de EE. UU.: {len(resumen)} estados + índice en us-state-holidays")
    return salidas


# ---------- Calculadora de días (#28): una sola página, sin páginas por fecha ----------
# Diseño: la hoja de taco de la marca es la pieza central. Se toca la hoja (o la fecha subrayada) para elegir otra fecha.
TEMA_CALC = {"fondo": "#E2E8EF", "texto": "#13203A", "suave": "#4E5B70", "acento": "#C8372D", "suelo": "#CED7E2", "fuente": "serif"}

CSS_CALC = ('<style>'
            # Cabecera: número y frase a la izquierda, hoja de taco a la derecha
            '.ch{display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:24px 64px;align-items:center;padding-top:34px;padding-bottom:56px}'
            '.ch h1{margin:0 0 6px;font:500 clamp(16px,1.6vw,18px)/1.3 "Fira Sans",system-ui,sans-serif;color:var(--suave)}'
            '.ch-n{margin:0;font:400 clamp(96px,15vw,200px)/.9 var(--serif);letter-spacing:-.035em;color:var(--acento)}'
            '.ch-q{margin:6px 0 0;font:400 clamp(24px,3.2vw,38px)/1.25 var(--serif);color:var(--texto)}'
            '.ch-d{position:relative;display:inline-block;max-width:100%;cursor:pointer;border-bottom:3px dashed var(--acento);padding-bottom:1px}'
            '.ch-d:hover{color:var(--acento)}.ch-d:focus-within{outline:3px solid var(--acento);outline-offset:4px}'
            '.ch-d input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;border:0;padding:0;margin:0}'
            '.ch-p{margin:18px 0 0;max-width:46ch;font-size:17px;line-height:1.6;color:var(--suave)}.ch-p b{color:var(--texto);font-weight:600}'
            '.ch-a{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 18px;margin:22px 0 0;font-size:15px;color:var(--suave)}'
            '.ch-a button{font:inherit;font-weight:600;color:var(--texto);background:none;border:0;padding:4px 0;cursor:pointer;'
            'text-decoration:underline;text-decoration-color:var(--acento);text-decoration-thickness:2px;text-underline-offset:5px}'
            '.ch-a button:hover{color:var(--acento)}'
            # La hoja de taco grande
            '.ct{all:unset;box-sizing:border-box;display:block;width:260px;cursor:pointer;transform:rotate(2.4deg);transition:transform .25s;'
            'filter:drop-shadow(0 18px 22px rgba(19,32,58,.28))}'
            '.ct:hover{transform:rotate(.6deg) translateY(-3px)}.ct:focus-visible{outline:3px solid var(--acento);outline-offset:8px}'
            '.ct>span{display:block;background:#fff;color:#13203A;text-align:center;border-radius:3px;overflow:hidden;position:relative}'
            '.ct>span::before,.ct>span::after{content:"";position:absolute;top:10px;width:14px;height:14px;border-radius:50%;background:#7D8798;'
            'box-shadow:inset 0 2px 2px rgba(0,0,0,.45)}.ct>span::before{left:30%}.ct>span::after{right:30%}'
            '.ct i,.ct b,.ct em,.ct small{display:block;font-style:normal}'
            '.ct i{background:#C8372D;color:#fff;font:600 15px/1 "Fira Sans",sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:34px 8px 12px}'
            '.ct b{font:400 132px/1 var(--serif);font-weight:400;padding:16px 0 0;letter-spacing:-.03em}'
            '.ct em{font:600 17px/1.3 "Fira Sans",sans-serif;color:#C8372D;padding:4px 0 0}'
            '.ct small{font:400 18px/1.3 var(--serif);padding:10px 16px 18px;min-height:1.3em}'
            '.ct small+span{display:block;height:54px;border-top:1px dashed #C9D0DD;background:repeating-linear-gradient(#fff 0 26px,#EEF1F6 26px 27px)}'
            # Herramientas
            '.cx{display:grid;grid-template-columns:1fr 1fr;padding-top:52px;padding-bottom:20px}'
            '.cx>section{padding:0 44px 8px 0}.cx>section+section{padding:0 0 8px 44px;border-left:2px dashed #C9D0DD}'
            '.cx h2{margin-bottom:8px}.cx section>p{margin:0;color:var(--gris,#566277);max-width:48ch}'
            '.cf{display:flex;flex-wrap:wrap;align-items:flex-end;gap:14px 26px;margin:22px 0 0}'
            '.cf label{display:flex;flex-direction:column;gap:2px;font-size:13px;font-weight:600;color:var(--gris,#566277)}'
            '.cf input[type=date],.cf input[type=number]{font:400 22px/1.3 var(--serif);color:#13203A;background:transparent;border:0;border-bottom:2px solid #13203A;'
            'border-radius:0;padding:4px 0;min-height:44px}'
            '.cf input[type=number]{width:110px}'
            '.cf input:focus-visible{outline:none;border-bottom-color:#C8372D;box-shadow:0 2px 0 #C8372D}'
            '.cf .k{flex-direction:row;align-items:center;gap:8px;font-size:15px;font-weight:400;color:#13203A;min-height:44px}'
            '.cf .k input{width:19px;height:19px;accent-color:#C8372D;margin:0}'
            '.co{margin:22px 0 0;font:400 clamp(22px,2.4vw,28px)/1.3 var(--serif);color:#13203A;min-height:1.3em}'
            '.co b{color:#C8372D;font-weight:400}.co small{display:block;margin-top:6px;font:400 15px/1.5 "Fira Sans",sans-serif;color:var(--gris,#566277)}'
            # Botones de días desde hoy: hojitas de taco
            '.cq{display:flex;flex-wrap:wrap;gap:10px;margin:22px 0 0;padding:0;list-style:none}'
            '.cq button{all:unset;box-sizing:border-box;width:62px;cursor:pointer;background:#fff;text-align:center;border-radius:2px;'
            'box-shadow:0 0 0 1px #D3DBE8,0 6px 10px -8px rgba(19,32,58,.5)}'
            '.cq button span{display:block;background:#C8372D;color:#fff;font:600 10px/1 "Fira Sans",sans-serif;letter-spacing:.1em;text-transform:uppercase;padding:6px 0 5px}'
            '.cq button b{display:block;font:400 24px/1 var(--serif);color:#13203A;padding:7px 0 8px}'
            '.cq button:hover,.cq button[aria-pressed=true]{transform:translateY(-2px)}.cq button[aria-pressed=true]{box-shadow:0 0 0 2px #C8372D}'
            '.cq button:focus-visible{outline:3px solid #C8372D;outline-offset:3px}'
            '.cv{padding-top:40px;padding-bottom:8px}.cv h2{margin-bottom:6px}.cv section>p{margin:0 0 22px;color:var(--gris,#566277)}'
            '.cv .tacos{grid-template-columns:repeat(auto-fill,minmax(132px,1fr))}'
            '.cq+.co{margin-top:26px}'
            '@media (max-width:860px){.ch{grid-template-columns:1fr;padding-bottom:40px;position:relative}'
            '.ch-q{padding-right:128px;font-size:24px}.ch-n{font-size:clamp(76px,24vw,112px);padding-right:136px}.ch-n.largo{font-size:clamp(52px,14vw,76px)}'
            '.ct{position:absolute;top:30px;right:clamp(20px,5vw,48px);width:122px}'
            '.ct b{font-size:56px;padding-top:8px}.ct i{font-size:10px;padding:22px 4px 8px}.ct em{font-size:12px}'
            '.ct small{font-size:13px;padding:4px 8px 10px}.ct small+span{height:20px}'
            '.ct>span::before,.ct>span::after{top:7px;width:9px;height:9px}'
            '.cx{grid-template-columns:1fr;padding-top:40px}.cx>section{padding:0 0 36px}.cx>section+section{padding:32px 0 8px;border-left:0;border-top:2px dashed #C9D0DD}}'
            '@media (prefers-reduced-motion:reduce){.ct,.ct:hover{transition:none;transform:rotate(2.4deg)}}'
            '</style>')

# Todo se calcula en el navegador con la fecha del aparato. Las fechas se manejan en UTC para que el cambio de hora no reste ni sume un día.
CALC_JS = r"""<script>(function(){
var MS=864e5,LOC='en-US',FEST=%FEST%;
function hoyU(){var a=new Date();return Date.UTC(a.getFullYear(),a.getMonth(),a.getDate())}
function iso(t){return new Date(t).toISOString().slice(0,10)}
function leer(v){if(!/^\d{4}-\d{2}-\d{2}$/.test(v||''))return null;var p=v.split('-');var t=Date.UTC(+p[0],+p[1]-1,+p[2]);return isNaN(t)?null:t}
function fmt(t,o){o.timeZone='UTC';return new Intl.DateTimeFormat(LOC,o).format(new Date(t))}
function larga(t){return fmt(t,{weekday:'long',month:'long',day:'numeric',year:'numeric'})}
function n(x,u){x=Math.abs(x);return x.toLocaleString(LOC)+' '+u+(x===1?'':'s')}
function wd(y,m,dow,k){if(k>0){var d=new Date(Date.UTC(y,m,1));d.setUTCDate(1+(dow-d.getUTCDay()+7)%7+7*(k-1));return d.getTime()}
 var u=new Date(Date.UTC(y,m+1,0));u.setUTCDate(u.getUTCDate()-((u.getUTCDay()-dow+7)%7));return u.getTime()}
var FED={};
function obs(t){var d=new Date(t).getUTCDay();return d===6?t-MS:d===0?t+MS:t}
function fedAnio(y){if(FED[y])return FED[y];var s={},fijas=[Date.UTC(y,0,1),Date.UTC(y,6,4),Date.UTC(y,10,11),Date.UTC(y,11,25)];if(y>=2021)fijas.push(Date.UTC(y,5,19));
 fijas.forEach(function(t){s[obs(t)]=1});[wd(y,0,1,3),wd(y,1,1,3),wd(y,4,1,-1),wd(y,8,1,1),wd(y,9,1,2),wd(y,10,4,4)].forEach(function(t){s[t]=1});return FED[y]=s}
function esFed(t){var y=new Date(t).getUTCFullYear();return !!(fedAnio(y)[t]||fedAnio(y+1)[t])}
function habiles(a,b){var w=0,h=0;if(b-a>MS*366*300)return null;for(var t=a;t<b;t+=MS){var d=new Date(t).getUTCDay();if(d&&d<6){w++;if(!esFed(t))h++}}return [w,h]}
function meses(a,b){var x=new Date(a),y=new Date(b),m=(y.getUTCFullYear()-x.getUTCFullYear())*12+y.getUTCMonth()-x.getUTCMonth();
 function mas(k){var d=new Date(a);var dia=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+k);var fin=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate();d.setUTCDate(Math.min(dia,fin));return d.getTime()}
 while(m>0&&mas(m)>b)m--;return [m,Math.round((b-mas(m))/MS)]}
function sem(d){var w=Math.floor(d/7),r=d%7;return w?n(w,'week')+(r?' and '+n(r,'day'):''):n(r,'day')}
function mes(d,a,b){var m=meses(a,b);return m[0]?n(m[0],'month')+(m[1]?' and '+n(m[1],'day'):''):''}
function $(id){return document.getElementById(id)}
/* 1. Days until: número, frase y hoja de taco */
var dU=$('u-fecha');
function hasta(){var hoy=hoyU(),t=leer(dU.value);if(t===null)return;
 var d=Math.round((t-hoy)/MS),ad=Math.abs(d),a=Math.min(hoy,t),b=Math.max(hoy,t),h=habiles(a+MS,b+MS),m=mes(ad,a,b);
 $('u-num').textContent=d===0?'0':ad.toLocaleString(LOC);$('u-num').classList.toggle('largo',ad>9999);
 $('u-pre').textContent=d===0?'days. It’s today:':(ad===1?'day ':'days ')+(d<0?'since':'until');
 var p=d===0?'':'That is <b>'+sem(ad)+'</b>'+(m&&ad>=28?', or <b>'+m+'</b>':'')+'. ';
 if(h&&d!==0)p+='<b>'+h[0].toLocaleString(LOC)+'</b> '+(h[0]===1?'weekday':'weekdays')+(h[1]!==h[0]?', <b>'+h[1].toLocaleString(LOC)+'</b> once US federal holidays are taken off':'')+'.';
 $('u-p').innerHTML=p;
 $('t-m').textContent=fmt(t,{month:'long',year:'numeric'});$('t-d').textContent=new Date(t).getUTCDate();$('t-s').textContent=fmt(t,{weekday:'long'});
 $('t-f').textContent=FEST[iso(t)]||(d===0?'Today':'Your date');
 $('u-larga').textContent=larga(t);
 try{history.replaceState(null,'','?date='+iso(t)+location.hash)}catch(e){}}
/* 2. Between two dates */
function entre(){var a=leer($('b-ini').value),b=leer($('b-fin').value),o=$('b-out');if(a===null||b===null){o.textContent='';return}
 var x=Math.min(a,b),y=Math.max(a,b),inc=$('b-inc').checked,yy=inc?y+MS:y,d=Math.round((yy-x)/MS),m=mes(d,x,yy),h=habiles(x,yy);
 o.innerHTML='<b>'+n(d,'day')+'</b>'+(inc?', counting both dates':'')+'<small>'+sem(d)+(m&&d>=28?', or '+m:'')+'. '+
 (h?h[0].toLocaleString(LOC)+' weekdays, '+h[1].toLocaleString(LOC)+' of them not US federal holidays.':'')+'</small>'}
/* 3. Add or subtract */
function sumar(){var a=leer($('s-ini').value),k=parseInt($('s-n').value,10),o=$('s-out'),hab=$('s-hab').checked;if(a===null||isNaN(k)||Math.abs(k)>365000){o.textContent='';return}
 var t=a,paso=k<0?-MS:MS,q=Math.abs(k);if(hab){if(q>50000){o.textContent='';return}while(q>0){t+=paso;var dd=new Date(t).getUTCDay();if(dd&&dd<6&&!esFed(t))q--}}else t=a+k*MS;
 o.innerHTML='<b>'+larga(t)+'</b><small>'+n(k,hab?'business day':'day')+(k<0?' before ':' after ')+larga(a)+'.</small>'}
function ini(){var q=(location.search.match(/[?&]date=(\d{4}-\d{2}-\d{2})/)||[])[1],h=hoyU();
 if(q&&leer(q)!==null)dU.value=q;$('b-ini').value=$('b-ini').value||iso(h);$('s-ini').value=$('s-ini').value||iso(h);
 ['input','change'].forEach(function(ev){dU.addEventListener(ev,hasta);
  ['b-ini','b-fin','b-inc'].forEach(function(i){$(i).addEventListener(ev,entre)});
  ['s-ini','s-n','s-hab'].forEach(function(i){$(i).addEventListener(ev,function(){document.querySelectorAll('.cq button').forEach(function(x){x.setAttribute('aria-pressed','false')});sumar()})})});
 function abre(e){if(e)e.preventDefault();try{dU.showPicker()}catch(x){dU.focus()}}
 $('u-taco').addEventListener('click',abre);dU.addEventListener('click',abre);
 document.querySelectorAll('.ch-a button').forEach(function(b){b.addEventListener('click',function(){dU.value=b.getAttribute('data-f');hasta()})});
 document.querySelectorAll('.cq button').forEach(function(b){b.addEventListener('click',function(){$('s-ini').value=iso(hoyU());$('s-n').value=b.getAttribute('data-n');$('s-hab').checked=false;
  document.querySelectorAll('.cq button').forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});sumar()})});
 document.querySelectorAll('form').forEach(function(f){f.addEventListener('submit',function(e){e.preventDefault()})});
 hasta();entre();sumar()}
ini()})();</script>"""


def generar_calculadora(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/days-until-calculator"
    salida = raiz_en / "days-until-calculator"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    datos = json.loads((L["datos"] / "eventos.json").read_text(encoding="utf-8"))
    eventos = datos["eventos"] if isinstance(datos, dict) else datos
    proximas = []
    for ev in eventos:
        regla = ev["reglas"].get("us") or ev["reglas"].get("todos")
        if not regla:
            continue
        f = proxima(regla, hoy)
        if f < hoy:
            continue
        nombre = ev["corto"] + (" (US)" if len(ev["reglas"]) > 1 and "us" in ev["reglas"] else "")
        proximas.append({"fecha": f, "corto": nombre, "url": f"{u['en_base']}/{ev['slug']}/", "dias": (f - hoy).days})
    proximas.sort(key=lambda x: x["fecha"])
    # Por defecto cuenta hasta el próximo 1 de enero: es la fecha que más se busca en diciembre y sirve el resto del año.
    destino = date(hoy.year + 1, 1, 1)
    d0 = (destino - hoy).days
    fest = {}
    for it in proximas:
        fest.setdefault(it["fecha"].isoformat(), it["corto"].replace(" (US)", ""))
    fest.setdefault(destino.isoformat(), "New Year's Day")
    M, D = L["meses"], L["dias"]
    corta = lambda d: f"{M[d.month - 1]} {d.day}, {d.year}"
    titulo = "Days Until Calculator: Days, Weeks and Business Days to Any Date"
    atajos = "".join(f'<button type="button" data-f="{it["fecha"].isoformat()}">{esc(it["corto"].replace(" (US)", ""))}</button>'
                     for it in proximas[:5])
    sem, r = divmod(d0, 7)
    hero = (f'<section class="w ch"><div>'
            f'<h1>Days until calculator</h1>'
            f'<p class="ch-n" id="u-num" aria-live="polite">{d0}</p>'
            f'<form class="ch-q" action="#"><span id="u-pre">days until</span> '
            f'<label class="ch-d" for="u-fecha"><span id="u-larga">{esc(larga(destino))}</span>'
            f'<input id="u-fecha" type="date" aria-label="Pick a date" value="{destino.isoformat()}" min="1600-01-01" max="9999-12-31"></label></form>'
            f'<p class="ch-p" id="u-p">That is <b>{sem} weeks{f" and {r} days" if r else ""}</b>.</p>'
            f'<p class="ch-a">Count to {atajos}</p></div>'
            f'<button class="ct" type="button" id="u-taco" aria-label="Pick another date"><span>'
            f'<i id="t-m">{M[destino.month - 1]} {destino.year}</i><b id="t-d">{destino.day}</b><em id="t-s">{D[destino.weekday()]}</em>'
            f'<small id="t-f">New Year\'s Day</small><span></span></span></button></section>')
    botones = "".join(f'<li><button type="button" data-n="{k}" aria-pressed="false" aria-label="{k} days from today"><span>+ days</span><b>{k}</b></button></li>'
                      for k in (30, 60, 90, 100, 180, 365))
    herramientas = ('<div class="w cx">'
                    '<section id="between"><h2>Days between two dates</h2>'
                    '<p>The end date is left out, the way you count nights at a hotel. Tick the box to count it too.</p>'
                    '<form class="cf" action="#"><label for="b-ini">From<input id="b-ini" type="date"></label>'
                    f'<label for="b-fin">To<input id="b-fin" type="date" value="{date(hoy.year + 1, 12, 25).isoformat()}"></label>'
                    '<label class="k" for="b-inc"><input id="b-inc" type="checkbox">Count the end date</label></form>'
                    '<p class="co" id="b-out" aria-live="polite"></p></section>'
                    '<section id="add"><h2>Add or subtract days</h2>'
                    '<p>The date a number of days after or before another one. Type a minus sign to go back.</p>'
                    '<form class="cf" action="#"><label for="s-ini">Start<input id="s-ini" type="date"></label>'
                    '<label for="s-n">Days<input id="s-n" type="number" inputmode="numeric" value="90" min="-365000" max="365000"></label>'
                    '<label class="k" for="s-hab"><input id="s-hab" type="checkbox">Business days only</label></form>'
                    f'<ul class="cq" aria-label="Days from today">{botones}</ul>'
                    '<p class="co" id="s-out" aria-live="polite"></p></section></div>')
    vacaciones = ('<div class="w cv"><section><h2>Coming up</h2><p>Each holiday opens its own countdown, with the dates for the next few years.</p>'
                  + tacos_html(proximas, 12) + '</section></div>')
    faq = [("How are the days counted?",
            "From today's date on your device to the date you pick. Today does not count and the end date does, so from Monday to Friday is 4 days. "
            "In the two-date calculator you can tick the box to count both dates, which adds one day."),
           ("What counts as a business day?",
            "Monday to Friday. The business-day figure also leaves out the 11 US federal holidays on the day they are observed: when one falls on a Saturday the day off is Friday, "
            "and when it falls on a Sunday the day off is Monday. State holidays, bank holidays outside the US and company days off are not taken out."),
           ("Do leap years and time changes affect the count?",
            "Leap years are counted: February 29 is a day like any other. The clock change in March and November does not move the count, because the calculator works with whole dates, not hours."),
           ("Can I share a countdown?",
            "Yes. When you pick a date at the top, the page address changes to include it (for example ?date=" + f"{hoy.year + 1}-07-04). "
            "Anyone who opens that link sees the count to the same date from their own today."),
           (f"How many days until New Year {hoy.year + 1}?",
            f"{d0} days from {corta(hoy)}. The number at the top of the page updates every day.")]
    fuentes = (f'<div class="fuentes"><h2>How it works</h2><p>Everything is calculated in your browser; the dates you type are not sent anywhere. '
               f'US federal holidays follow 5 U.S.C. 6103 and the OPM rule for weekends. '
               f'See them all on <a href="{u["en_root"]}/us-federal-holidays/">US federal holidays</a>.</p>'
               f'<p style="margin-top:10px">Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p></div>')
    js = CALC_JS.replace("%FEST%", json.dumps(fest, ensure_ascii=False))
    main_html = (hero + f'<div class="papel">{herramientas}{vacaciones}<div class="w cuerpo"><div>{faq_html(faq)}</div><div>{fuentes}</div></div></div>' + js)
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Days until calculator", f"{base}/")]
    desc = ("Count down to any date in days, weeks and business days, find the days between two dates, or add 30, 60 or 90 days. "
            "Free, no sign-up.")
    pagina_web = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Days until calculator", "url": f"{base}/",
                  "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any", "inLanguage": "en-US",
                  "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_CALC, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              None, extra_head=CSS_CALC + '<style>.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}</style>',
                                              pagina_web=pagina_web), encoding="utf-8")
    print("Calculadora de días: 1 página en days-until-calculator")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- ¿Hoy es festivo? (#41): una sola página que responde en vivo según la fecha del visitante ----------
TEMA_HOY = {"fondo": "#EDF0EA", "texto": "#17211B", "suave": "#4C5A50", "acento": "#B83A2E", "suelo": "#D5DECF", "fuente": "serif"}

CSS_HOY = ('<style>'
           '.hh{display:grid;grid-template-columns:minmax(0,1fr) 250px;gap:20px 64px;align-items:center;padding-top:34px;padding-bottom:52px}'
           '.hh h1{margin:0 0 4px;font:500 clamp(16px,1.6vw,18px)/1.3 "Fira Sans",system-ui,sans-serif;color:var(--suave)}'
           '.hh-r{margin:0;font:400 clamp(110px,17vw,220px)/.86 var(--serif);letter-spacing:-.04em;color:var(--texto)}'
           '.hh-r.si{color:var(--acento)}'
           '.hh-q{margin:12px 0 0;font:400 clamp(22px,2.9vw,34px)/1.3 var(--serif);max-width:24ch}'
           '.hh-l{position:relative;display:inline-block;max-width:100%;cursor:pointer;border-bottom:3px dashed var(--acento);padding:0 30px 2px 2px;background-image:linear-gradient(45deg,transparent 50%,currentColor 50%),linear-gradient(135deg,currentColor 50%,transparent 50%);background-position:calc(100% - 14px) 58%,calc(100% - 7px) 58%;background-size:7px 7px;background-repeat:no-repeat}'
           '.hh-l:hover{color:var(--acento)}.hh-l:focus-within{outline:3px solid var(--acento);outline-offset:4px}'
           '.hh-l select{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;font:400 16px/1.4 "Fira Sans",system-ui,sans-serif;color:#17211B;border:0;margin:0}'
           '.hh-p{margin:18px 0 0;max-width:50ch;font-size:17px;line-height:1.6;color:var(--suave)}.hh-p b{color:var(--texto);font-weight:600}'
           '.hh-o{margin:14px 0 0;font-size:15px;color:var(--suave);max-width:60ch}.hh-o b{color:var(--texto)}'
           '.ct{display:block;width:250px;transform:rotate(-2deg);filter:drop-shadow(0 18px 22px rgba(23,33,27,.26))}'
           '.ct>span{display:block;background:#fff;color:#17211B;text-align:center;border-radius:3px;overflow:hidden;position:relative}'
           '.ct>span::before,.ct>span::after{content:"";position:absolute;top:10px;width:14px;height:14px;border-radius:50%;background:#7D8798;box-shadow:inset 0 2px 2px rgba(0,0,0,.45)}'
           '.ct>span::before{left:30%}.ct>span::after{right:30%}'
           '.ct i,.ct b,.ct em,.ct small{display:block;font-style:normal}'
           '.ct i{background:#B83A2E;color:#fff;font:600 15px/1 "Fira Sans",sans-serif;letter-spacing:.12em;text-transform:uppercase;padding:34px 8px 12px}'
           '.ct b{font:400 128px/1 var(--serif);padding:16px 0 0;letter-spacing:-.03em}'
           '.ct em{font:600 17px/1.3 "Fira Sans",sans-serif;color:#B83A2E;padding:4px 0 0}'
           '.ct small{font:400 18px/1.3 var(--serif);padding:10px 16px 18px;min-height:2.6em}'
           '.hx{padding-top:48px;padding-bottom:8px}.hx h2{margin-bottom:8px}.hx>section>p{margin:0 0 18px;color:var(--gris,#566277);max-width:60ch}'
           '.ht{width:100%;border-collapse:collapse;font-size:15.5px}.ht th{text-align:left;font-weight:600;font-size:13px;color:var(--gris,#566277);padding:0 12px 8px 0;border-bottom:2px solid #17211B}'
           '.ht td{padding:11px 12px 11px 0;border-bottom:1px solid #DCE2D8;vertical-align:top}.ht td:first-child{white-space:nowrap;font-family:var(--serif);font-size:17px}'
           '.ht small{display:block;color:var(--gris,#566277);font-size:13px}.ht a{color:inherit}'
           '@media (max-width:820px){.hh{grid-template-columns:1fr;position:relative;padding-bottom:40px}.hh-r{font-size:clamp(96px,30vw,140px);padding-right:130px}'
           '.ct{position:absolute;top:28px;right:clamp(20px,5vw,48px);width:118px}.ct b{font-size:54px;padding-top:8px}.ct i{font-size:10px;padding:22px 4px 8px}'
           '.ct em{font-size:12px}.ct small{font-size:12.5px;padding:4px 6px 10px;min-height:0}.ct>span::before,.ct>span::after{top:7px;width:9px;height:9px}'
           '.ht td:first-child{white-space:normal}.ct small{display:none}}'
           '</style>')

HOY_JS = r"""<script>(function(){
var D=%DATOS%,LOC='en-US',G={us:'United States',ca:'Canada',uk:'United Kingdom'};
function hoyISO(){var a=new Date();return a.getFullYear()+'-'+String(a.getMonth()+1).padStart(2,'0')+'-'+String(a.getDate()).padStart(2,'0')}
function f(iso,o){var p=iso.split('-');o.timeZone='UTC';return new Intl.DateTimeFormat(LOC,o).format(new Date(Date.UTC(+p[0],+p[1]-1,+p[2])))}
function larga(iso){return f(iso,{weekday:'long',month:'long',day:'numeric'})}
function dif(a,b){var x=a.split('-'),y=b.split('-');return Math.round((Date.UTC(+y[0],+y[1]-1,+y[2])-Date.UTC(+x[0],+x[1]-1,+x[2]))/864e5)}
function $(i){return document.getElementById(i)}
var sel=$('h-lugar');
function porZona(){var z='';try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
 var m={'Europe/London':'uk-england-and-wales','Europe/Belfast':'uk-northern-ireland','America/Toronto':'ca-ontario','America/Vancouver':'ca-british-columbia',
 'America/Edmonton':'ca-alberta','America/Regina':'ca-saskatchewan','America/Winnipeg':'ca-manitoba','America/Halifax':'ca-nova-scotia','America/Moncton':'ca-new-brunswick',
 'America/St_Johns':'ca-newfoundland-and-labrador','America/Whitehorse':'ca-yukon','America/Yellowknife':'ca-northwest-territories','America/Iqaluit':'ca-nunavut'};return m[z]||'us'}
function pinta(){var k=sel.value,J=D[k],h=hoyISO(),x=J.d[h],dw=new Date().getDay(),finde=(dw===0||dw===6);
 var r=$('h-r');r.textContent=x?'Yes.':'No.';r.className='hh-r'+(x?' si':'');
 var p;
 if(x){p='<b>'+larga(h)+'</b> is <b>'+x[0]+'</b>'+(x[1]?' ('+x[1]+')':'')+'. '+J.si+'.'+(k==='us'?(D['us-banks'].d[h]?' Banks are closed too.':' Banks that follow the Federal Reserve schedule are open.'):'')}
 else{p='<b>'+larga(h)+'</b> is not a holiday '+J.en+'.'+(finde?' It is a '+f(h,{weekday:'long'})+', so many offices are closed anyway.':' '+J.no+'.')}
 var prox=Object.keys(J.d).filter(function(i){return i>h}).sort()[0];
 if(prox){var n=dif(h,prox);p+=' Next: <b>'+J.d[prox][0]+'</b>, '+larga(prox)+(n===1?', tomorrow.':', in '+n+' days.')}
 $('h-p').innerHTML=p;
 var otros=[];for(var q in D){if(q!==k&&D[q].d[h])otros.push(D[q].c+' ('+D[q].d[h][0]+')')}
 $('h-o').innerHTML=otros.length?'<b>Holiday today elsewhere:</b> '+otros.slice(0,8).join('; ')+(otros.length>8?' and '+(otros.length-8)+' more':'')+'.':'No holiday today in any US state, Canadian province or UK nation.';
 $('t-m').textContent=f(h,{month:'long',year:'numeric'});$('t-d').textContent=+h.split('-')[2];$('t-s').textContent=f(h,{weekday:'long'});$('t-f').textContent=x?x[0]:'Regular day';
 $('h-ln').textContent=sel.options[sel.selectedIndex].text; $('h-link').href=J.u;$('h-link').textContent='All '+J.c+' holidays';
 try{localStorage.setItem('hoy-lugar',k)}catch(e){}
 try{history.replaceState(null,'','?in='+k+location.hash)}catch(e){}}
var q=(location.search.match(/[?&]in=([a-z-]+)/)||[])[1],g='';try{g=localStorage.getItem('hoy-lugar')||''}catch(e){}
sel.value=(q&&D[q])?q:((g&&D[g])?g:porZona());if(!sel.value)sel.value='us';
sel.addEventListener('change',pinta);pinta()})();</script>"""


# Días sueltos en que el Presidente cierra las oficinas federales por orden ejecutiva. No son uno de los 11 festivos de la ley:
# bancos, bolsa y correo siguen su propio calendario. Se añaden a mano al publicarse en el Federal Register (suele ser en diciembre).
FED_ORDEN = {"2026-12-24": ("Christmas Eve", "https://www.federalregister.gov/documents/2026/12/17/2026-25792/providing-for-the-closing-of-executive-departments-and-agencies-of-the-federal-government-on")}
FED_ORDEN_NOTA = "closed by executive order; it is not one of the 11 federal holidays"


def _hoy_datos(u, hoy):
    """Días de cierre por lugar, desde ayer hasta dentro de unos 400 días. {clave: {c, en, si, no, u, g, d: {iso: [nombre, nota]}}}"""
    desde, hasta = hoy - timedelta(days=1), hoy + timedelta(days=400)
    anios = range(hoy.year - 1, hoy.year + 3)
    out = {}

    def pon(clave, f, nombre, nota=""):
        nombre = nombre.replace("’", "'")
        if desde <= f <= hasta:
            dd = out[clave]["d"]
            if f.isoformat() in dd:
                dd[f.isoformat()][0] += " and " + nombre
            else:
                dd[f.isoformat()] = [nombre, nota]

    # EE. UU.: federal (5 U.S.C. 6103 y regla de fin de semana) y bancos (Reserva Federal, K.8)
    out["us"] = {"c": "US federal", "en": "in the United States", "g": "us", "u": f"{u['en_root']}/us-federal-holidays/",
                 "si": "Federal government offices are closed", "no": "Federal offices and banks keep normal hours", "d": {}}
    out["us-banks"] = {"c": "US bank", "en": "for US banks", "g": "us", "u": f"{u['en_root']}/us-federal-holidays/",
                       "si": "Banks that follow the Federal Reserve schedule are closed", "no": "Banks that follow the Federal Reserve schedule are open", "d": {}}
    for y in anios:
        for _, legal, comun, regla, _s in US_FEDERALES:
            f = fecha_de(regla, y)
            fo = _us_observado(f)
            pon("us", fo, comun, "" if fo == f else "observed")
            if f.weekday() == 6:
                pon("us-banks", f + timedelta(days=1), comun, "observed")
            elif f.weekday() < 5:
                pon("us-banks", f, comun)
    for iso, (nombre, _url) in FED_ORDEN.items():
        pon("us", date.fromisoformat(iso), nombre, FED_ORDEN_NOTA)
    # Estados: días en que cierran las oficinas estatales
    est = json.loads((L["datos"] / "estados-us.json").read_text(encoding="utf-8"))
    for e in est["estados"]:
        k = f"us-{e['slug']}"
        out[k] = {"c": e["nombre"], "en": f"for {e['nombre']} state offices", "g": "us", "u": f"{u['en_root']}/us-state-holidays/{e['slug']}/",
                  "si": f"{e['nombre']} state offices are closed", "no": f"{e['nombre']} state offices are open", "d": {}}
        for y in anios:
            if "lista" in e:
                for r in e["lista"].get(str(y), []):
                    if r["c"]:
                        pon(k, date.fromisoformat(r["c"]), r["n"], "" if r["c"] == r["f"] else "observed")
            else:
                for hd in e["festivos"]:
                    if hd.get("estado", "cierre") != "cierre":
                        continue
                    fe = fecha_de(hd["r"], y)
                    c, _n = _estado_dia(fe, e["fin_de_semana"], hd.get("sab_viernes"))
                    if c:
                        pon(k, c, hd["n"], "" if c == fe else "observed")
    # Canadá: fecha legal de cada festivo; Quebec da Viernes Santo o Lunes de Pascua a elección del empleador
    ca = json.loads((L["datos"] / "canada.json").read_text(encoding="utf-8"))
    for j in ca["jurisdicciones"]:
        k = f"ca-{j['slug']}"
        es_fed = j["slug"] == "federal"
        nom = "Canada federal" if es_fed else j["nombre"]
        out[k] = {"c": nom, "en": "for federally regulated workplaces in Canada" if es_fed else f"in {j['nombre']}", "g": "ca",
                  "u": f"{u['en_root']}/statutory-holidays/{j['slug']}/",
                  "si": "It is a statutory holiday" + (" for federally regulated employers" if es_fed else f" in {j['nombre']}"),
                  "no": "It is a regular working day", "d": {}}
        for y in anios:
            for fid, nombre, regla, alt in _ca_lista(j, ca["festivos"]):
                pon(k, fecha_de(regla, y), nombre, "or Easter Monday, at the employer's choice" if alt else "")
                if alt:
                    pon(k, fecha_de(ca["festivos"][alt]["regla"], y), ca["festivos"][alt]["nombre"], "or Good Friday, at the employer's choice")
    # Reino Unido: lista oficial de GOV.UK (ya trae los días sustitutos)
    uk = _uk_datos()
    for n in UK_NACIONES:
        k = f"uk-{n['slug']}"
        out[k] = {"c": n["nombre"], "en": n["en"], "g": "uk", "u": f"{u['en_root']}/uk-bank-holidays/{n['slug']}/",
                  "si": "Banks and many businesses are closed", "no": "Banks and businesses keep normal hours", "d": {}}
        for e in uk[n["clave"]]["events"]:
            pon(k, date.fromisoformat(e["date"]), _uk_nombre(e))
    return out


_CUENTA_DE_FESTIVO = [("Martin Luther King", "mlk-day"), ("Washington", "presidents-day"), ("Presidents", "presidents-day"),
    ("Christmas Day", "christmas"), ("New Year's Day", "new-year"), ("Juneteenth", "juneteenth"), ("Memorial Day", "memorial-day"),
    ("Independence Day", "fourth-of-july"), ("Labor Day", "labor-day"), ("Columbus", "columbus-day"), ("Veterans", "veterans-day"),
    ("Thanksgiving", "thanksgiving"), ("Good Friday", "easter"), ("Easter", "easter"), ("Boxing Day", "christmas-holidays"),
    ("Christmas Eve", "christmas-holidays"), ("New Year's Eve", "new-year")]

def generar_hoy(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/is-today-a-holiday"
    salida = raiz_en / "is-today-a-holiday"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    datos = _hoy_datos(u, hoy)
    M, Dn = L["meses"], L["dias"]
    larga_c = lambda d: f"{Dn[d.weekday()]}, {M[d.month - 1]} {d.day}"
    us = datos["us"]
    x = us["d"].get(hoy.isoformat())
    prox_iso = min(i for i in us["d"] if i > hoy.isoformat())
    prox = date.fromisoformat(prox_iso)
    n_prox = (prox - hoy).days
    if x:
        resp_txt = f"{larga_c(hoy)} is {x[0]}{f' ({x[1]})' if x[1] == FED_ORDEN_NOTA else ''}. {us['si']}." + (" Banks are closed too." if hoy.isoformat() in datos["us-banks"]["d"] else " Banks that follow the Federal Reserve schedule are open.")
    else:
        resp_txt = f"{larga_c(hoy)} is not a holiday in the United States." + (f" It is a {Dn[hoy.weekday()]}, so many offices are closed anyway." if hoy.weekday() >= 5 else f" {us['no']}.")
    resp_txt += f" Next: {us['d'][prox_iso][0]}, {larga_c(prox)}, in {n_prox} day{'s' if n_prox != 1 else ''}."
    grupos = {"us": "United States", "ca": "Canada", "uk": "United Kingdom"}
    opciones = ""
    for g, gn in grupos.items():
        ops = "".join(f'<option value="{k}"{" selected" if k == "us" else ""}>{esc(v["c"] if k not in ("us", "us-banks") else ("the United States" if k == "us" else "US banks"))}</option>'
                      for k, v in datos.items() if v["g"] == g)
        opciones += f'<optgroup label="{gn}">{ops}</optgroup>'
    otros_hoy = [f"{v['c']} ({v['d'][hoy.isoformat()][0]})" for k, v in datos.items() if k != "us" and hoy.isoformat() in v["d"]]
    hero = (f'<section class="w hh"><div><h1>Is today a holiday?</h1>'
            f'<p class="hh-r{" si" if x else ""}" id="h-r" aria-live="polite">{"Yes." if x else "No."}</p>'
            f'<form class="hh-q" action="#" onsubmit="return false">Today, in <label class="hh-l" for="h-lugar"><span id="h-ln">the United States</span><select id="h-lugar" aria-label="Place">{opciones}</select></label></form>'
            f'<p class="hh-p" id="h-p">{esc(resp_txt)}</p>'
            f'<p class="hh-o" id="h-o">' + (f"<b>Holiday today elsewhere:</b> {esc('; '.join(otros_hoy[:8]))}." if otros_hoy else "No holiday today in any US state, Canadian province or UK nation.") + '</p>'
            f'<p class="hh-o"><a id="h-link" href="{us["u"]}">All US federal holidays</a></p></div>'
            f'<div class="ct" aria-hidden="true"><span><i id="t-m">{M[hoy.month - 1]} {hoy.year}</i><b id="t-d">{hoy.day}</b><em id="t-s">{Dn[hoy.weekday()]}</em>'
            f'<small id="t-f">{esc(x[0]) if x else "Regular day"}</small></span></div></section>')
    # Próximos festivos en todos los lugares (contenido fijo que Google puede leer; se rehace cada día)
    por_dia = {}
    for k, v in datos.items():
        for iso, (nm, nota) in v["d"].items():
            if hoy.isoformat() <= iso <= (hoy + timedelta(days=45)).isoformat():
                por_dia.setdefault(iso, {}).setdefault(nm, []).append(v)
    filas = ""
    for iso in sorted(por_dia):
        f = date.fromisoformat(iso)
        n = (f - hoy).days
        cuando = "Today" if n == 0 else ("Tomorrow" if n == 1 else f"In {n} days")
        for nm, lugares in sorted(por_dia[iso].items(), key=lambda kv: -len(kv[1])):
            gs = {l["g"] for l in lugares}
            if len(lugares) > 6:
                donde = "; ".join(f"{sum(1 for l in lugares if l['g'] == g)} places in {grupos[g]}" for g in grupos if g in gs)
            else:
                donde = ", ".join(f'<a href="{l["u"]}">{esc(l["c"])}</a>' for l in lugares)
            enl = next((s for clave, s in _CUENTA_DE_FESTIVO if clave in nm), None)
            if enl == "presidents-day" and f.month != 2:
                enl = None  # p. ej. Georgia pasa el Washington's Birthday a diciembre
            nm_html = f'<a href="{u["en_root"]}/{enl}/">{esc(nm)}</a>' if enl else esc(nm)
            filas += f'<tr><td>{esc(larga_c(f))}<small>{cuando}</small></td><td>{nm_html}</td><td>{donde}</td></tr>'
    proximos = (f'<section><h2>Holidays in the next six weeks</h2><p>Every holiday on the calendar of the United States, all 50 US states, '
                f'every Canadian province and territory, and the UK, counted from {esc(larga(hoy))}.</p>'
                f'<table class="ht"><thead><tr><th>Date</th><th>Holiday</th><th>Where</th></tr></thead><tbody>{filas}</tbody></table></section>')
    fed_txt = (f"Not one of the 11 in the law, but federal offices are closed: the President gave {larga_c(hoy)} off by executive order." if x and hoy.isoformat() in FED_ORDEN
               else f"Yes. {larga_c(hoy)} is {x[0]}." if x else f"No. The next one is {us['d'][prox_iso][0]}, on {larga_c(prox)}.")
    faq = [("Is today a federal holiday?", fed_txt + " The answer at the top of this page uses the date on your device, so it is right wherever you are."),
           ("Are banks open today?",
            "Most US banks follow the Federal Reserve schedule: they close on the 11 federal holidays. When a holiday falls on a Sunday, banks close the "
            "Monday after; when it falls on a Saturday, banks stay open the Friday before, even though federal offices close that day."),
           ("Why do federal offices and banks close on different days?",
            "Federal employees get the Friday off when a holiday falls on a Saturday (5 U.S.C. 6103). The Federal Reserve does not move Saturday holidays, "
            "so banks are open that Friday. In 2027 that happens on June 18 (Juneteenth), December 24 (Christmas) and December 31 (New Year’s Day 2028)."),
           ("Is today a holiday in Canada?",
            "It depends on the province: each one sets its own statutory holidays, and federally regulated workplaces follow the Canada Labour Code. "
            "Choose your province in the box at the top."),
           ("Is today a bank holiday in the UK?",
            "Choose England and Wales, Scotland or Northern Ireland at the top. The dates come from the official GOV.UK list and include substitute days."),
           ("What does observed mean?",
            "When a holiday falls on a weekend, the day off moves to a weekday, usually the Friday before or the Monday after. That weekday is the observed holiday.")]
    fuentes = (f'<div class="fuentes"><h2>Sources</h2><ul>'
               f'<li><a href="https://www.law.cornell.edu/uscode/text/5/6103" rel="nofollow noopener">5 U.S.C. 6103: federal holidays</a></li>'
               f'<li><a href="https://www.federalreserve.gov/aboutthefed/k8.htm" rel="nofollow noopener">Federal Reserve: holidays observed (K.8)</a></li>'
               + "".join(f'<li><a href="{x_[1]}" rel="nofollow noopener">Federal Register: executive order closing federal offices on {larga(date.fromisoformat(i_))}</a></li>'
                         for i_, x_ in FED_ORDEN.items() if i_ >= hoy.isoformat()) +
               f'<li><a href="https://www.gov.uk/bank-holidays" rel="nofollow noopener">GOV.UK: UK bank holidays</a></li>'
               f'<li>State and provincial laws listed on each <a href="{u["en_root"]}/us-state-holidays/">state</a> and '
               f'<a href="{u["en_root"]}/statutory-holidays/">province</a> page.</li></ul>'
               f'<p>Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>. The answer at the top is worked out in your browser with your own date.</p></div>')
    js = HOY_JS.replace("%DATOS%", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    main_html = hero + f'<div class="papel"><div class="w hx">{proximos}</div><div class="w cuerpo"><div>{faq_html(faq)}</div><div>{fuentes}</div></div></div>' + js
    titulo = "Is Today a Holiday? Live Answer for the US, Banks, Canada and the UK"
    desc = (resp_txt if len(resp_txt) < 150 else resp_txt[:147] + "...") + " Check any US state, Canadian province or UK nation."
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Is today a holiday?", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en", "dateModified": hoy.isoformat(), "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_HOY, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq, None,
                                              extra_head=CSS_HOY, pagina_web=pagina_web), encoding="utf-8")
    print(f"¿Hoy es festivo?: 1 página, {len(datos)} lugares")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- ¿Hoy es festivo? en España (#44): festivos nacionales y autonómicos del BOE, por comunidad e isla ----------
HOY_ES_JS = r"""<script>(function(){
var D=%DATOS%,LOC='es-ES';
function hoyISO(){var a=new Date();return a.getFullYear()+'-'+String(a.getMonth()+1).padStart(2,'0')+'-'+String(a.getDate()).padStart(2,'0')}
function mas(iso,n){var p=iso.split('-'),x=new Date(Date.UTC(+p[0],+p[1]-1,+p[2]+n));return x.toISOString().slice(0,10)}
function f(iso,o){var p=iso.split('-');o.timeZone='UTC';return new Intl.DateTimeFormat(LOC,o).format(new Date(Date.UTC(+p[0],+p[1]-1,+p[2])))}
function larga(iso){return f(iso,{weekday:'long',day:'numeric',month:'long'}).replace(',','')}
function may(t){return t.charAt(0).toUpperCase()+t.slice(1)}
function dif(a,b){var x=a.split('-'),y=b.split('-');return Math.round((Date.UTC(+y[0],+y[1]-1,+y[2])-Date.UTC(+x[0],+x[1]-1,+x[2]))/864e5)}
function dia(iso){var p=iso.split('-');return new Date(Date.UTC(+p[0],+p[1]-1,+p[2])).getUTCDay()}
function $(i){return document.getElementById(i)}
var sel=$('h-lugar');
function porZona(){var z='';try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}return {'Atlantic/Canary':'canarias','Africa/Ceuta':'ceuta'}[z]||'es'}
function linea(J,iso,que){var x=J.d[iso],t=que==='El lunes'?larga(iso).replace(/^\S+ /,''):larga(iso);return que+' '+t+': '+(x?'<b>sí, '+x[0]+'</b>.':'no es festivo.')}
function pinta(){var k=sel.value,J=D[k],h=hoyISO(),x=J.d[h],dw=dia(h);
 var r=$('h-r');r.textContent=x?'Sí.':'No.';r.className='hh-r'+(x?' si':'');
 var p;
 if(x){p='<b>'+may(larga(h))+'</b> es <b>'+x[0]+'</b>'+(x[1]?' ('+x[1]+')':'')+', festivo laboral '+J.en+'.'}
 else{p='<b>'+may(larga(h))+'</b> '+J.n+'.'+(dw===0?' Es domingo.':dw===6?' Es sábado.':'')}
 var prox=Object.keys(J.d).filter(function(i){return i>h}).sort()[0];
 if(prox){var n=dif(h,prox);p+=' El próximo: <b>'+J.d[prox][0]+'</b>, '+larga(prox)+(n===1?', mañana.':', dentro de '+n+' días.')}
 $('h-p').innerHTML=p;
 var lun=mas(h,((8-dw)%7)||7);
 $('h-m').innerHTML=linea(J,mas(h,1),'Mañana,')+(lun!==mas(h,1)?'<br>'+linea(J,lun,'El lunes'):'');
 var otros=[];for(var q in D){if(q!==k&&q!=='es'&&D[q].d[h]&&!(D[q].i&&D.canarias.d[h]))otros.push(D[q].c+(D[q].i?' ('+D[q].d[h][0]+')':''))}
 $('h-o').innerHTML=(k==='es'||!x)&&otros.length?'<b>Hoy sí es festivo en:</b> '+otros.join(', ')+'.':(otros.length?'':'Hoy no es festivo en ninguna comunidad autónoma.');
 $('t-m').textContent=f(h,{month:'long',year:'numeric'});$('t-d').textContent=+h.split('-')[2];$('t-s').textContent=f(h,{weekday:'long'});$('t-f').textContent=x?x[0]:'Sin festivo';
 $('h-ln').textContent=sel.options[sel.selectedIndex].text;$('h-link').href=J.u;$('h-link').textContent=J.l;
 try{localStorage.setItem('hoy-es-lugar',k)}catch(e){}
 try{history.replaceState(null,'','?en='+k+location.hash)}catch(e){}}
var q=(location.search.match(/[?&]en=([a-z-]+)/)||[])[1],g='';try{g=localStorage.getItem('hoy-es-lugar')||''}catch(e){}
sel.value=(q&&D[q])?q:((g&&D[g])?g:porZona());if(!sel.value)sel.value='es';
sel.addEventListener('change',pinta);pinta()})();</script>"""


def _hoy_datos_es(sitio, hoy, atras=1):
    """Festivos por lugar en España, desde `atras` días antes hasta dentro de unos 400 días: {clave: {c, en, l, u, i?, d: {iso: [nombre, nota]}}}"""
    desde, hasta = hoy - timedelta(days=atras), hoy + timedelta(days=400)
    regiones = json.loads((RAIZ / "data/es/regiones.json").read_text(encoding="utf-8"))
    out = {"es": {"c": "toda España", "en": "en toda España", "n": "no es festivo nacional", "l": "Calendario laboral 2027 de España", "u": f"{sitio}/", "d": {}}}
    for clave, r in regiones.items():
        art = {"Comunidad de Madrid": "la ", "Región de Murcia": "la ", "Comunitat Valenciana": "la ", "Illes Balears": "las "}.get(r["nombre"], "")
        out[r["slug"]] = {"c": r["nombre"], "en": f"en {art}{r['nombre']}", "n": f"no es festivo en {art}{r['nombre']}", "l": f"Calendario laboral 2027 de {r['nombre']}",
                          "u": f"{sitio}/calendario-laboral-2027-{r['slug']}/", "d": {}}

    def pon(k, iso, nombre, nota=""):
        if desde.isoformat() <= iso <= hasta.isoformat():
            dd = out[k]["d"]
            if iso in dd and nombre not in dd[iso][0]:
                dd[iso][0] += " y " + nombre
            elif iso not in dd:
                dd[iso] = [nombre, nota]

    for y in range(hoy.year - 1, hoy.year + 3):
        ruta = RAIZ / f"data/es/festivos-{y}.json"
        if not ruta.exists():
            continue
        d = json.loads(ruta.read_text(encoding="utf-8"))
        for fi in d["fiestas"]:
            marcadas = [c for c, m in fi["marcas"].items() if m]
            for c in marcadas:
                pon(regiones[c]["slug"], fi["fecha"], fi["nombre"])
            if len(marcadas) == len(d["regiones"]):
                pon("es", fi["fecha"], fi["nombre"])
        islas = (d.get("notas") or {}).get("Canarias (1)", {}).get("islas", {})
        for isla, (iso, nombre) in sorted(islas.items()):
            k = "canarias-" + slug_de(isla)
            if k not in out:
                out[k] = {"c": isla, "en": f"en {isla}", "n": f"no es festivo en {isla}", "l": "Calendario laboral 2027 de Canarias", "u": f"{sitio}/calendario-laboral-2027-canarias/", "i": 1, "d": {}}
            pon(k, iso, nombre, "fiesta insular")
    for k, v in out.items():  # cada isla lleva también los festivos de toda Canarias
        if v.get("i"):
            for iso, x in out["canarias"]["d"].items():
                v["d"].setdefault(iso, list(x))
            v["d"] = dict(sorted(v["d"].items()))
    return out


def slug_de(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def generar_hoy_es(cfg, args, salida_raiz):
    set_idioma("es")
    u = rutas(cfg, args)
    sitio = u["sitio"]
    base = f"{sitio}/hoy-es-festivo"
    salida = salida_raiz / "hoy-es-festivo"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": sitio, "base": u["es_base"], "base_es": u["es_base"], "rutas": u, "assets": u["es_base"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "Europe/Madrid")
    datos = _hoy_datos_es(sitio, hoy)
    M, Dn = L["meses"], L["dias"]
    larga_c = lambda d: f"{Dn[d.weekday()]} {d.day} de {M[d.month - 1]}"
    may = lambda t: t[:1].upper() + t[1:]
    es = datos["es"]
    iso = hoy.isoformat()
    x = es["d"].get(iso)
    regionales_hoy = [v["c"] for k, v in datos.items() if k != "es" and not v.get("i") and iso in v["d"]]
    prox_iso = min((i for i in es["d"] if i > iso), default=None)
    if x:
        resp_txt = f"{may(larga_c(hoy))} es {x[0]}, festivo en toda España."
    elif regionales_hoy:
        resp_txt = f"{may(larga_c(hoy))} no es festivo nacional, pero sí en {len(regionales_hoy)} comunidad{'es' if len(regionales_hoy) > 1 else ''}: {', '.join(regionales_hoy)}."
    else:
        resp_txt = f"{may(larga_c(hoy))} no es festivo en ninguna comunidad autónoma."
    if prox_iso:
        pf = date.fromisoformat(prox_iso)
        n = (pf - hoy).days
        resp_txt += f" El próximo festivo nacional: {es['d'][prox_iso][0]}, {larga_c(pf)}, " + ("mañana." if n == 1 else f"dentro de {n} días.")
    opciones = (f'<option value="es" selected>toda España</option><optgroup label="Comunidades y ciudades autónomas">'
                + "".join(f'<option value="{k}">{esc(v["c"])}</option>' for k, v in datos.items() if k != "es" and not v.get("i")) + "</optgroup>")
    islas = [(k, v) for k, v in datos.items() if v.get("i")]
    if islas:
        opciones += '<optgroup label="Islas Canarias">' + "".join(f'<option value="{k}">{esc(v["c"])}</option>' for k, v in islas) + "</optgroup>"
    hero = (f'<section class="w hh"><div><h1>¿Hoy es festivo?</h1>'
            f'<p class="hh-r{" si" if x else ""}" id="h-r" aria-live="polite">{"Sí." if x else "No."}</p>'
            f'<form class="hh-q" action="#" onsubmit="return false">Hoy, en <label class="hh-l" for="h-lugar"><span id="h-ln">toda España</span>'
            f'<select id="h-lugar" aria-label="Comunidad o isla">{opciones}</select></label></form>'
            f'<p class="hh-p" id="h-p">{esc(resp_txt)}</p><p class="hh-o" id="h-m"></p>'
            f'<p class="hh-o" id="h-o">' + (f"<b>Hoy sí es festivo en:</b> {esc(', '.join(regionales_hoy))}." if regionales_hoy and not x else "") + '</p>'
            f'<p class="hh-o"><a id="h-link" href="{sitio}/">Calendario laboral 2027 de España</a></p><p class="hh-o"><a href="{sitio}/festivos-navidad/">Festivos de Navidad: ¿es festivo el 24, 26 o 31?</a></p></div>'
            f'<div class="ct" aria-hidden="true"><span><i id="t-m">{M[hoy.month - 1]} {hoy.year}</i><b id="t-d">{hoy.day}</b><em id="t-s">{Dn[hoy.weekday()]}</em>'
            f'<small id="t-f">{esc(x[0]) if x else "Sin festivo"}</small></span></div></section>')
    # Próximas seis semanas: contenido fijo que Google puede leer; se rehace cada día
    n_reg = sum(1 for k, v in datos.items() if k != "es" and not v.get("i"))
    por_dia = {}
    for k, v in datos.items():
        if k == "es":
            continue
        for i, (nm, nota) in v["d"].items():
            if v.get("i") and nota != "fiesta insular":
                continue
            if iso <= i <= (hoy + timedelta(days=45)).isoformat():
                por_dia.setdefault(i, {}).setdefault(nm, []).append(v)
    filas = ""
    for i in sorted(por_dia):
        fch = date.fromisoformat(i)
        n = (fch - hoy).days
        cuando = "Hoy" if n == 0 else ("Mañana" if n == 1 else f"Dentro de {n} días")
        for nm, lugares in sorted(por_dia[i].items(), key=lambda kv: -len(kv[1])):
            donde = "Toda España" if len(lugares) == n_reg else ", ".join(f'<a href="{l["u"]}">{esc(l["c"])}</a>' for l in lugares)
            filas += f'<tr><td>{esc(may(larga_c(fch)))}<small>{cuando}</small></td><td>{esc(nm)}</td><td>{donde}</td></tr>'
    proximos = (f'<section><h2>Festivos de las próximas seis semanas</h2><p>Fiestas nacionales y autonómicas de las 17 comunidades y de Ceuta y Melilla, '
                f'contadas desde el {esc(larga_c(hoy))}. No incluye las dos fiestas locales de cada municipio.</p>'
                f'<table class="ht"><thead><tr><th>Fecha</th><th>Festivo</th><th>Dónde</th></tr></thead><tbody>{filas}</tbody></table></section>')
    nac_txt = (f"Sí. {may(larga_c(hoy))} es {x[0]}." if x else
               (f"No. El próximo es {es['d'][prox_iso][0]}, el {larga_c(date.fromisoformat(prox_iso))}." if prox_iso else "No."))
    faq = [("¿Hoy es festivo en España?", nac_txt + " La respuesta de arriba usa la fecha de tu dispositivo, así que está bien estés donde estés."),
           ("¿Por qué un festivo es en unas comunidades y en otras no?",
            "Cada año el Gobierno fija las fiestas nacionales y las comunidades pueden cambiar algunas por fiestas propias o pasar al lunes "
            "las que caen en domingo. Por eso el BOE publica una tabla con los festivos de cada comunidad."),
           ("¿Qué es un festivo trasladado al lunes?",
            "Cuando una fiesta cae en domingo, la comunidad puede pasar el descanso al lunes siguiente. En 2026 pasó con el Día de la Constitución: "
            "el domingo 6 de diciembre se trasladó al lunes 7 en diez comunidades."),
           ("¿Y las fiestas locales de mi municipio?",
            "Cada ayuntamiento tiene además dos fiestas locales, que publica el boletín de su comunidad. Esta página no las incluye; "
            f'están en el <a href="{sitio}/">calendario laboral</a> de cada ciudad.'),
           ("¿Qué pasa en Canarias?",
            "Además de las fiestas de toda la comunidad, cada isla tiene una fiesta insular propia. Elige tu isla arriba para verla.")]
    fuentes = (f'<div class="fuentes"><h2>Fuentes</h2><ul>'
               f'<li><a href="https://www.boe.es/diario_boe/txt.php?id=BOE-A-2025-21667" rel="nofollow noopener">BOE: fiestas laborales de 2026</a></li>'
               f'<li><a href="https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-21254" rel="nofollow noopener">BOE: fiestas laborales de 2027</a></li>'
               f'<li>Fiestas insulares de Canarias: Decreto 115/2026 (BOC de 3 de julio de 2026).</li></ul>'
               f'<p>Página actualizada el <time datetime="{iso}">{larga_c(hoy)} de {hoy.year}</time>. La respuesta de arriba se calcula en tu navegador con tu propia fecha.</p></div>')
    js = HOY_ES_JS.replace("%DATOS%", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    main_html = hero + f'<div class="papel"><div class="w hx">{proximos}</div><div class="w cuerpo"><div>{faq_html(faq)}</div><div>{fuentes}</div></div></div>' + js
    titulo = "¿Hoy es festivo? Respuesta al momento para España, cada comunidad y cada isla"
    desc = (resp_txt if len(resp_txt) < 150 else resp_txt[:147] + "...") + " Elige tu comunidad o tu isla."
    miga = [(L["marca_inicio"], f"{sitio}/"), ("¿Hoy es festivo?", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "es", "dateModified": iso, "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_HOY, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq, None,
                                              extra_head=CSS_HOY, pagina_web=pagina_web), encoding="utf-8")
    print(f"¿Hoy es festivo? (España): 1 página, {len(datos)} lugares")
    return [[f"{base}/", iso]]


# ---------- Calculadora de días hábiles (dic 2026): plazos administrativos y judiciales con festivos por comunidad, isla y municipio ----------
CSS_HAB = ('<style>[hidden]{display:none!important}'
           '.hb{padding-top:30px;padding-bottom:40px}'
           '.hb h1{margin:0;font:400 clamp(34px,5vw,58px)/1.05 var(--serif);letter-spacing:-.02em;max-width:18ch}'
           '.hb-sub{margin:12px 0 26px;max-width:58ch;font-size:17px;line-height:1.6;color:var(--suave)}'
           '.hb-modo{display:inline-flex;border:2px solid var(--texto);border-radius:4px;overflow:hidden;margin-bottom:18px}'
           '.hb-modo button{font:600 15px/1 "Fira Sans",system-ui,sans-serif;padding:11px 16px;border:0;background:transparent;color:var(--texto);cursor:pointer}'
           '.hb-modo button[aria-pressed="true"]{background:var(--texto);color:var(--fondo)}'
           '.hb-f{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px 18px;max-width:900px}'
           '.hb-f label{display:flex;flex-direction:column;gap:6px;font:600 13.5px/1.2 "Fira Sans",system-ui,sans-serif;color:var(--suave)}'
           '.hb-f input,.hb-f select{font:400 17px/1.3 "Fira Sans",system-ui,sans-serif;padding:11px 12px;border:1.5px solid #9AA79C;border-radius:4px;background:#fff;color:#17211B;min-height:46px}'
           '.hb-f input:focus,.hb-f select:focus{outline:3px solid var(--acento);outline-offset:1px;border-color:var(--texto)}'
           '.hb-tipo{display:flex;gap:18px;flex-wrap:wrap;margin:16px 0 0;font-size:15.5px}.hb-tipo label{display:flex;gap:8px;align-items:center;cursor:pointer}'
           '.hb-res{margin-top:30px;padding:24px 26px 22px;background:#fff;border-left:6px solid var(--acento);max-width:900px;border-radius:0 4px 4px 0}'
           '.hb-res p{margin:0}.hb-k{font:600 14px/1.2 "Fira Sans",sans-serif;color:var(--suave)}'
           '.hb-v{font:400 clamp(30px,4.4vw,46px)/1.1 var(--serif);margin:8px 0 10px!important;color:#17211B}'
           '.hb-d{font-size:15.5px;line-height:1.6;color:var(--suave)}.hb-d b{color:#17211B}'
           '.hb-x{margin:14px 0 0;padding:0;list-style:none;font-size:15px;columns:2 260px;column-gap:28px}.hb-x li{padding:4px 0;break-inside:avoid;border-bottom:1px dashed #DCE2D8}'
           '.hb-x time{font-family:var(--serif);margin-right:6px}'
           '.hb-av{margin:12px 0 0!important;font-size:14px;color:var(--acento)}'
           '.hx table.ht td:nth-child(2){font-family:var(--serif);font-size:17px}'
           '@media (max-width:620px){.hb-res{padding:18px 16px}.hb-x{columns:1}}'
           '</style>')

HAB_JS = r"""<script>(function(){
var D=%DATOS%,M=%MUNIS%,FIN='%FIN%';
var MES=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'],DIA=['domingo','lunes','martes','miércoles','jueves','viernes','sábado'];
function $(i){return document.getElementById(i)}
function iso(d){return d.toISOString().slice(0,10)}
function dt(s){var p=s.split('-');return new Date(Date.UTC(+p[0],+p[1]-1,+p[2]))}
function larga(s){var d=dt(s);return DIA[d.getUTCDay()]+' '+d.getUTCDate()+' de '+MES[d.getUTCMonth()]+' de '+d.getUTCFullYear()}
function corta(s){var d=dt(s);return d.getUTCDate()+' '+MES[d.getUTCMonth()].slice(0,3)+' '+String(d.getUTCFullYear()).slice(2)}
function sig(s){var d=dt(s);d.setUTCDate(d.getUTCDate()+1);return iso(d)}
function hoy(){var a=new Date();return a.getFullYear()+'-'+String(a.getMonth()+1).padStart(2,'0')+'-'+String(a.getDate()).padStart(2,'0')}
var modo='sumar';
function lugar(){var r=$('b-lugar').value,m=$('b-muni').value,loc=null;
  if(m&&M[r]){var x=M[r][+m];loc={n:x[0],f:x[1]};if(x[2]&&D[x[2]])r=x[2]}
  return {r:r,loc:loc,jud:$('b-jud').checked}}
function motivo(s,L){var d=dt(s),w=d.getUTCDay();
  if(w==0||w==6)return 'fin';
  var x=(D[L.r]||D.es).d[s];if(x)return x[0];
  if(L.loc&&L.loc.f.indexOf(s)>=0)return 'Fiesta local de '+L.loc.n;
  if(L.jud){if(d.getUTCMonth()==7)return 'agosto';var md=s.slice(5);if(md=='12-24'||md=='12-31')return md=='12-24'?'24 de diciembre (inhábil en juzgados)':'31 de diciembre (inhábil en juzgados)'}
  return ''}
function pinta(t,v,det,lista,aviso){$('b-k').textContent=t;$('b-v').textContent=v;$('b-d').innerHTML=det;
  $('b-x').innerHTML=lista.map(function(e){return '<li><time>'+corta(e[0])+'</time>'+e[1]+'</li>'}).join('');$('b-av').textContent=aviso||'';$('b-av').hidden=!aviso}
function calcula(){var L=lugar(),a=$('b-ini').value;if(!a)return;
  var fines=0,ago=0,fest=[],aviso='';
  function cuenta(s){var m=motivo(s,L);if(m=='fin'){fines++;return false}if(m=='agosto'){ago++;return false}if(m){fest.push([s,m]);return false}return true}
  if(modo=='sumar'){var n=Math.max(1,Math.min(400,parseInt($('b-n').value,10)||1)),s=a,k=0,g=0;
    while(k<n&&g<1200){s=sig(s);g++;if(cuenta(s))k++}
    if(s>FIN)aviso='El plazo pasa del '+larga(FIN).replace(/^\S+ /,'')+': después de esa fecha aún no hay festivos publicados y solo se descuentan los fines de semana.';
    else if(L.loc&&a<'2027-01-01')aviso='Las fiestas locales de '+L.loc.n+' están incluidas solo para 2027.';
    pinta('Vence el',larga(s),'Contando <b>'+n+' días hábiles</b> desde el día siguiente al '+larga(a).replace(/^\S+ /,'')+'. Se saltan <b>'+fines+'</b> días de sábado y domingo'+(fest.length?', <b>'+fest.length+'</b> festivo'+(fest.length>1?'s':''):'')+(ago?' y <b>'+ago+'</b> días de agosto':'')+'.',fest,aviso)}
  else{var b=$('b-fin').value;if(!b)return;var x=a,y=b;if(y<x){x=b;y=a}var k=0,s=x,g=0;
    while(s<=y&&g<1500){if(cuenta(s))k++;s=sig(s);g++}
    if(y>FIN)aviso='Después del '+larga(FIN).replace(/^\S+ /,'')+' aún no hay festivos publicados: solo se descuentan los fines de semana.';
    pinta('Días hábiles entre las dos fechas',k+(k==1?' día hábil':' días hábiles'),'Del '+larga(x).replace(/^\S+ /,'')+' al '+larga(y).replace(/^\S+ /,'')+', las dos fechas incluidas. Se descuentan <b>'+fines+'</b> días de sábado y domingo'+(fest.length?', <b>'+fest.length+'</b> festivo'+(fest.length>1?'s':''):'')+(ago?' y <b>'+ago+'</b> días de agosto':'')+'.',fest,aviso)}}
function munis(){var r=$('b-lugar').value,s=$('b-muni'),l=M[r];s.innerHTML='<option value="">'+(l?'Sin elegir (solo festivos de la comunidad)':'Sin datos de fiestas locales')+'</option>';
  s.disabled=!l;if(l)l.forEach(function(x,i){var o=document.createElement('option');o.value=i;o.textContent=x[0];s.appendChild(o)})}
$('b-ini').value=hoy();
document.querySelectorAll('.hb-modo button').forEach(function(b){b.addEventListener('click',function(){modo=b.dataset.m;
  document.querySelectorAll('.hb-modo button').forEach(function(c){c.setAttribute('aria-pressed',c==b)});
  $('b-cn').hidden=modo!='sumar';$('b-cf').hidden=modo=='sumar';$('b-li').textContent=modo=='sumar'?'Fecha de la notificación':'Fecha inicial';calcula()})});
$('b-lugar').addEventListener('change',function(){munis();calcula()});
['b-ini','b-n','b-fin','b-muni','b-jud','b-adm'].forEach(function(i){$(i).addEventListener('input',calcula);$(i).addEventListener('change',calcula)});
munis();calcula();
})();</script>"""


def generar_habiles_es(cfg, args, salida_raiz):
    set_idioma("es")
    u = rutas(cfg, args)
    sitio = u["sitio"]
    base = f"{sitio}/calculadora-dias-habiles"
    salida = salida_raiz / "calculadora-dias-habiles"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": sitio, "base": u["es_base"], "base_es": u["es_base"], "rutas": u, "assets": u["es_base"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "Europe/Madrid")
    datos = _hoy_datos_es(sitio, hoy, atras=400)
    datos = {k: {"c": v["c"], "i": v.get("i", 0), "d": v["d"]} for k, v in datos.items()}
    fin = max(i for v in datos.values() for i in v["d"])[:4] + "-12-31"
    # Fiestas locales: solo hay boletín transcrito para algunas comunidades (2027)
    islas = {k: v["c"] for k, v in datos.items() if v["i"]}
    munis = {}
    for ruta in sorted((RAIZ / "data/es").glob("locales-2027-*.json")):
        loc = json.loads(ruta.read_text(encoding="utf-8"))
        filas = []
        for m in sorted(loc["municipios"], key=lambda m: slug_de(m["nombre"])):
            isla = next((k for k, n in islas.items() if m.get("isla") and slug_de(n).startswith(slug_de(m["isla"]))), "")
            filas.append([m["nombre"], m["fechas"]] + ([isla] if isla else []))
        munis[loc["region_slug"]] = filas
    M, Dn = L["meses"], L["dias"]
    larga_c = lambda d: f"{Dn[d.weekday()]} {d.day} de {M[d.month - 1]} de {d.year}"

    def vence(n, clave="es", judicial=False):
        s, k = hoy, 0
        while k < n:
            s += timedelta(days=1)
            si = s.isoformat()
            if s.weekday() >= 5 or si in datos[clave]["d"] or (judicial and (s.month == 8 or si[5:] in ("12-24", "12-31"))):
                continue
            k += 1
        return s

    opciones = (f'<option value="es">Solo festivos nacionales</option><optgroup label="Comunidades y ciudades autónomas">'
                + "".join(f'<option value="{k}"{" selected" if k == "madrid" else ""}>{esc(v["c"])}</option>' for k, v in datos.items() if k != "es" and not v["i"]) + "</optgroup>")
    if islas:
        opciones += '<optgroup label="Islas Canarias">' + "".join(f'<option value="{k}">{esc(n)}</option>' for k, n in islas.items()) + "</optgroup>"
    v10 = vence(10, "madrid")
    hero = (f'<section class="w hb"><h1>Calculadora de días hábiles</h1>'
            f'<p class="hb-sub">Pon la fecha en que te notificaron y el plazo en días hábiles: te decimos qué día vence, sin sábados, domingos ni los festivos de tu comunidad y tu municipio. También cuenta los días hábiles entre dos fechas.</p>'
            f'<div class="hb-modo" role="group" aria-label="Qué quieres calcular"><button type="button" data-m="sumar" aria-pressed="true">Cuándo vence un plazo</button>'
            f'<button type="button" data-m="contar" aria-pressed="false">Días hábiles entre dos fechas</button></div>'
            f'<form class="hb-f" action="#" onsubmit="return false">'
            f'<label><span id="b-li">Fecha de la notificación</span><input type="date" id="b-ini" value="{hoy.isoformat()}"></label>'
            f'<label id="b-cn">Plazo en días hábiles<input type="number" id="b-n" value="10" min="1" max="400" inputmode="numeric"></label>'
            f'<label id="b-cf" hidden>Fecha final<input type="date" id="b-fin" value="{(hoy + timedelta(days=30)).isoformat()}"></label>'
            f'<label>Comunidad o isla<select id="b-lugar">{opciones}</select></label>'
            f'<label>Municipio<select id="b-muni"></select></label></form>'
            f'<div class="hb-tipo" role="radiogroup" aria-label="Tipo de plazo"><label><input type="radio" name="b-t" id="b-adm" checked> Administrativo (Ley 39/2015)</label>'
            f'<label><input type="radio" name="b-t" id="b-jud"> Judicial (agosto y 24 y 31 de diciembre inhábiles)</label></div>'
            f'<div class="hb-res" aria-live="polite"><p class="hb-k" id="b-k">Vence el</p><p class="hb-v" id="b-v">{esc(larga_c(v10))}</p>'
            f'<p class="hb-d" id="b-d">Contando <b>10 días hábiles</b> desde el día siguiente a hoy, con los festivos de la Comunidad de Madrid.</p>'
            f'<ul class="hb-x" id="b-x"></ul><p class="hb-av" id="b-av" hidden></p></div></section>')
    filas = ""
    for n in (3, 5, 10, 15, 20, 30):
        filas += f'<tr><td>{n} días hábiles</td><td>{esc(larga_c(vence(n)))}</td><td>{esc(larga_c(vence(n, judicial=True)))}</td></tr>'
    tabla = (f'<section><h2>Si te notifican hoy, ¿cuándo vence el plazo?</h2><p>Contando desde mañana, con los festivos nacionales. '
             f'Si tu comunidad o tu municipio tienen festivos en esas fechas, el plazo se alarga: elige tu lugar en la calculadora.</p>'
             f'<table class="ht"><thead><tr><th>Plazo</th><th>Administrativo</th><th>Judicial</th></tr></thead><tbody>{filas}</tbody></table></section>')
    con_locales = ", ".join(datos[k]["c"] for k in munis if k in datos)
    faq = [("¿Qué son los días hábiles?",
            "Son los días que cuentan para un plazo. En los trámites con la Administración, desde octubre de 2016 (Ley 39/2015, artículo 30) "
            "no cuentan los sábados, los domingos ni los festivos nacionales, de la comunidad o del municipio."),
           ("¿El sábado es día hábil?", "No para los plazos administrativos ni judiciales. Antes de la Ley 39/2015 el sábado sí contaba en los trámites administrativos."),
           ("¿Desde qué día se empieza a contar?",
            "Desde el día siguiente a la notificación o publicación. Si el último día del plazo es inhábil, el plazo termina el siguiente día hábil."),
           ("¿Agosto es hábil?",
            "Para la Administración, sí. En los juzgados, agosto es inhábil salvo para actuaciones urgentes, y también lo son el 24 y el 31 de diciembre "
            "(Ley Orgánica del Poder Judicial, artículos 182 y 183). En lo social hay excepciones, como los despidos (Ley de la Jurisdicción Social, artículo 43)."),
           ("¿Qué festivos cuentan?",
            "Los del lugar del órgano ante el que haces el trámite, no los de donde vives. La calculadora usa los festivos oficiales de 2026 y 2027 de cada comunidad e isla "
            f"y las fiestas locales de 2027 de los municipios de {con_locales}."),
           ("¿Los días naturales son lo mismo?", "No. Los días naturales son todos los del calendario, incluidos fines de semana y festivos. "
            "Un plazo en meses o años se cuenta de fecha a fecha, no con esta calculadora.")]
    fuentes = (f'<div class="fuentes"><h2>Fuentes</h2><ul>'
               f'<li><a href="https://www.boe.es/buscar/act.php?id=BOE-A-2015-10565" rel="nofollow noopener">Ley 39/2015, artículo 30: cómputo de plazos</a></li>'
               f'<li><a href="https://www.boe.es/buscar/act.php?id=BOE-A-1985-12666" rel="nofollow noopener">Ley Orgánica del Poder Judicial, artículos 182 a 185</a></li>'
               f'<li><a href="https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-21254" rel="nofollow noopener">BOE: fiestas laborales de 2027</a></li>'
               f'<li>Fiestas locales: boletines oficiales de cada comunidad (enlazados en su <a href="{sitio}/">calendario laboral</a>).</li></ul>'
               f'<p>El resultado es orientativo. Para un plazo con consecuencias, confírmalo con el órgano que te notificó o con un profesional.</p>'
               f'<p>Página actualizada el <time datetime="{hoy.isoformat()}">{larga_c(hoy)}</time>.</p></div>')
    js = (HAB_JS.replace("%DATOS%", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
          .replace("%MUNIS%", json.dumps(munis, ensure_ascii=False, separators=(",", ":"))).replace("%FIN%", fin))
    main_html = hero + f'<div class="papel"><div class="w hx">{tabla}</div><div class="w cuerpo"><div>{faq_html(faq)}</div><div>{fuentes}</div></div></div>' + js
    titulo = "Calculadora de días hábiles: plazos con los festivos de tu comunidad y municipio"
    desc = (f"Calcula cuándo vence un plazo en días hábiles o cuántos días hábiles hay entre dos fechas. Sin sábados, domingos ni festivos de 2026 y 2027. "
            f"Administrativo y judicial.")
    miga = [(L["marca_inicio"], f"{sitio}/"), ("Calculadora de días hábiles", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Calculadora de días hábiles", "url": f"{base}/", "inLanguage": "es",
                  "applicationCategory": "UtilitiesApplication", "operatingSystem": "Cualquiera", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
                  "dateModified": hoy.isoformat(), "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_HOY, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq, None,
                                              extra_head=CSS_HOY + CSS_HAB, pagina_web=pagina_web), encoding="utf-8")
    print(f"Calculadora de días hábiles: 1 página, {len(datos)} lugares, {sum(len(v) for v in munis.values())} municipios con fiestas locales")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Navidad y Año Nuevo día por día (dic 2026): qué es festivo y qué abre ----------
# ---------- Planificador de puentes: /long-weekends/ ----------
# Un "descanso" es un tramo seguido de días libres (fines de semana, festivos y días pedidos) con al menos un festivo entre semana.
TEMA_PUENTES = {"fondo": "#DCEBE8", "texto": "#10302F", "suave": "#46615E", "acento": "#B5432A", "suelo": "#BFD9D3", "fuente": "serif"}
PUENTES_MAX = 10  # días pedidos como mucho en un solo descanso


def puentes_candidatos(festivos, desde, hasta):
    """Descansos posibles entre dos fechas: [(inicio, fin, días libres, días a pedir)]. Empiezan y acaban en día libre."""
    libre = lambda d: d.weekday() >= 5 or d in festivos
    uno = timedelta(days=1)
    out, a = [], desde
    while a <= hasta:
        if libre(a) and (a == desde or not libre(a - uno)):
            pedir, d, hay = 0, a, False
            while pedir <= PUENTES_MAX:
                if libre(d):
                    hay = hay or (d.weekday() < 5)
                    if not libre(d + uno) and hay and (d - a).days >= 2:
                        out.append((a, d, (d - a).days + 1, pedir))
                else:
                    pedir += 1
                d += uno
        a += uno
    return out


def puentes_plan(cands, dias):
    """Combinación de descansos que da más días libres pidiendo como mucho `dias`; a igualdad, la que pide menos y tiene menos tramos.
    El mismo cálculo está en PUENTES_JS: si se cambia uno, hay que cambiar el otro (lo comprueba la prueba)."""
    cs = sorted(cands, key=lambda c: (c[1], c[0]))
    mejor = [[(0, [])] * (dias + 1)]
    for i, (a, b, total, k) in enumerate(cs):
        j = i
        while j > 0 and cs[j - 1][1] >= a:
            j -= 1
        fila = list(mejor[i])
        for n in range(k, dias + 1):
            v = mejor[j][n - k][0] + total * 10000 - k * 100 - 1
            if v > fila[n][0]:
                fila[n] = (v, mejor[j][n - k][1] + [i])
        mejor.append(fila)
    return [cs[i] for i in mejor[-1][dias][1]]


CSS_PUENTES = ('<style>'
    '.pp{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,440px);gap:24px 56px;align-items:center;padding-top:34px;padding-bottom:46px}'
    '.pp h1{margin:0 0 6px;font:500 clamp(16px,1.6vw,18px)/1.3 "Fira Sans",system-ui,sans-serif;color:var(--suave)}'
    '.pp-q{margin:0;font:400 clamp(27px,3.7vw,46px)/1.28 var(--serif);color:var(--texto)}'
    '.pp-l{position:relative;display:inline-block;max-width:100%;cursor:pointer;color:var(--acento);border-bottom:3px dashed var(--acento)}'
    '.pp-l:focus-within{outline:3px solid var(--acento);outline-offset:4px}'
    '.pp-l select{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;font:400 16px/1.4 "Fira Sans",sans-serif;color:#10302F;border:0;margin:0}'
    '.pp-n{margin:18px 0 0;font-size:17px;line-height:1.6;color:var(--suave);max-width:52ch}.pp-n b{color:var(--texto)}'
    '.pp svg{width:100%;height:auto;display:block}'
    '.ps{padding-top:44px;padding-bottom:12px}.ps h2{margin-bottom:8px}.ps>p{margin:0 0 20px;color:var(--gris,#566277);max-width:64ch}'
    '.pl{list-style:none;margin:0;padding:0;border-top:2px solid #10302F}'
    '.pl li{display:grid;grid-template-columns:minmax(200px,260px) minmax(0,1fr) auto;gap:8px 28px;align-items:center;padding:16px 0;border-bottom:1px solid #D3DFDB}'
    '.pl h3{margin:0;font:400 21px/1.25 var(--serif)}.pl p+p{margin-top:0;color:#10302F}.pl p{margin:4px 0 0;font-size:14.5px;color:var(--gris,#566277)}'
    '.pd{display:flex;flex-wrap:wrap;gap:4px}.pd span{width:37px;text-align:center;border-radius:3px;font:400 18px/1 var(--serif);padding:5px 0 6px;background:#E8EFED;color:#10302F}'
    '.pd i{display:block;font:600 9.5px/1 "Fira Sans",sans-serif;font-style:normal;letter-spacing:.05em;text-transform:uppercase;margin-bottom:4px;opacity:.75}'
    '.pd .f{background:#B5432A;color:#fff}.pd .v{background:#F2C14E}'
    '.pz{font:400 34px/1 var(--serif);text-align:right;white-space:nowrap}.pz small{display:block;margin-top:9px;font:400 13px/1.4 "Fira Sans",sans-serif;color:var(--gris,#566277)}'
    '.pk{display:flex;flex-wrap:wrap;gap:6px 22px;margin:0 0 14px;font-size:14px;color:var(--gris,#566277)}.pk span::before{content:"";display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:7px;vertical-align:-2px;background:#E8EFED}'
    '.pk .f::before{background:#B5432A}.pk .v::before{background:#F2C14E}'
    '.ps>p.pb{margin:24px 0 0}.pb button{font:600 16px/1 "Fira Sans",sans-serif;color:#fff;background:#10302F;border:0;border-radius:3px;padding:14px 20px;cursor:pointer}.pb button:hover{background:#B5432A}.pb button:focus-visible{outline:3px solid #B5432A;outline-offset:3px}'
    '@media (max-width:860px){.pp{grid-template-columns:1fr;padding-bottom:30px}.pp svg{max-width:420px}.pl li{grid-template-columns:minmax(0,1fr) auto}.pd{grid-column:1/-1;order:3}.pd span{width:33px}}'
    '</style>')

# Dos hojas de calendario hacen de torres y el viernes, de tablero: el puente que se construye pidiendo un día.
PUENTES_SVG = ('<svg viewBox="0 0 440 270" role="img" aria-label="A bridge between a Thursday holiday and the weekend, with Friday as the deck">'
    '<path d="M0 206q28-10 55 0t55 0 55 0 55 0 55 0 55 0 55 0 55 0v64H0z" fill="#8FBDB4"/><path d="M0 226q28-10 55 0t55 0 55 0 55 0 55 0 55 0 55 0 55 0v44H0z" fill="#6FA59B"/>'
    '<circle cx="222" cy="58" r="30" fill="#F2C14E"/>'
    '<g fill="none" stroke="#10302F" stroke-width="4"><path d="M0 150Q50 120 88 62Q220 226 352 62Q392 120 440 150"/></g>'
    '<g stroke="#10302F" stroke-width="2"><path d="M130 110v64M165 138v36M200 151v23M240 151v23M275 138v36M310 110v64M30 134v40M58 106v68M382 106v68M410 134v40"/></g>'
    '<rect y="172" width="440" height="12" fill="#10302F"/>'
    '<rect x="150" y="164" width="140" height="28" rx="3" fill="#F2C14E"/><text x="220" y="184" text-anchor="middle" font-family="Fira Sans,sans-serif" font-weight="600" font-size="16" fill="#10302F">FRI: one day off</text>'
    + "".join(f'<g transform="translate({x},38)"><rect width="84" height="178" rx="4" fill="#fff" stroke="#10302F" stroke-width="3"/><path d="M0 4a4 4 0 014-4h76a4 4 0 014 4v26H0z" fill="{c}"/>'
              f'<text x="42" y="21" text-anchor="middle" font-family="Fira Sans,sans-serif" font-weight="600" font-size="15" fill="#fff" letter-spacing="1.5">{d}</text>'
              f'<text x="42" y="{82 if len(n) < 3 else 74}" text-anchor="middle" font-family="Young Serif,Georgia,serif" font-size="{44 if len(n) < 3 else 25}" fill="#10302F">{n}</text>'
              f'<text x="42" y="108" text-anchor="middle" font-family="Fira Sans,sans-serif" font-size="13" fill="#46615E">{s}</text></g>'
              for x, c, d, n, s in ((46, "#B5432A", "THU", "11", "holiday"), (310, "#10302F", "SAT", "13", "weekend"))) + '</svg>')

PUENTES_JS = r"""<script>(function(){
var D=%DATOS%,Y=%ANIO%,MAX=%MAX%,W=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
function $(i){return document.getElementById(i)}
function t(iso){var p=iso.split('-');return Date.UTC(+p[0],+p[1]-1,+p[2])/864e5}
function iso(n){return new Date(n*864e5).toISOString().slice(0,10)}
function dw(n){return new Date(n*864e5).getUTCDay()}
function f(n){return new Intl.DateTimeFormat('en-US',{weekday:'short',month:'short',day:'numeric',timeZone:'UTC'}).format(new Date(n*864e5))}
function cand(F,desde,hasta){var o=[];function L(n){var w=dw(n);return w===0||w===6||F[n]!==undefined}
 for(var a=desde;a<=hasta;a++){if(!L(a)||(a!==desde&&L(a-1)))continue;var k=0,d=a,h=false;
  while(k<=MAX){if(L(d)){var w=dw(d);h=h||(w>0&&w<6);if(!L(d+1)&&h&&d-a>=2)o.push([a,d,d-a+1,k])}else k++;d++}}return o}
function plan(c,N){c=c.slice().sort(function(x,y){return x[1]-y[1]||x[0]-y[0]});var M=[[]],n,i;for(n=0;n<=N;n++)M[0].push([0,[]]);
 for(i=0;i<c.length;i++){var x=c[i],j=i;while(j>0&&c[j-1][1]>=x[0])j--;var r=M[i].slice();
  for(n=x[3];n<=N;n++){var v=M[j][n-x[3]][0]+x[2]*10000-x[3]*100-1;if(v>r[n][0])r[n]=[v,M[j][n-x[3]][1].concat(i)]}M.push(r)}
 return M[c.length][N][1].map(function(i){return c[i]})}
function calc(k,N,desde){var F={},d=D[k].d;for(var i in d)F[t(i)]=d[i];return {F:F,P:plan(cand(F,Math.max(t(Y+'-01-01'),desde||0),t(Y+'-12-31')),N)}}
if(typeof window==='undefined'){module.exports=calc;return}
var sp=$('p-lugar'),sd=$('p-dias'),R;
function porZona(){var z='';try{z=Intl.DateTimeFormat().resolvedOptions().timeZone||''}catch(e){}
 return {'Europe/London':'uk-england-and-wales','Europe/Belfast':'uk-northern-ireland','America/Toronto':'ca-ontario','America/Vancouver':'ca-british-columbia','America/Edmonton':'ca-alberta','America/Regina':'ca-saskatchewan','America/Winnipeg':'ca-manitoba','America/Halifax':'ca-nova-scotia','America/Moncton':'ca-new-brunswick','America/St_Johns':'ca-newfoundland-and-labrador','America/Whitehorse':'ca-yukon','America/Yellowknife':'ca-northwest-territories','America/Iqaluit':'ca-nunavut'}[z]||'us'}
function nombres(b){var o=[];for(var d=b[0];d<=b[1];d++){var w=dw(d);if(R.F[d]!==undefined&&w>0&&w<6&&o.indexOf(R.F[d])<0)o.push(R.F[d])}return o.join(' + ')}
function pinta(){var k=sp.value,N=+sd.value,a=new Date(),h=Date.UTC(a.getFullYear(),a.getMonth(),a.getDate())/864e5;R=calc(k,N,h);
 $('p-ln').textContent=sp.options[sp.selectedIndex].text;$('p-dn').textContent=sd.options[sd.selectedIndex].text;
 var ul=$('p-lista'),T=0,U=0;ul.textContent='';
 R.P.forEach(function(b){T+=b[2];U+=b[3];var li=document.createElement('li'),x=document.createElement('div'),e=document.createElement('h3'),q=document.createElement('p');
  e.textContent=nombres(b);var pide=[];var g=document.createElement('div');g.className='pd';
  for(var d=b[0];d<=b[1];d++){var s=document.createElement('span'),i=document.createElement('i'),w=dw(d),fe=R.F[d]!==undefined;i.textContent=W[w];s.appendChild(i);s.appendChild(document.createTextNode(+iso(d).slice(8)));
   if(fe)s.className='f';else if(w>0&&w<6){s.className='v';pide.push(d)}g.appendChild(s)}
  q.textContent=f(b[0])+' to '+f(b[1]);var q2=document.createElement('p');q2.textContent=b[3]?'Take '+(b[3]<3?pide.map(f).join(' and '):b[3]+' days'):'No leave needed';
  x.appendChild(e);x.appendChild(q);x.appendChild(q2);var c=document.createElement('div');c.className='pz';c.textContent=b[2];var m=document.createElement('small');m.textContent='days off';c.appendChild(m);
  li.appendChild(x);li.appendChild(g);li.appendChild(c);ul.appendChild(li)});
 $('p-n').innerHTML='With <b>'+U+' day'+(U===1?'':'s')+' of leave</b> you get <b>'+T+' days off</b>, in '+R.P.length+' breaks of three days or more.';
 $('p-link').href=D[k].u;$('p-link').textContent='Every '+D[k].c+' holiday, with sources';
 try{localStorage.setItem('hoy-lugar',k)}catch(e){}
 try{history.replaceState(null,'','?in='+k+'&days='+N+location.hash)}catch(e){}}
var q=location.search,ql=(q.match(/[?&]in=([a-z-]+)/)||[])[1],qd=(q.match(/[?&]days=(\d+)/)||[])[1],g='';try{g=localStorage.getItem('hoy-lugar')||''}catch(e){}
sp.value=D[ql]?ql:(D[g]?g:porZona());if(!sp.value)sp.value='us';if(qd){sd.value=qd;if(!sd.value)sd.value='10'}
sp.addEventListener('change',pinta);sd.addEventListener('change',pinta);
$('p-ics').addEventListener('click',function(){var z=function(n){return iso(n).replace(/-/g,'')},o='BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Calendar Today//Long weekends//EN\r\n';
 R.P.forEach(function(b){o+='BEGIN:VEVENT\r\nUID:'+z(b[0])+'-'+sp.value+'@calendartoday\r\nDTSTAMP:'+z(b[0])+'T000000Z\r\nDTSTART;VALUE=DATE:'+z(b[0])+'\r\nDTEND;VALUE=DATE:'+z(b[1]+1)+'\r\nSUMMARY:'+b[2]+' days off: '+nombres(b).replace(/[,;]/g,'')+'\r\nEND:VEVENT\r\n'});
 var l=document.createElement('a');l.href=URL.createObjectURL(new Blob([o+'END:VCALENDAR\r\n'],{type:'text/calendar'}));l.download='long-weekends-'+Y+'.ics';l.click();setTimeout(function(){URL.revokeObjectURL(l.href)},1e3)});
pinta()})();</script>"""


def _puentes_lista_html(plan, fest):
    """El mismo dibujo que hace PUENTES_JS, para que la página se lea sin JavaScript."""
    D, M = L["dias"], L["meses"]
    c = lambda d: f"{D[d.weekday()][:3]}, {M[d.month - 1][:3]} {d.day}"
    out = ""
    for a, b, total, k in plan:
        ds = [a + timedelta(days=i) for i in range(total)]
        nombres = list(dict.fromkeys(fest[d] for d in ds if d in fest and d.weekday() < 5))
        pedir = [d for d in ds if d.weekday() < 5 and d not in fest]
        cel = "".join(f'<span{" class=\"f\"" if d in fest else (" class=\"v\"" if d.weekday() < 5 else "")}><i>{D[d.weekday()][:3]}</i>{d.day}</span>' for d in ds)
        pide = f"Take {' and '.join(c(d) for d in pedir) if k < 3 else f'{k} days'}" if k else "No leave needed"
        out += (f'<li><div><h3>{esc(" + ".join(nombres))}</h3><p>{c(a)} to {c(b)}</p><p>{pide}</p></div><div class="pd">{cel}</div>'
                f'<div class="pz">{total}<small>days off</small></div></li>')
    return out


def generar_puentes(cfg, args, salida_raiz):
    """/long-weekends/: qué días pedir en cada estado, provincia o nación para juntar más días libres, y la comparación entre todos."""
    set_idioma("en")
    u = rutas(cfg, args)
    base = f"{u['en_root']}/long-weekends"
    salida = (salida_raiz if u["separado"] else salida_raiz / "en") / "long-weekends"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    # Desde octubre, el año siguiente; si faltan listas oficiales de los estados, se queda en el actual hasta que estén.
    for y in ([hoy.year + 1] if hoy.month >= 10 else []) + [hoy.year]:
        ini, fin = date(y, 1, 1), date(y, 12, 31)
        datos = {k: v for k, v in _hoy_datos(u, ini).items() if sum(i.startswith(str(y)) for i in v["d"]) >= 5}
        if len(datos) >= 60:
            break
    D, M = L["dias"], L["meses"]
    c = lambda d: f"{D[d.weekday()][:3]}, {M[d.month - 1][:3]} {d.day}"
    y_ = lambda lst: lst[0] if len(lst) == 1 else ", ".join(lst[:-1]) + " and " + lst[-1]
    nombre = lambda k: {"us": "US federal employees", "us-banks": "US banks"}.get(k, "Canada (federal)" if k == "ca-federal" else datos[k]["c"])
    fest, cand, res = {}, {}, {}
    for k, v in datos.items():
        fest[k] = {date.fromisoformat(i): x[0] for i, x in v["d"].items()}
        cand[k] = puentes_candidatos(fest[k], ini, fin)
        gratis = [x for x in cand[k] if x[3] == 0]
        mejor5 = max((x for x in cand[k] if x[3] <= 5), key=lambda x: (x[2], -x[3], -x[0].toordinal()))
        res[k] = (sum(1 for d in fest[k] if d.year == y and d.weekday() < 5), len(gratis), mejor5, sum(x[2] for x in puentes_plan(cand[k], 10)))
    plan = puentes_plan([x for x in cand["us"] if x[0] >= hoy], 10)
    total, usados = sum(x[2] for x in plan), sum(x[3] for x in plan)
    grupos = {"us": "United States", "ca": "Canada", "uk": "United Kingdom"}
    opciones = "".join(f'<optgroup label="{gn}">' + "".join(f'<option value="{k}"{" selected" if k == "us" else ""}>{esc(nombre(k))}</option>' for k, v in datos.items() if v["g"] == g) + "</optgroup>"
                       for g, gn in grupos.items())
    dias_op = "".join(f'<option value="{n}"{" selected" if n == 10 else ""}>{n} {"day" if n == 1 else "days"}</option>' for n in [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25])
    hero = (f'<section class="w pp"><div><h1>Long weekend planner {y}</h1>'
            f'<form class="pp-q" action="#" onsubmit="return false">I follow the calendar of <label class="pp-l" for="p-lugar"><span id="p-ln">US federal employees</span><select id="p-lugar" aria-label="Place">{opciones}</select></label>'
            f' and I have <label class="pp-l" for="p-dias"><span id="p-dn">10 days</span><select id="p-dias" aria-label="Days of leave">{dias_op}</select></label> of leave.</form>'
            f'<p class="pp-n" id="p-n" aria-live="polite">With <b>{usados} days of leave</b> you get <b>{total} days off</b>, in {len(plan)} breaks of three days or more.</p></div>{PUENTES_SVG}</section>')
    lista = (f'<section class="w ps"><h2>The days to ask for in {y}</h2><p>The plan picks the combination that gives the most days off for the leave you have. Change the place or the days above and it is worked out again.</p>'
             f'<div class="pk"><span>Weekend</span><span class="f">Holiday</span><span class="v">Leave to ask for</span></div><ul class="pl" id="p-lista">{_puentes_lista_html(plan, fest["us"])}</ul>'
             f'<p class="pb"><button type="button" id="p-ics">Add this plan to my calendar</button></p><p style="margin-top:14px"><a id="p-link" href="{datos["us"]["u"]}">Every US federal holiday, with sources</a></p></section>')
    # Comparación entre todos los lugares (dato propio, calculado con las listas de cada página)
    por10 = sorted(res, key=lambda k: (-res[k][3], nombre(k)))
    lug = [k for k in res if k not in ("us", "us-banks", "ca-federal")]
    mas = max(res[k][3] for k in lug)
    menos = min(res[k][3] for k in lug)
    empate = lambda n: [nombre(k) for k in sorted(lug, key=nombre) if res[k][3] == n]
    corto = lambda xs: y_(xs) if len(xs) <= 6 else f"{len(xs)} places"
    filas = "".join(f'<tr><th scope="row"><a href="{datos[k]["u"]}">{esc(nombre(k))}</a></th><td>{res[k][0]}</td><td>{res[k][1]}</td>'
                    f'<td>{res[k][2][2]} days<br><small>{c(res[k][2][0])} to {c(res[k][2][1])}, {res[k][2][3]} of leave</small></td><td>{res[k][3]}</td></tr>' for k in por10)
    semana = {i: [] for i in range(5)}
    for d, nm in sorted(fest["us"].items()):
        if d.year == y and d.weekday() < 5:
            semana[d.weekday()].append(nm)
    jueves = semana[3]
    comp = (CSS_TXT + f'<section class="txt"><h2>Who gets the most out of 10 days of leave in {y}</h2>'
            f'<p>We ran the same calculation for {len(res)} calendars. With 10 days of leave, {esc(corto(empate(mas)))} {"reaches" if len(empate(mas)) == 1 else "reach"} {mas} days off in breaks of three days or more. '
            f'At the other end, {esc(corto(empate(menos)))} {"gets" if len(empate(menos)) == 1 else "get"} {menos}. The gap comes from the number of holidays and, above all, from where they fall in the week.</p>'
            f'<div class="txt-t"><table><thead><tr><th scope="col">Calendar</th><th scope="col">Weekday holidays</th><th scope="col">Long weekends without leave</th><th scope="col">Longest break with up to 5 days</th><th scope="col">Days off with 10 days</th></tr></thead><tbody>{filas}</tbody></table></div></section>')
    texto = ('<section class="txt"><h2>How to read a holiday calendar</h2>'
             '<ul><li><b>Monday or Friday holidays</b> give three days without asking for anything. Four more days of leave, the rest of that week, make nine.</li>'
             '<li><b>Tuesday or Thursday holidays</b> are the best trade: one day of leave gives four days off.</li>'
             '<li><b>Wednesday holidays</b> need two days for a break of five. They are worth it when nobody else in the team wants them.</li>'
             '<li><b>Two holidays close together</b> beat everything else, because the same leave joins both. Christmas and New Year is the usual case, and Easter in the UK.</li></ul>'
             + (f'<p>On the US federal calendar for {y}, {esc(y_(jueves))} {"falls" if len(jueves) == 1 else "fall"} on a Thursday, so {"that is" if len(jueves) == 1 else "those are"} the first {"Friday" if len(jueves) == 1 else "Fridays"} to ask for.</p>' if jueves else "")
             + '</section><section class="txt"><h2>Before you book</h2>'
             '<ul><li><b>US states:</b> the dates are the days when state offices close. Private companies choose their own holidays, so compare the list with your employer’s.</li>'
             '<li><b>Canada:</b> a holiday that falls on a weekend may give you another day off that depends on the employer. It is not counted here, so your real total can be higher.</li>'
             '<li><b>UK:</b> many employers take bank holidays out of the 28 days of leave. Subtract them before you choose your number.</li>'
             '<li><b>Shifts:</b> the planner assumes that you work Monday to Friday.</li></ul></section>')
    faq = [("How does the planner choose the days?",
            f"It lists every stretch of days off that contains a weekday holiday and needs up to {PUENTES_MAX} days of leave, then finds the combination with the most days off for your number of days. If two combinations tie, it keeps the one that uses less leave."),
           (f"How many long weekends are there in {y} without using leave?",
            f"US federal employees have {res['us'][1]}. By state, the number goes from {min(res[k][1] for k in lug if k.startswith('us-'))} to {max(res[k][1] for k in lug if k.startswith('us-'))}; in Canada, from {min(res[k][1] for k in lug if k.startswith('ca-'))} to {max(res[k][1] for k in lug if k.startswith('ca-'))}."),
           (f"What is the longest break with five days of leave in {y}?",
            f"On the US federal calendar, {res['us'][2][2]} days: {c(res['us'][2][0])} to {c(res['us'][2][1])}, with {res['us'][2][3]} days of leave."),
           ("Can I share my plan?", "Yes. The address of the page changes with your choices, so a copied link opens the same place and the same number of days. Nothing you choose is sent to us: the calculation runs in your browser.")]
    fuentes = ('<div class="fuentes"><h2>Where the dates come from</h2><p>The same lists as the rest of the site, each with its law or official schedule: '
               f'<a href="{u["en_root"]}/us-federal-holidays/">US federal</a>, <a href="{u["en_root"]}/us-state-holidays/">US states</a>, <a href="{u["en_root"]}/statutory-holidays/">Canada</a> and <a href="{u["en_root"]}/uk-bank-holidays/">UK</a>. '
               f'<a href="{u["en_root"]}/how-we-verify-dates/">How we verify dates</a>.</p><p style="margin-top:10px">Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p></div>')
    js_datos = {k: {"c": v["c"], "u": v["u"], "d": {i: x[0] for i, x in v["d"].items()}} for k, v in datos.items()}
    js = (PUENTES_JS.replace("%DATOS%", json.dumps(js_datos, ensure_ascii=False, separators=(",", ":"))).replace("%ANIO%", str(y)).replace("%MAX%", str(PUENTES_MAX)))
    main_html = (hero + f'<div class="papel">{lista}<div class="w cuerpo"><div>{texto}</div><div>{faq_html(faq)}{fuentes}</div></div>'
                 f'<div class="w" style="padding-bottom:72px;position:relative;z-index:1">{comp}</div></div>' + js)
    titulo = f"Long Weekend Planner {y}: Which Days to Take Off (US, Canada, UK)"
    desc = f"Choose your state, province or nation and your days of leave, and see which days to ask for in {y}. With 10 days, US federal employees get {res['us'][3]} days off."
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Long weekend planner", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebApplication", "name": f"Long weekend planner {y}", "url": f"{base}/", "applicationCategory": "UtilitiesApplication",
                  "operatingSystem": "Any", "inLanguage": "en", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_PUENTES, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq, None,
                                              extra_head=CSS_PUENTES, pagina_web=pagina_web), encoding="utf-8")
    print(f"Planificador de puentes {y}: 1 página, {len(datos)} calendarios")
    return [[f"{base}/", hoy.isoformat()]]


NYSE_NAVIDAD = {"2026-12-24": "Closes 1 p.m.", "2026-12-25": "Closed", "2026-12-31": "Open", "2027-01-01": "Closed",
                "2027-12-24": "Closed", "2027-12-31": "Open"}  # calendario NYSE 2026-2028


def generar_navidad(cfg, args, salida_raiz):
    set_idioma("en")
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/christmas-holidays"
    salida = raiz_en / "christmas-holidays"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "America/New_York")
    y = hoy.year if hoy >= date(hoy.year, 1, 8) else hoy.year - 1
    dias = [date(y, 12, 24) + timedelta(days=k) for k in range(12)]
    datos = _hoy_datos(u, min(hoy, date(y, 12, 23)))
    M, Dn = L["meses"], L["dias"]
    larga_c = lambda d: f"{Dn[d.weekday()]}, {M[d.month - 1]} {d.day}"
    corta = lambda d: f"{Dn[d.weekday()][:3]}, {M[d.month - 1][:3]} {d.day}"
    y_ = lambda lst: lst[0] if len(lst) == 1 else ", ".join(lst[:-1]) + " and " + lst[-1]
    estados = [(k, v) for k, v in datos.items() if k.startswith("us-") and k != "us-banks"]
    provs = [(k, v) for k, v in datos.items() if k.startswith("ca-")]
    uks = [(k, v) for k, v in datos.items() if k.startswith("uk-")]

    def fila(d):
        iso = d.isoformat()
        finde = d.weekday() >= 5
        fed = datos["us"]["d"].get(iso)
        ban = datos["us-banks"]["d"].get(iso)
        bolsa = "Weekend" if finde else NYSE_NAVIDAD.get(iso, "Closed" if fed else "Open")
        est = [v["c"] for _, v in estados if iso in v["d"]]
        uk = [v["c"] for _, v in uks if iso in v["d"]]
        ca = [v["c"] for _, v in provs if iso in v["d"]]
        nombre = (fed or ban or next((v["d"][iso] for _, v in uks if iso in v["d"]), None) or next((v["d"][iso] for _, v in provs if iso in v["d"]), None) or [""])[0]
        if not nombre:
            nombre = {(12, 24): "Christmas Eve", (12, 31): "New Year's Eve"}.get((d.month, d.day), "")
        celda = lambda x, si="Closed", no="Open": (f"<b>{si}</b>" if x else ("Weekend" if finde else no))
        uk_txt = "<b>All UK</b>" if len(uk) == len(uks) else ("<b>" + esc(", ".join(uk)) + "</b>" if uk else ("Weekend" if finde else "Working day"))
        ca_txt = ("<b>Every province</b>" if len(ca) >= len(provs) - 1 else
                  ("<b>" + esc(", ".join(c_ if c_ != "Canada federal" else "Federal" for c_ in ca)) + "</b>" if ca else ("Weekend" if finde else "Working day")))
        est_txt = (f"<b>All {len(estados)}</b>" if len(est) == len(estados) else (f"<b>{len(est)} of {len(estados)}</b><small>{esc(', '.join(est))}</small>" if est else ("Weekend" if finde else "Open")))
        bolsa_txt = f"<b>{bolsa}</b>" if bolsa not in ("Open", "Weekend") else bolsa
        return (f'<tr{" class=\"fin\"" if finde else ""}><th scope="row">{esc(corta(d))}<small>{esc(nombre)}</small></th><td>{celda(fed)}</td><td>{celda(ban)}</td>'
                f'<td>{bolsa_txt}</td><td>{est_txt}</td><td>{uk_txt}</td><td>{ca_txt}</td></tr>')

    tabla = ('<div class="res-t"><table class="nv"><thead><tr><th>Day</th><th>US federal offices</th><th>US banks</th><th>Stock market</th>'
             '<th>State offices (50 states)</th><th>UK bank holiday</th><th>Canada stat holiday</th></tr></thead><tbody>'
             + "".join(fila(d) for d in dias) + "</tbody></table></div>")
    # Respuestas cortas, calculadas con los mismos datos
    d24, d26, d28, d31, e2, e4 = date(y, 12, 24), date(y, 12, 26), date(y, 12, 28), date(y, 12, 31), date(y + 1, 1, 2), date(y + 1, 1, 4)
    est24 = [v["c"] for _, v in estados if d24.isoformat() in v["d"]]
    est26 = [v["c"] for _, v in estados if d26.isoformat() in v["d"]]
    _e1 = date(y + 1, 1, 1)
    _mlk = _e1 + timedelta(days=(0 - _e1.weekday()) % 7 + 14)  # tercer lunes de enero
    est_mlk = [v["c"] for _, v in estados if _mlk.isoformat() in v["d"]]
    ca26 = [v["c"] for _, v in provs if d26.isoformat() in v["d"]]
    uk_box = next((date.fromisoformat(i) for i, x in datos["uk-england-and-wales"]["d"].items() if "Boxing" in x[0] and i.startswith(str(y))), None)
    sc2 = next((date.fromisoformat(i) for i, x in datos["uk-scotland"]["d"].items() if "2nd January" in x[0] and i.startswith(str(y + 1))), None)
    nyse24 = NYSE_NAVIDAD.get(d24.isoformat())
    orden24 = FED_ORDEN.get(d24.isoformat())
    faq = [
        (f"Is Christmas Eve, {larga_c(d24)}, {y}, a public holiday?",
         "It is not a federal holiday in the United States, a bank holiday in the UK or a statutory holiday in Canada. "
         + (f"State offices close {_estados_txt(est24, [v['c'] for _, v in estados if v['c'] not in est24])}. " if est24 else "")
         + (f"In {y} federal offices are closed too, because the President gave employees the day off by executive order." if orden24 else
            "In some years the President gives federal employees the day off by executive order, usually announced in December.")),
        ("Are banks and the stock market open on Christmas Eve?",
         "Banks that follow the Federal Reserve schedule are open, although each bank sets its own branch hours and many close early. "
         + (f"The New York Stock Exchange and Nasdaq close early, at 1 p.m. Eastern, on {larga_c(d24)}." if nyse24 == "Closes 1 p.m." else
            ("The New York Stock Exchange and Nasdaq are closed that day." if nyse24 == "Closed" else ""))),
        (f"Is December 26, {y}, a holiday?",
         ("Boxing Day falls on a " + Dn[d26.weekday()] + f" in {y}. " if d26.weekday() >= 5 else "")
         + (f"In the UK the bank holiday is {larga_c(uk_box)}. " if uk_box else "")
         + (f"In Canada it is a statutory holiday only in {y_([c_ if c_ != 'Canada federal' else 'federally regulated workplaces' for c_ in ca26])}. " if ca26 else "")
         + "It is not a US federal holiday" + (f"; state offices close {_estados_txt(est26, [v['c'] for _, v in estados if v['c'] not in est26])}." if est26 else ".")),
        (f"Is December 28, {y}, a bank holiday?",
         (f"Yes in the UK: it is the substitute day for Boxing Day, which falls on a {Dn[d26.weekday()]}. Banks and many businesses close in England, Wales, Scotland and Northern Ireland."
          if uk_box == d28 else "No. It is a regular working day in the US, the UK and Canada.")),
        (f"Is New Year's Eve, {larga_c(d31)}, a holiday?",
         "No. It is not a public holiday in the US, the UK or Canada, and the stock market follows its normal schedule. "
         "Many offices close early, but that is up to each employer."),
        ("Is the post office open on Christmas Eve and New Year's Eve?",
         "U.S. Postal Service offices are closed on Christmas Day and New Year's Day, both federal holidays. On Christmas Eve and New Year's Eve they are open, "
         "though some offices shorten their hours, so check your local office."),
        (f"Is January 2, {y + 1}, a holiday?",
         (f"Only in Scotland, where 2 January is a bank holiday. In {y + 1} it falls on a {Dn[e2.weekday()]}, so the day off is {larga_c(sc2)}." if sc2 and sc2 != e2 else
          ("Only in Scotland, where 2 January is a bank holiday." if sc2 else "No, except in Scotland when it falls on a weekday."))),
        (f"What is the next US holiday after New Year's Day {y + 1}?",
         f"Martin Luther King Jr. Day, on {larga_c(_mlk)}. It is a federal holiday: federal offices, banks and the stock market are closed. "
         + (f"State offices close {_estados_txt(est_mlk, [v['c'] for _, v in estados if v['c'] not in est_mlk])}." if est_mlk else "")),
    ]
    fuentes = (f'<div class="fuentes"><h2>Sources</h2><ul>'
               f'<li><a href="https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/" rel="nofollow noopener">OPM: federal holidays</a></li>'
               f'<li><a href="https://www.federalreserve.gov/aboutthefed/k8.htm" rel="nofollow noopener">Federal Reserve: holidays observed (K.8)</a></li>'
               + (f'<li><a href="{orden24[1]}" rel="nofollow noopener">Federal Register: executive order closing federal offices on December 24, {y}</a></li>' if orden24 else "") +
               f'<li><a href="https://www.nyse.com/markets/hours-calendars" rel="nofollow noopener">NYSE: holidays and trading hours</a></li>'
               f'<li><a href="https://www.gov.uk/bank-holidays" rel="nofollow noopener">GOV.UK: bank holidays</a></li>'
               f'<li>State and provincial laws listed on each <a href="{u["en_root"]}/us-state-holidays/">state</a> and <a href="{u["en_root"]}/statutory-holidays/">province</a> page.</li></ul>'
               f'<p>Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p></div>')
    css = ('<style>.nv{min-width:880px}.nv th small,.nv td small{display:block;font-size:12.5px;color:var(--suave);font-weight:400;white-space:normal;max-width:190px}'
           '.nv tr.fin{opacity:.72}.nv td,.nv th{vertical-align:top}.nv b{font-weight:600;color:var(--acento)}'
           '.nv-a{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:18px 0 0;padding:0;list-style:none}'
           '.nv-a li{background:#fff;border-top:4px solid var(--acento);padding:12px 14px;border-radius:3px;font-size:15px;line-height:1.45}.nv-a li b{display:block;font-family:var(--serif);font-size:19px;font-weight:400;margin-bottom:4px}</style>')
    rapidas = [
        ("Christmas Eve", f"{corta(d24)}: " + ("not a legal holiday, but federal offices are closed by executive order." if orden24 else "not a federal, UK or Canadian holiday.") + (f" State offices close in {len(est24)} of the 50 states." if est24 else "")),
        ("Christmas Day", f"{corta(date(y, 12, 25))}: holiday in the US, UK and Canada. Banks and markets closed."),
        ("Boxing Day", (f"UK bank holiday on {corta(uk_box)}." if uk_box else "UK bank holiday.") + (" Falls on a weekend in " + str(y) + "." if d26.weekday() >= 5 else "")),
        ("New Year's Eve", f"{corta(d31)}: not a holiday. Markets open as usual."),
        ("New Year's Day", f"{corta(date(y + 1, 1, 1))}: holiday in the US, UK and Canada."),
    ]
    hero = (f'<section class="w heroe"><h1 class="num">Christmas and New Year holidays {y}</h1>'
            f'<p class="detalle respuesta">Which days from Christmas Eve to January 4 are public holidays in the US, the UK and Canada, and what is open: '
            f'federal offices, banks, the stock market and state offices.</p>'
            f'<ul class="nv-a">' + "".join(f"<li><b>{esc(a)}</b>{esc(b)}</li>" for a, b in rapidas) + '</ul></section>')
    cuerpo = (f'<div class="papel"><div class="w hx"><section><h2>Day by day, {esc(corta(dias[0]))} to {esc(corta(dias[-1]))}</h2>'
              f'<p>Bold means closed or a holiday. Weekend days are shaded. State offices cover all 50 states; '
              f'private employers and schools set their own schedules.</p>{tabla}</section></div>'
              f'<div class="w cuerpo"><div>{faq_html(faq)}</div><div>{fuentes}'
              f'<section><h2>More</h2><ul><li><a href="{u["en_base"]}/christmas/">Christmas countdown</a></li><li><a href="{u["en_base"]}/new-year/">New Year countdown</a></li>'
              f'<li><a href="{u["en_base"]}/mlk-day/">Next: MLK Day, {esc(corta(_mlk))}</a></li><li><a href="{u["en_root"]}/is-today-a-holiday/">Is today a holiday?</a></li><li><a href="{u["en_root"]}/uk-bank-holidays/">UK bank holidays</a></li></ul></section></div></div></div>')
    titulo = f"Christmas & New Year Holidays {y}: Is Dec 24, 26 or 31 a Holiday? (US, UK, Canada)"
    desc = (f"Day by day from Christmas Eve to Jan 4: US federal offices, banks, the stock market, state offices, UK bank holidays "
            f"and Canadian stat holidays. Christmas Eve and New Year's Eve are not public holidays.")
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Christmas and New Year holidays", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en", "dateModified": hoy.isoformat(), "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_HOY, titulo, desc, f"{base}/", {"cielo": "", "main": hero + cuerpo}, miga, faq, None,
                                              extra_head=CSS_HOY + _US_CSS + css, pagina_web=pagina_web), encoding="utf-8")
    print("Navidad y Año Nuevo: 1 página")
    return [[f"{base}/", hoy.isoformat()]]


def generar_navidad_es(cfg, args, salida_raiz):
    """¿Es festivo el 24, 26 o 31 de diciembre? Del 24-dic al 6-ene, por comunidad (BOE)."""
    set_idioma("es")
    u = rutas(cfg, args)
    sitio = u["sitio"]
    base = f"{sitio}/festivos-navidad"
    salida = salida_raiz / "festivos-navidad"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": sitio, "base": u["es_base"], "base_es": u["es_base"], "rutas": u, "assets": u["es_base"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "Europe/Madrid")
    y = hoy.year if hoy >= date(hoy.year, 1, 8) else hoy.year - 1
    dias = [date(y, 12, 24) + timedelta(days=k) for k in range(14)]
    datos = _hoy_datos_es(sitio, min(hoy, date(y, 12, 23)))
    M, Dn = L["meses"], L["dias"]
    larga_c = lambda d: f"{Dn[d.weekday()]} {d.day} de {M[d.month - 1]}"
    may = lambda t: t[:1].upper() + t[1:]
    y_ = lambda lst: lst[0] if len(lst) == 1 else ", ".join(lst[:-1]) + " y " + lst[-1]
    regs = [(k, v) for k, v in datos.items() if k != "es" and not v.get("i")]
    nombres_dia = {(12, 24): "Nochebuena", (12, 31): "Nochevieja"}

    def donde(d):
        iso = d.isoformat()
        lug = [v for _, v in regs if iso in v["d"]]
        nm = next((v["d"][iso][0] for v in lug), nombres_dia.get((d.month, d.day), ""))
        return lug, nm

    filas = ""
    for d in dias:
        lug, nm = donde(d)
        finde = d.weekday() >= 5
        if len(lug) == len(regs):
            dn = "<b>Toda España</b>"
        elif lug:
            dn = "<b>" + ", ".join(f'<a href="{v["u"]}">{esc(v["c"])}</a>' for v in lug) + "</b>"
        else:
            dn = "Domingo" if d.weekday() == 6 else ("Sábado (no es festivo)" if d.weekday() == 5 else "No es festivo en ninguna comunidad")
        filas += (f'<tr{" class=\"fin\"" if finde else ""}><th scope="row">{esc(may(larga_c(d)))}</th><td>{esc(nm)}</td><td>{dn}</td></tr>')
    tabla = ('<div class="res-t"><table class="nv"><thead><tr><th>Día</th><th>Qué se celebra</th><th>Festivo en</th></tr></thead><tbody>' + filas + "</tbody></table></div>")
    d24, d25, d26, d31, e1, e6 = date(y, 12, 24), date(y, 12, 25), date(y, 12, 26), date(y, 12, 31), date(y + 1, 1, 1), date(y + 1, 1, 6)
    l26, n26 = donde(d26)
    l6, n6 = donde(e6)
    l24, _ = donde(d24)
    l31, _ = donde(d31)
    rapidas = [
        ("Nochebuena", f"{may(larga_c(d24))}: " + ("no es festivo en ninguna comunidad." if not l24 else "festivo en " + y_([v['c'] for v in l24]) + ".")),
        ("Navidad", f"{may(larga_c(d25))}: festivo en toda España."),
        ("San Esteban", f"{may(larga_c(d26))}: " + ("festivo solo en " + y_([v['c'] for v in l26]) + "." if l26 else "no es festivo.")),
        ("Nochevieja", f"{may(larga_c(d31))}: " + ("no es festivo." if not l31 else "festivo en " + y_([v['c'] for v in l31]) + ".")),
        ("Año Nuevo", f"{may(larga_c(e1))}: festivo en toda España."),
        ("Reyes", f"{may(larga_c(e6))}: " + ("festivo en toda España." if len(l6) == len(regs) else ("festivo en " + str(len(l6)) + " comunidades." if l6 else "sin datos todavía."))),
    ]
    faq = [
        (f"¿Es festivo el 24 de diciembre de {y}?",
         "No. Nochebuena no es fiesta laboral en ninguna comunidad según el BOE. Algunos convenios colectivos y empresas dan la tarde o el día libre, pero depende de cada uno."),
        (f"¿Es festivo el 26 de diciembre de {y}?",
         (f"Solo en {y_([v['c'] for v in l26])}, que celebran {n26}." if l26 else "No en ninguna comunidad.")
         + (f" En {y} cae en {Dn[d26.weekday()]}." if d26.weekday() >= 5 else "")),
        (f"¿Es festivo el 31 de diciembre de {y}?",
         "No. Nochevieja es día laborable en toda España. Como el 24, algunos convenios lo dan libre."),
        (f"¿Es festivo el 6 de enero de {y + 1}?",
         ("Sí, el Día de Reyes (" + n6 + ") es festivo en toda España." if len(l6) == len(regs) else
          (f"Es festivo en {len(l6)} comunidades." if l6 else "Todavía no está publicado."))
         + f" En {y + 1} cae en {Dn[e6.weekday()]}."),
        ("¿Hay puente en Navidad?",
         f"Navidad cae en {Dn[d25.weekday()]} y Año Nuevo en {Dn[e1.weekday()]}"
         + (", así que los dos dan un fin de semana de tres días sin pedir vacaciones." if d25.weekday() == 4 and e1.weekday() == 4 else ".")
         + f" Reyes cae en {Dn[e6.weekday()]}."),
        ("¿Y las fiestas locales?",
         f'Algún municipio tiene una de sus dos fiestas locales en estas fechas. Están en el <a href="{sitio}/">calendario laboral</a> de cada ciudad.'),
    ]
    css = ('<style>.res-t .nv{min-width:0}.nv td,.nv th{vertical-align:top;white-space:normal}.nv b{font-weight:600}.nv tr.fin{opacity:.72}'
           '.nv-a{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0 0;padding:0;list-style:none}'
           '.nv-a li{background:#fff;border-top:4px solid var(--acento);padding:12px 14px;border-radius:3px;font-size:15px;line-height:1.45}.nv-a li b{display:block;font-family:var(--serif);font-size:19px;font-weight:400;margin-bottom:4px}</style>')
    hero = (f'<section class="w heroe"><h1 class="num">Festivos de Navidad {y}</h1>'
            f'<p class="detalle respuesta">Qué días del 24 de diciembre al 6 de enero son festivos en España y en qué comunidades, con los datos del BOE.</p>'
            f'<ul class="nv-a">' + "".join(f"<li><b>{esc(a)}</b>{esc(b)}</li>" for a, b in rapidas) + "</ul></section>")
    fuentes = (f'<div class="fuentes"><h2>Fuentes</h2><ul>'
               f'<li><a href="https://www.boe.es/diario_boe/txt.php?id=BOE-A-2025-21667" rel="nofollow noopener">BOE: fiestas laborales de 2026</a></li>'
               f'<li><a href="https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-21254" rel="nofollow noopener">BOE: fiestas laborales de 2027</a></li></ul>'
               f'<p>Página actualizada el <time datetime="{hoy.isoformat()}">{larga_c(hoy)} de {hoy.year}</time>.</p></div>')
    cuerpo = (f'<div class="papel"><div class="w hx"><section><h2>Día por día</h2><p>Fiestas nacionales y autonómicas. No incluye las fiestas locales de cada municipio.</p>{tabla}</section></div>'
              f'<div class="w cuerpo"><div>{faq_html(faq)}</div><div>{fuentes}<section><h2>Más</h2><ul>'
              f'<li><a href="{sitio}/hoy-es-festivo/">¿Hoy es festivo?</a></li><li><a href="{u["es_base"]}/navidad/">Cuenta regresiva para Navidad</a></li>'
              f'<li><a href="{u["es_base"]}/ano-nuevo/">Cuenta regresiva para Año Nuevo</a></li><li><a href="{u["es_base"]}/dia-de-reyes/">Cuenta regresiva para Reyes</a></li>'
              f'<li><a href="{sitio}/">Calendario laboral 2027</a></li></ul></section></div></div></div>')
    titulo = f"¿Es festivo el 24, 26 y 31 de diciembre? Festivos de Navidad {y} por comunidad"
    desc = (f"Nochebuena y Nochevieja no son festivos. El 25 de diciembre y el 1 de enero, sí en toda España; San Esteban solo en "
            + (y_([v['c'] for v in l26]) if l26 else "algunas comunidades") + ". Día por día hasta Reyes.")
    miga = [(L["marca_inicio"], f"{sitio}/"), ("Festivos de Navidad", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "es", "dateModified": hoy.isoformat(), "description": desc}
    (salida / "index.html").write_text(pagina(ctx, TEMA_HOY, titulo, desc, f"{base}/", {"cielo": "", "main": hero + cuerpo}, miga, faq, None,
                                              extra_head=CSS_HOY + _US_CSS + css, pagina_web=pagina_web), encoding="utf-8")
    print("Festivos de Navidad (España): 1 página")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Reino Unido: bank holidays por nación (datos oficiales de GOV.UK) ----------
TEMA_UK = {"fondo": "#EEF2FA", "texto": "#141B33", "suave": "#4A5573", "acento": "#C8102E", "suelo": "#DCE3F2", "fuente": "serif"}
UK_NACIONES = [
    {"slug": "england-and-wales", "clave": "england-and-wales", "nombre": "England and Wales", "corto": "E&W", "en": "in England and Wales"},
    {"slug": "scotland", "clave": "scotland", "nombre": "Scotland", "corto": "Scot", "en": "in Scotland"},
    {"slug": "northern-ireland", "clave": "northern-ireland", "nombre": "Northern Ireland", "corto": "NI", "en": "in Northern Ireland"},
]
UK_FUENTE = "https://www.gov.uk/bank-holidays.json"


def _uk_datos():
    """JSON oficial de GOV.UK. En GitHub Actions se lee en vivo y se guarda; si falla, queda la copia del repositorio."""
    archivo = L["datos"] / "uk.json"
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    if os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            import urllib.request
            with urllib.request.urlopen(urllib.request.Request(UK_FUENTE, headers={"User-Agent": "calendartoday-bot"}), timeout=20) as r:
                vivo = json.loads(r.read().decode("utf-8"))
            if all(n["clave"] in vivo and vivo[n["clave"]].get("events") for n in UK_NACIONES):
                for n in UK_NACIONES:
                    datos[n["clave"]] = vivo[n["clave"]]
                datos["revisado"] = date.today().isoformat()
                print("UK: datos leídos en vivo de GOV.UK")
        except Exception as e:
            print(f"UK: GOV.UK no respondió ({e}); uso la copia guardada")
    return datos


def _uk_larga(f):
    return f"{L['dias'][f.weekday()]} {f.day} {L['meses'][f.month - 1]} {f.year}"


def _uk_nombre(e):
    return e["title"] + (" (substitute day)" if "substitute" in (e.get("notes") or "").lower() else "")


def _uk_comparar_html(n, eventos, anio, url_n, corta):
    """En qué fechas del año no coincide esta nación con cada una de las otras dos."""
    aqui = {f: nm for nm, f, _ in eventos[n["clave"]] if f.year == anio}
    txt = lambda ds: "; ".join(f"{nm.replace(' (substitute day)', '')}, {corta(f)}" for f, nm in sorted(ds.items())) or "None"
    filas = ""
    for k in UK_NACIONES:
        if k is not n:
            alla = {f: nm for nm, f, _ in eventos[k["clave"]] if f.year == anio}
            filas += (f'<tr><th scope="row"><a href="{url_n(k)}">{esc(k["nombre"])}</a></th><td>{esc(txt({f: x for f, x in aqui.items() if f not in alla}))}</td>'
                      f'<td>{esc(txt({f: x for f, x in alla.items() if f not in aqui}))}</td></tr>')
    return (CSS_TXT + f'<section class="txt"><h2>Where {esc(n["nombre"])} and the rest differ in {anio}</h2><div class="txt-t"><table><thead><tr><th scope="col">Compared with</th>'
            f'<th scope="col">Holiday only here</th><th scope="col">Holiday only there</th></tr></thead><tbody>{filas}</tbody></table></div></section>')


def generar_uk(cfg, args, salida_raiz):
    """Páginas 'UK bank holidays': portada y una por nación (sitio en inglés)."""
    global _ESTILO_FECHA
    set_idioma("en")
    _ESTILO_FECHA = "uk"
    u = rutas(cfg, args)
    datos = _uk_datos()
    revisado = date.fromisoformat(datos["revisado"])
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    base = f"{u['en_root']}/uk-bank-holidays"
    salida = raiz_en / "uk-bank-holidays"
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    hoy = _hoy(args, "Europe/London")
    inicio = (L["marca_inicio"], f"{u['en_base']}/")
    url_n = lambda n: f"{base}/{n['slug']}/"
    eventos = {n["clave"]: sorted(((_uk_nombre(e), date.fromisoformat(e["date"]), e["title"]) for e in datos[n["clave"]]["events"]), key=lambda r: r[1])
               for n in UK_NACIONES}
    anios = sorted({f.year for evs in eventos.values() for _, f, _ in evs if f.year >= hoy.year})[:2]
    anios_txt = " and ".join(str(a) for a in anios)
    corta = lambda d: f"{L['dias'][d.weekday()]} {d.day} {L['meses'][d.month - 1]}"
    urls, resumen = [], []
    for n in UK_NACIONES:
        evs = eventos[n["clave"]]
        prox = next(((nm, f) for nm, f, _ in evs if f >= hoy), None)
        if not prox:
            continue
        dias = (prox[1] - hoy).days
        por_anio = {y: [(nm, f) for nm, f, _ in evs if f.year == y] for y in anios}
        resumen.append((n, prox, por_anio))
        cont = contenido_lugar("uk", n["slug"], anios)
        cc = lambda d: f"{L['dias'][d.weekday()][:3]} {d.day} {L['meses'][d.month - 1][:3]}"
        titulo = f"Bank Holidays {n['nombre']} {anios_txt}: Next Is {prox[0].replace(' (substitute day)', '')}, {cc(prox[1])}"
        h1 = f"Bank holidays {n['en']} {anios_txt}"
        respuesta = (f"{n['nombre']} {'have' if ' and ' in n['nombre'] else 'has'} " + " and ".join(f"{len(por_anio[y])} bank holidays in {y}" for y in anios)
                     + ", as listed by GOV.UK. When one falls on a weekend, a substitute weekday is given.")
        siguientes = [(nm, f) for nm, f, _ in evs if f >= hoy]
        extras = hitos_html(siguientes[:3], hoy)
        destino = salida / n["slug"]
        destino.mkdir(parents=True)
        todas = [(nm, f) for y in anios for nm, f in por_anio[y]]
        (destino / "bank-holidays.ics").write_text(_ca_ics(f"Bank holidays {n['en']}", todas, url_n(n)), encoding="utf-8")
        hero = heroe(h1, dias, respuesta, extras, f"{url_n(n)}bank-holidays.ics", taco_html(prox[1], prox[0])).replace("Add to my calendar", "Add all to my calendar")
        hero = hero.replace('<p class="num"', f'<p class="ca-sig">Next: <b>{esc(prox[0])}</b>, {esc(_uk_larga(prox[1]))}</p><p class="num"', 1)
        tablas = ""
        for y in anios:
            filas = "".join(f'<tr{" class=\"pasado\"" if f < hoy else (" class=\"prox\"" if f == prox[1] else "")}><td>{esc(nm)}</td><td>{esc(_uk_larga(f))}</td></tr>'
                            for nm, f in por_anio[y])
            tablas += (f'<section class="ca-anio"><h2>Bank holidays {esc(n["en"])} {y}</h2><table class="ca-t"><thead><tr><th>Bank holiday</th><th>Date</th></tr></thead>'
                       f'<tbody>{filas}</tbody></table></section>')
        y_img = anio_imprimible(hoy) if anio_imprimible(hoy) in anios else anios[-1]
        marcas = [{"fecha": f, "nombre": nm} for nm, f in por_anio[y_img]]
        fig, head_img, obj_img = IMP.hoja(
            destino, url_n(n), f"bank-holidays-{n['slug']}-{y_img}-calendar", familia="uk", anio=y_img, etiqueta="Bank holidays", lugar=n["nombre"],
            marcas=marcas, cifra=len(marcas), cifra_txt="bank holidays", fuente="Source: GOV.UK bank holidays data (Open Government Licence).",
            alt=f"Bank holidays {n['en']} {y_img} calendar to print, with all {len(marcas)} bank holidays marked",
            titulo_fig=f"Printable bank holidays calendar {y_img}, {n['nombre']}")
        tablas += fig
        hasta = hoy + timedelta(days=365)
        puentes = _ca_puentes([(nm, f) for nm, f, _ in evs], hoy, hasta)
        filas_p = "".join(f'<tr><td>{esc(nm)}<small>{esc(corta(a))} to {esc(corta(b))}</small></td><td>{tot} days</td>'
                          f'<td>{esc(" and ".join(corta(d) for d in pd)) if pd else "None"}</td></tr>' for nm, a, b, tot, pd in puentes)
        puentes_html = (f'<section class="ca-anio"><h2>Long weekends {esc(n["en"])} in the next 12 months</h2><table class="ca-t"><thead><tr><th>Long weekend</th>'
                        f'<th>Days off</th><th>Annual leave to book</th></tr></thead><tbody>{filas_p}</tbody></table><p style="margin-top:8px;font-size:14px;color:var(--suave)">'
                        f'Annual leave days are a suggestion to join the bank holiday to the weekend; whether you get them depends on your employer. '
                        f'<a href="{u["en_root"]}/long-weekends/?in=uk-{n["slug"]}">Plan your year with your own days of leave</a>.</p></section>') if puentes else ""
        subs = [(nm, f) for y in anios for nm, f in por_anio[y] if "substitute" in nm]
        ultimo = anios[-1]
        faq = [(f"How many bank holidays are there {n['en']} in {ultimo}?",
                f"There are {len(por_anio[ultimo])}: " + "; ".join(f"{nm} ({corta(f)})" for nm, f in por_anio[ultimo]) + "."),
               (f"When is the next bank holiday {n['en']}?",
                f"{prox[0]}, on {_uk_larga(prox[1])}" + ("." if dias <= 0 else f", {dias_txt(dias)} from {_uk_larga(hoy)}.")),
               *([(f"Which bank holidays {n['en']} move to a substitute day?",
                   "; ".join(f"{nm.replace(' (substitute day)', '')} moves to {corta(f)} {f.year}" for nm, f in subs) + ".")] if subs else []),
               *[tuple(x) for x in cont["faq"]]]
        if n["slug"] == "scotland":
            faq.insert(2, ("Is Easter Monday a bank holiday in Scotland?",
                           "No. Scotland has Good Friday but not Easter Monday, and its summer bank holiday is the first Monday in August, not the last."))
        if n["slug"] == "northern-ireland":
            faq.insert(2, ("Which bank holidays are only in Northern Ireland?",
                           "St Patrick’s Day (17 March) and the Battle of the Boyne, also called Orangemen’s Day (12 July, or the next weekday when it falls on a weekend)."))
        otras = lista_html([fila(url_n(k), k["nombre"], "Bank holidays", "") for k in UK_NACIONES if k is not n])
        fuentes_n = "".join(f'<li><a href="{x}" rel="nofollow noopener">{esc(t)}</a></li>' for t, x in cont["fuentes"])
        main_html = (hero + f'<div class="papel"><div class="w cuerpo"><div>{tablas}{puentes_html}</div><div>{secciones_html(cont, u["en_root"])}{_uk_comparar_html(n, eventos, anios[-1], url_n, corta)}{faq_html(faq)}'
                     f'<div class="fuentes"><h2>Sources and updates</h2><ul><li><a href="https://www.gov.uk/bank-holidays" rel="nofollow noopener">GOV.UK: UK bank holidays</a></li>'
                     f'<li><a href="https://www.gov.uk/holiday-entitlement-rights/bank-holidays" rel="nofollow noopener">GOV.UK: Holiday entitlement, bank holidays</a></li>{fuentes_n}</ul>'
                     f'<p>Dates from the official GOV.UK bank holidays data (Open Government Licence), checked on {_uk_larga(revisado)}. '
                     f'Page updated on <time datetime="{hoy.isoformat()}">{_uk_larga(hoy)}</time>.</p></div>'
                     f'<section><h2>Other UK nations</h2>{otras}</section></div></div></div>')
        miga = [inicio, ("UK bank holidays", f"{base}/"), (n["nombre"], url_n(n))]
        desc = f"Next: {prox[0]}, {_uk_larga(prox[1])}. {respuesta} Full list, substitute days, long weekends and a calendar file."
        pagina_web = con_imagen({"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": url_n(n), "inLanguage": "en-GB",
                                 "dateModified": hoy.isoformat(), "description": desc}, obj_img)
        (destino / "index.html").write_text(pagina(ctx, TEMA_UK, titulo, desc, url_n(n), {"cielo": "", "main": main_html}, miga, faq,
                                                   prox[1], extra_head=CSS_CA + head_img, pagina_web=pagina_web), encoding="utf-8")
        urls.append([url_n(n), hoy.isoformat()])

    # Portada: Reino Unido entero
    prox_uk = min((p for _, p, _ in resumen), key=lambda p: p[1])
    comunes = [(nm, f) for nm, f, _ in eventos["england-and-wales"] if f >= hoy and all(f in {g for _, g, _ in eventos[k["clave"]]} for k in UK_NACIONES)]
    prox_todos = comunes[0] if comunes else prox_uk
    dias = (prox_todos[1] - hoy).days
    ultimo = anios[-1]
    cuentas = {r[0]["slug"]: len(r[2][ultimo]) for r in resumen}
    respuesta = (f"Each UK nation has its own list. In {ultimo} England and Wales have {cuentas['england-and-wales']} bank holidays, "
                 f"Scotland {cuentas['scotland']} and Northern Ireland {cuentas['northern-ireland']}. "
                 f"The next bank holiday in all of the UK is {prox_todos[0]}, {_uk_larga(prox_todos[1])}.")
    h1 = f"UK bank holidays {anios_txt}"
    titulo = (f"UK Bank Holidays {anios_txt}: Next Is {prox_todos[0]}, "
              f"{L['dias'][prox_todos[1].weekday()][:3]} {prox_todos[1].day} {L['meses'][prox_todos[1].month - 1][:3]}")
    filas_n = lista_html([fila(url_n(r[0]), r[0]["nombre"], f"Next: {r[1][0]}, {corta(r[1][1])}", f"{len(r[2][ultimo])} in {ultimo}") for r in resumen])
    fechas_ult = sorted({(f, nm.replace(" (substitute day)", "")) for r in resumen for nm, f in r[2][ultimo]})
    cab = "".join(f'<th scope="col"><a href="{url_n(r[0])}">{esc(r[0]["corto"])}</a></th>' for r in resumen)
    cuerpo_m = ""
    for f, nm in fechas_ult:
        celdas = "".join('<td class="si">✓</td>' if f in {g for _, g in r[2][ultimo]} else "<td>·</td>" for r in resumen)
        cuerpo_m += f'<tr><th scope="row">{esc(nm)}<small style="display:block;font-weight:400;color:var(--suave)">{esc(corta(f))}</small></th>{celdas}</tr>'
    matriz = (f'<section><h2>Which bank holidays apply where in {ultimo}</h2><div class="ca-m"><table><thead><tr><th>Bank holiday</th>{cab}</tr></thead>'
              f'<tbody>{cuerpo_m}</tbody></table></div></section>')
    faq = [("How many bank holidays are there in the UK?",
            f"It depends on the nation. In {ultimo}: England and Wales {cuentas['england-and-wales']}, Scotland {cuentas['scotland']} and Northern Ireland {cuentas['northern-ireland']}."),
           ("Which bank holidays are the same in all of the UK?",
            "New Year’s Day, Good Friday, the Early May and Spring bank holidays, Christmas Day and Boxing Day, or their substitute days."),
           ("Is Easter Monday a bank holiday in Scotland?", "No. Scotland has Good Friday, 2 January and St Andrew’s Day instead, and its summer bank holiday is in early August."),
           ("Where does this data come from?", "From the official GOV.UK bank holidays data, published under the Open Government Licence and read again every day.")]
    main_html = (f'<section class="w heroe con-taco"><div class="heroe-t"><h1>{esc(h1)}</h1><p class="num" id="num">{esc(prox_todos[0])} in <b>{dias_txt(dias)}</b></p>'
                 f'<p class="detalle respuesta">{esc(respuesta)}</p><p class="aviso" id="aviso"></p></div>{taco_html(prox_todos[1], prox_todos[0])}</section>'
                 f'<div class="papel"><div class="w cuerpo"><div><section><h2>Choose your nation</h2>{filas_n}</section></div>'
                 f'<div>{faq_html(faq)}<div class="fuentes"><h2>Sources and updates</h2><p><a href="https://www.gov.uk/bank-holidays" rel="nofollow noopener">GOV.UK bank holidays</a>, '
                 f'checked on {_uk_larga(revisado)}.</p></div></div></div>'
                 f'<div class="w" style="padding-bottom:72px;position:relative;z-index:1">{matriz}{secciones_html(contenido_en("uk-bank-holidays", "portadas"), u["en_root"])}</div></div>')
    miga = [inicio, ("UK bank holidays", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-GB",
                  "dateModified": hoy.isoformat(), "description": respuesta}
    (salida / "index.html").write_text(pagina(ctx, TEMA_UK, titulo, respuesta, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              extra_head=CSS_CA, pagina_web=pagina_web), encoding="utf-8")
    urls.insert(0, [f"{base}/", hoy.isoformat()])
    _ESTILO_FECHA = None
    print(f"UK: {len(urls)} páginas en {salida}")
    return urls


MARCA_EN = ".sitio-en-generado"


# ---------- Luna llena en inglés (12 dic 2026): /full-moon-calendar/ ----------
TEMA_LUNA = {"fondo": "#121A3D", "texto": "#F2EEE2", "suave": "#AEB8DA", "acento": "#F2C36B", "suelo": "#1C2654", "fuente": "serif"}
_LUNA_NOMBRES = ["Wolf Moon", "Snow Moon", "Worm Moon", "Pink Moon", "Flower Moon", "Strawberry Moon",
                 "Buck Moon", "Sturgeon Moon", "Corn Moon", "Hunter's Moon", "Beaver Moon", "Cold Moon"]
_LUNA_FASES = ["New moon", "First quarter", "Full moon", "Last quarter"]
_LUNA_DIAS_CORTOS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
_LUNA_ZONAS = [("ET", "America/New_York"), ("CT", "America/Chicago"), ("MT", "America/Denver"), ("PT", "America/Los_Angeles"), ("UK", "Europe/London")]


def _luna_nombres(llenas, tz):
    """Nombre tradicional de cada luna llena (instante UTC -> nombre), por el mes en la hora de tz.
    Harvest Moon: la llena más cercana al equinoccio de septiembre; si cae en octubre, la de septiembre es Corn Moon
    y la de octubre Harvest Moon, y Hunter's Moon pasa a la siguiente. Segunda llena de un mes: Blue Moon."""
    out, vistos = {}, {}
    for dt in llenas:
        loc = dt.astimezone(tz)
        clave = (loc.year, loc.month)
        vistos[clave] = vistos.get(clave, 0) + 1
        out[dt] = "Blue Moon" if vistos[clave] > 1 else _LUNA_NOMBRES[loc.month - 1]
    for y in sorted({d.astimezone(tz).year for d in llenas}):
        equinoccio = datetime(y, 9, 22, 18, tzinfo=ZoneInfo("UTC"))  # suficiente para decidir la más cercana
        candidatas = [d for d in llenas if abs((d - equinoccio).total_seconds()) < 20 * 86400]
        if not candidatas:
            continue
        harvest = min(candidatas, key=lambda d: abs((d - equinoccio).total_seconds()))
        siguiente = next((d for d in llenas if d > harvest), None)
        out[harvest] = "Harvest Moon"
        if siguiente is not None:
            out[siguiente] = "Hunter's Moon"
    return out


def generar_luna_en(cfg, args, salida_raiz):
    set_idioma("en")
    sys.path.insert(0, str(RAIZ / "scripts"))
    import luna as LN  # fases del USNO guardadas en data/luna/ (las mismas del calendario lunar de México)
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    slug = "full-moon-calendar"
    base = f"{u['en_root']}/{slug}"
    salida = raiz_en / slug
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    ET = ZoneInfo("America/New_York")
    hoy = date.fromisoformat(args.hoy) if args.hoy else datetime.now(ET).date()
    y_tabla = hoy.year + (1 if hoy.month == 12 else 0)  # en diciembre la tabla ya es la del año siguiente
    eventos, origen = LN.fases_rango(hoy.year - 1, y_tabla + 1)
    llenas = [dt for dt, f in eventos if f == 2]
    nombres = _luna_nombres(llenas, ET)
    M, D = L["meses"], L["dias"]
    corta = lambda d: f"{D[d.weekday()][:3]}, {M[d.month - 1][:3]} {d.day}"

    def hora(dt, tz):
        t = dt.astimezone(tz)
        return f"{t.hour % 12 or 12}:{t.minute:02d} {'a.m.' if t.hour < 12 else 'p.m.'}"

    proximas = [dt for dt in llenas if dt.astimezone(ET).date() >= hoy]
    p0 = proximas[0]
    f0 = p0.astimezone(ET).date()
    f0_uk = p0.astimezone(ZoneInfo("Europe/London"))
    dias = (f0 - hoy).days
    uk_txt = (f"{hora(p0, ZoneInfo('Europe/London'))} {f0_uk.strftime('%Z')} on {corta(f0_uk.date())}" if f0_uk.date() != f0
              else f"{hora(p0, ZoneInfo('Europe/London'))} in the UK")
    sig = proximas[1]
    respuesta = (f"The next full moon is the {nombres[p0]} on {larga(f0)}, at {hora(p0, ET)} ET ({uk_txt}). "
                 f"The one after is the {nombres[sig]} on {M[sig.astimezone(ET).month - 1]} {sig.astimezone(ET).day}.")
    hitos = hitos_html([(nombres[d], d.astimezone(ET).date()) for d in proximas[:4]], hoy)
    # luna de hoy (mediodía ET), con los mismos dibujos que el calendario lunar en español
    def dia_et(d):
        return LN.A.iluminacion(datetime(d.year, d.month, d.day, 12, tzinfo=ET).astimezone(ZoneInfo("UTC")))

    por_dia = {}
    for dt, f in eventos:
        por_dia.setdefault(dt.astimezone(ET).date(), []).append(f)

    def nombre_fase(d):
        k, crece = dia_et(d)
        if por_dia.get(d):
            return _LUNA_FASES[por_dia[d][0]], k, crece
        if k < 0.02:
            return "New moon", k, crece
        if k > 0.98:
            return "Full moon", k, crece
        return ("Waxing " if crece else "Waning ") + ("crescent" if k < 0.5 else "gibbous"), k, crece

    hoy_nombre, hoy_k, hoy_crece = nombre_fase(hoy)
    gran = (f'<div class="lunag" aria-hidden="true">{LN.luna_svg(hoy_k, hoy_crece, 210, "lu")}'
            f'<p><b>Tonight</b>{esc(hoy_nombre)}, {round(hoy_k * 100)}% lit</p></div>')
    hero = heroe("When is the next full moon?", dias, respuesta, hitos, f"{base}/full-moons.ics", gran)
    hero = hero.replace('<p class="reloj">', f'<p class="ln-hoy">Today, {esc(larga(hoy))}: <b>{esc(hoy_nombre.lower())}</b>, {round(hoy_k * 100)}% of the Moon lit '
                        f'({"growing" if hoy_crece else "shrinking"} each night).</p><p class="reloj">', 1)

    # rejilla del mes en curso, día a día
    p_mes = date(hoy.year, hoy.month, 1)
    n_dias = (date(hoy.year + (hoy.month == 12), hoy.month % 12 + 1, 1) - p_mes).days
    celdas = "".join(f'<li class="cab7" aria-hidden="true">{d}</li>' for d in _LUNA_DIAS_CORTOS)
    celdas += "".join('<li class="v" aria-hidden="true"></li>' for _ in range((p_mes.weekday() + 1) % 7))
    for i in range(n_dias):
        d = p_mes + timedelta(days=i)
        nom, k, cr = nombre_fase(d)
        ev = por_dia.get(d)
        clase = "d" + (" ev" if ev else "") + (" hoy" if d == hoy else "")
        celdas += (f'<li class="{clase}" title="{M[d.month - 1]} {d.day}: {esc(nom)}, {round(k * 100)}% lit"><b>{d.day}</b>'
                   f'{LN.luna_svg(k, cr)}<small>{round(k * 100)}%</small><em>{esc(_LUNA_FASES[ev[0]]) if ev else ""}</em></li>')
    rejilla = (f'<section class="ca-anio"><h2>Moon phases this month: {M[hoy.month - 1]} {hoy.year}</h2><div class="ln-mes"><ol>{celdas}</ol></div>'
               '<p class="ln-nota">Each moon shows the lit part at noon US Eastern time. Highlighted days have a main phase.</p></section>')

    # almanaque del año: 12 filas x 31 días (el script dibuja cada luna, como en la versión en español)
    filas_a = []
    for m in range(1, 13):
        tds = []
        for d_ in range(1, 32):
            try:
                fd = date(y_tabla, m, d_)
            except ValueError:
                tds.append("<td></td>")
                continue
            nom, k, cr = nombre_fase(fd)
            tds.append(f'<td{" class=ev" if por_dia.get(fd) else ""} title="{M[m - 1]} {d_}: {esc(nom)}" data-k="{LN.cod(k, cr)}"></td>')
        filas_a.append(f'<tr><th scope="row">{M[m - 1][:3]}</th>{"".join(tds)}</tr>')
    almanaque = (f'<section class="ca-anio"><h2>{y_tabla} at a glance</h2><p class="ln-nota" style="margin:0 0 10px">One row per month, one moon per day. The glowing ones are new moon, quarters and full moon.</p>'
                 f'<div class="ln-anio" role="region" aria-label="Moon phases {y_tabla}, day by day" tabindex="0"><table><thead><tr><th></th>'
                 + "".join(f"<th>{d_}</th>" for d_ in range(1, 32)) + f'</tr></thead><tbody>{"".join(filas_a)}</tbody></table></div></section>')
    ics_ev = [(f"Full moon ({nombres[d]})", d.astimezone(ET).date()) for d in proximas[:15]]
    (salida / "full-moons.ics").write_text(_ca_ics("Full moons (US Eastern time)", ics_ev, f"{base}/"), encoding="utf-8")

    # tabla de lunas llenas: lo que queda del año en curso (en diciembre) más el año de la tabla
    filas_ll = [d for d in llenas if d.astimezone(ET).date() >= date(hoy.year, hoy.month, 1) and d.astimezone(ET).year <= y_tabla]
    cab = "".join(f"<th>{z}</th>" for z, _ in _LUNA_ZONAS)
    filas = "".join(
        f'<tr{" class=pasada" if d.astimezone(ET).date() < hoy else ""}><th scope="row">{LN.luna_svg(1, True)} {esc(nombres[d])}</th><td>{esc(corta(d.astimezone(ET).date()))}, {d.astimezone(ET).year}</td>'
        + "".join(f"<td>{esc(hora(d, ZoneInfo(tz)))}" + (f" <small>({esc(corta(d.astimezone(ZoneInfo(tz)).date()))})</small>" if d.astimezone(ZoneInfo(tz)).date() != d.astimezone(ET).date() else "") + "</td>" for _, tz in _LUNA_ZONAS)
        + "</tr>" for d in filas_ll)
    del_anio = [d for d in llenas if d.astimezone(ET).year == y_tabla]
    azules = [d for d in del_anio if nombres[d] == "Blue Moon"]
    tabla = (f'<section class="ca-anio"><h2>Full moon calendar {y_tabla}</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Name</th><th>Date (ET)</th>{cab}</tr></thead>'
             f'<tbody>{filas}</tbody></table></div><p class="ln-nota">Times are the exact instant of full moon from the US Naval Observatory. A date in brackets means it falls on a different calendar day in that time zone.</p></section>')

    # fases del año, mes a mes
    fx = {}
    for dt, f in eventos:
        loc = dt.astimezone(ET)
        if loc.year == y_tabla:
            fx.setdefault(loc.month, {}).setdefault(f, []).append(loc.date())
    filas_f = "".join(f'<tr><th scope="row">{M[m - 1]}</th>' + "".join(
        "<td>" + ", ".join(str(x.day) for x in fx.get(m, {}).get(q, [])) + "</td>" for q in range(4)) + "</tr>" for m in range(1, 13))
    fases = (f'<section class="ca-anio"><h2>Moon phases {y_tabla}, month by month</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Month</th>'
             + "".join(f"<th>{n}</th>" for n in _LUNA_FASES) + f'</tr></thead><tbody>{filas_f}</tbody></table></div>'
             '<p class="ln-nota">Day of the month in US Eastern time.</p></section>')

    nombres_html = ('<section><h2>Why each full moon has a name</h2><p>The names come from North American and Old English traditions popularized by farmers’ almanacs: '
                    'Wolf Moon in January, Snow Moon in February, Worm Moon in March, Pink Moon in April, Flower Moon in May, Strawberry Moon in June, Buck Moon in July, '
                    'Sturgeon Moon in August, Corn Moon in September, Hunter’s Moon in October, Beaver Moon in November and Cold Moon in December.</p>'
                    '<p>The Harvest Moon is the full moon closest to the September equinox, so in some years it falls in October. A Blue Moon is the second full moon in one calendar month.</p></section>')
    n_ll = len(del_anio)
    azul_txt = (f"Yes: the Blue Moon on {larga(azules[0].astimezone(ET).date())}." if azules else f"No. {y_tabla} has one full moon in each month, so there is no monthly Blue Moon.")
    faq = [("When is the next full moon?", respuesta),
           (f"How many full moons are there in {y_tabla}?", f"{n_ll}, from the {nombres[del_anio[0]]} on {M[del_anio[0].astimezone(ET).month - 1]} {del_anio[0].astimezone(ET).day} to the {nombres[del_anio[-1]]} on {M[del_anio[-1].astimezone(ET).month - 1]} {del_anio[-1].astimezone(ET).day} (US Eastern time)."),
           (f"Is there a Blue Moon in {y_tabla}?", azul_txt),
           ("Why do some calendars show a different date?",
            "Full moon is a single instant for the whole planet. When it happens late in the evening in the US, it is already the next day in the UK and Europe, so calendars made for different time zones can be one day apart."),
           ("Does the full moon look full the night before and after?",
            "Yes. The Moon is more than 97% lit for about a day on each side of full moon, so it looks full to the eye on the nights around the exact date.")]
    anios = sorted({d.astimezone(ET).year for d in filas_ll})
    calc = [y for y in anios if origen.get(y) != "usno"]
    marcas = [{"fecha": d.astimezone(ET).date(), "nombre": f"{nombres[d]}, {hora(d, ET)} ET"} for d in del_anio]
    fig, head_img, obj_img = IMP.hoja(
        salida, f"{base}/", f"full-moon-calendar-{y_tabla}", familia="luna", anio=y_tabla, etiqueta="Full moon calendar", lugar="Dates and times in Eastern Time",
        marcas=marcas, cifra=len(marcas), cifra_txt="full moons",
        fuente=("Source: US Naval Observatory moon phases." if origen.get(y_tabla) == "usno" else "Calculated with Meeus’ astronomical algorithms."),
        notas="Late-evening full moons fall on the next day in the UK and Europe.",
        alt=f"Full moon calendar {y_tabla} to print, with the {len(marcas)} full moons, their names and times marked",
        titulo_fig=f"Printable full moon calendar {y_tabla}")
    tabla += fig
    fuentes = "".join(f'<li><a href="https://aa.usno.navy.mil/api/moon/phases/year?year={y}" rel="nofollow noopener">US Naval Observatory: moon phases {y}</a></li>' for y in anios if origen.get(y) == "usno")
    fuentes += ('<li><a href="https://science.nasa.gov/moon/moon-phases/" rel="nofollow noopener">NASA: Moon phases</a></li>'
                '<li><a href="https://www.almanac.com/full-moon-names" rel="nofollow noopener">The Old Farmer’s Almanac: full moon names</a></li>')
    aviso_calc = (f"<p>{', '.join(map(str, calc))}: calculated with Jean Meeus’s algorithms until the USNO table is added.</p>" if calc else "")
    main_html = (hero + f'<div class="papel"><div class="w ssa-tabla">{rejilla}{tabla}{almanaque}{fases}</div><div class="w cuerpo"><div>{nombres_html}</div><div>{faq_html(faq)}'
                 f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul>{aviso_calc}<p>Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                 f'<p style="margin-top:10px">Season dates: <a href="{u["en_root"]}/first-day-of-winter/">first day of winter</a> and '
                 f'<a href="{u["en_root"]}/first-day-of-spring/">first day of spring</a>.</p></div></div></div></div>')
    titulo = f"Next Full Moon: {corta(f0)} ({nombres[p0]}) | Full Moon Calendar {y_tabla}"
    desc = (f"Next full moon: {nombres[p0]}, {M[f0.month - 1]} {f0.day} at {hora(p0, ET)} ET. All {n_ll} full moons of {y_tabla} with names and times for ET, PT and the UK.")
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), ("Full moon calendar", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-US",
                  "dateModified": hoy.isoformat(), "description": desc}
    estilo = ('<style>.ssa-tabla{padding-top:48px}.ssa-tabla .ca-t{width:100%}.ssa-tabla td,.ssa-tabla th{white-space:nowrap}.ssa-tabla small{color:var(--suave)}'
              '.ssa-tabla tr.pasada{opacity:.55}.ln-nota{margin-top:8px;font-size:14px;color:var(--suave)}'
              'svg.lu .o{fill:#2E386B}svg.lu .l{fill:#F2E8C9}.ca-t svg.lu{width:16px;height:16px;vertical-align:-3px;margin-right:4px}.ca-t svg.lu .o{fill:#D6DCEC}.ca-t svg.lu .l{fill:#F2C36B;stroke:#1C2654;stroke-width:.8}'
              '.lunag{flex:0 0 230px;text-align:center;margin-top:12px}.lunag svg{width:210px;height:210px;filter:drop-shadow(0 0 28px rgba(242,232,201,.3))}'
              '.lunag p{margin:10px 0 0;color:var(--suave);font-size:15px}.lunag b{display:block;color:var(--acento);font-size:12px;letter-spacing:.12em;text-transform:uppercase}'
              '.ln-hoy{color:var(--suave);font-size:16px;margin:0}.ln-hoy b{color:var(--texto)}'
              '.ln-mes{background:#121A3D;border-radius:4px;padding:18px;color:#E6EAF7}.ln-mes ol{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(7,1fr);gap:4px}'
              '.ln-mes .cab7{font-size:.72rem;text-transform:uppercase;letter-spacing:.1em;color:#AEB8DA;text-align:center;padding-bottom:4px}'
              '.ln-mes li.d{background:#1C2654;border-radius:3px;padding:6px 4px 8px;text-align:center;min-height:86px;display:flex;flex-direction:column;align-items:center;gap:3px}'
              '.ln-mes li.d>b{font-size:.85rem;align-self:flex-start;color:#C9D2F0;padding-left:2px}.ln-mes li.d svg{width:34px;height:34px}'
              '.ln-mes li.d small{font-size:.72rem;color:#AEB8DA}.ln-mes li.d em{font-style:normal;font-size:.68rem;line-height:1.15;color:#F2E8C9;font-weight:600}'
              '.ln-mes li.ev{background:#2B3670;box-shadow:inset 0 0 0 1px #F2E8C955}.ln-mes li.hoy{outline:2px solid #F2C36B;outline-offset:1px}.ln-mes li.v{background:transparent}'
              '.ln-anio{overflow-x:auto;background:#121A3D;border-radius:4px;padding:14px 14px 10px;color:#C9D2F0}.ln-anio table{border-collapse:collapse;min-width:820px;width:100%;table-layout:fixed}'
              '.ln-anio th{font-size:.78rem;font-weight:600;text-align:left;padding:0 8px 0 0;white-space:nowrap;width:40px}.ln-anio thead th{text-align:center;color:#AEB8DA;font-weight:400;padding:0 0 4px;width:auto}'
              '.ln-anio td{padding:1px;text-align:center;height:24px}.ln-anio td svg{width:22px;height:22px;display:block;margin:auto}.ln-anio td.ev svg{filter:drop-shadow(0 0 4px #F2E8C9aa)}'
              '@media (max-width:719px){.lunag{flex-basis:auto;align-self:center}.lunag svg{width:150px;height:150px}.ln-mes{padding:8px}.ln-mes ol{gap:2px}'
              '.ln-mes li.d{min-height:70px;padding:4px 1px}.ln-mes li.d svg{width:24px;height:24px}.ln-mes li.d em{font-size:.6rem}}'
              '@media (max-width:640px){.ssa-tabla td,.ssa-tabla th{padding:8px 5px;font-size:12.5px}}</style>')
    (salida / "index.html").write_text(pagina(ctx, TEMA_LUNA, titulo, desc, f"{base}/", {"cielo": "", "main": main_html}, miga, faq,
                                              f0, extra_head=CSS_CA + estilo + head_img, pagina_web=con_imagen(pagina_web, obj_img)).replace("</body>", LN.JS_ALMANAQUE + "</body>", 1), encoding="utf-8")
    print(f"Luna llena: 1 página en {slug}")
    return [[f"{base}/", hoy.isoformat()]]


# ---------- Ramadán y Eid al-Fitr 2027 (13 dic 2026): /ramadan/ ----------
# Fechas esperadas, no oficiales: dependen del avistamiento de la luna creciente. Fuentes: conjunciones del USNO
# (data/luna/usno-fases-2027.txt) y previsión del Centro Internacional de Astronomía de los EAU (Khaleej Times, 2026).
# Cada año: actualizar RAMADAN con la previsión nueva y, al anunciarse, la fecha confirmada.
RAMADAN = {
    2027: {"hijri": 1448, "inicio": date(2027, 2, 8), "eid": date(2027, 3, 9), "eid_alt": date(2027, 3, 10),
           "fuente": ("Khaleej Times: likely dates for Ramadan and Eid 2027 (International Astronomy Centre, UAE)",
                      "https://www.khaleejtimes.com/uae/ramadan-eid-al-fitr-eid-al-adha-2027-likely-dates")},
}
TEMA_RAMADAN = {"fondo": "#0F2E2A", "texto": "#F3EEDF", "suave": "#B5C9C2", "acento": "#E8B95A", "suelo": "#173F39", "fuente": "serif"}


def _ramadan_decor():
    """Cielo nocturno: estrellas fijas (semilla fija, mismo HTML en cada build), media luna y farol."""
    import random
    rnd = random.Random(1448)
    pts = [(rnd.uniform(0, 1440), rnd.uniform(0, 620)) for _ in range(160)]
    pts = [(x, y) for x, y in pts if not (x < 900 and y > 170)][:90]  # sin estrellas detrás del texto de la cuenta atrás
    est = "".join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.choice((0.7, 0.9, 1.1, 1.4, 1.8))}" opacity="{rnd.uniform(0.35, 0.95):.2f}"/>' for x, y in pts)
    brillo = "".join(f'<path d="M{x} {y - 7}L{x + 1.6} {y - 1.6}L{x + 7} {y}L{x + 1.6} {y + 1.6}L{x} {y + 7}L{x - 1.6} {y + 1.6}L{x - 7} {y}L{x - 1.6} {y - 1.6}Z"/>'
                     for x, y in ((180, 90), (620, 60), (980, 210), (1320, 120), (1060, 470), (1180, 420)))
    cielo = (f'<div class="rm-cielo" aria-hidden="true"><svg viewBox="0 0 1440 620" preserveAspectRatio="xMidYMin slice"><g fill="#FFF6DA">{est}</g>'
             f'<g fill="#E8B95A" opacity=".85">{brillo}</g></svg></div>')
    luna = ('<div class="rm-luna" aria-hidden="true"><svg viewBox="0 0 220 260"><defs><mask id="rm-m"><rect width="220" height="260" fill="#fff"/>'
            '<circle cx="138" cy="96" r="78" fill="#000"/></mask><radialGradient id="rm-g" cx=".4" cy=".4"><stop offset="0" stop-color="#FFF3C4"/>'
            '<stop offset="1" stop-color="#E8B95A"/></radialGradient></defs><circle cx="104" cy="116" r="86" fill="url(#rm-g)" mask="url(#rm-m)"/>'
            '<path d="M176 150l5 13 14 1-11 9 4 14-12-8-12 8 4-14-11-9 14-1z" fill="#FFF3C4"/>'
            '<g transform="translate(150 182)"><path d="M0 0v18" stroke="#E8B95A" stroke-width="1.5"/><path d="M-9 18h18l-3 6h-12z" fill="#E8B95A"/>'
            '<path d="M-10 24h20l-3 30h-14z" fill="#2A5A50" stroke="#E8B95A" stroke-width="2"/><ellipse cx="0" cy="39" rx="4.5" ry="8" fill="#FFD98A"/>'
            '<path d="M-7 54h14l-2 5h-10z" fill="#E8B95A"/></g></svg></div>')
    return cielo, luna


def generar_ramadan(cfg, args, salida_raiz):
    set_idioma("en")
    sys.path.insert(0, str(RAIZ / "scripts"))
    import luna as LN
    u = rutas(cfg, args)
    raiz_en = salida_raiz if u["separado"] else salida_raiz / "en"
    slug = "ramadan"
    base = f"{u['en_root']}/{slug}"
    salida = raiz_en / slug
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)
    ctx = {"sitio": u["sitio"], "base": u["en_base"], "base_es": u["es_base"], "rutas": u, "assets": u["en_assets"], "css_v": cfg["_css_v"], "zonas": {}}
    ET, UTC = ZoneInfo("America/New_York"), ZoneInfo("UTC")
    hoy = date.fromisoformat(args.hoy) if args.hoy else datetime.now(ET).date()
    y = next((k for k in sorted(RAMADAN) if RAMADAN[k]["eid_alt"] >= hoy), max(RAMADAN))
    R = RAMADAN[y]
    ini, eid, eid2 = R["inicio"], R["eid"], R["eid_alt"]
    M, D = L["meses"], L["dias"]
    corta = lambda d: f"{D[d.weekday()][:3]}, {M[d.month - 1][:3]} {d.day}"
    md = lambda d: f"{M[d.month - 1]} {d.day}"

    def hora(dt, tz):
        t = dt.astimezone(tz)
        return f"{t.hour % 12 or 12}:{t.minute:02d} {'a.m.' if t.hour < 12 else 'p.m.'}"

    eventos, origen = LN.fases_rango(y, y)
    nuevas = [dt for dt, f in eventos if f == 0]
    c_ram = max(dt for dt in nuevas if dt.date() < ini)  # conjunción que abre Ramadán
    c_shw = min(dt for dt in nuevas if dt.date() > ini + timedelta(days=20))  # conjunción que abre Shawwal
    dias_r = (eid - ini).days
    vispera = ini - timedelta(days=1)
    q27 = ini + timedelta(days=25)  # noche 27: tarde del día 26 de Ramadán
    en_curso = ini <= hoy < eid
    if hoy < ini:
        h1, objetivo, dias = f"When is Ramadan {y}?", ini, (ini - hoy).days
    elif en_curso:
        h1, objetivo, dias = f"Ramadan {y}: when is Eid al-Fitr?", eid, (eid - hoy).days
    else:
        h1, objetivo, dias = f"Eid al-Fitr {y}", eid, 0
    respuesta = (f"Ramadan {y} ({R['hijri']} AH) is expected to begin on {larga(ini)}, with the first night prayers (tarawih) on the evening of {md(vispera)}. "
                 f"Eid al-Fitr is expected on {larga(eid)}, or on {larga(eid2)} if the new crescent is not seen on the evening of {md(eid - timedelta(days=1))}. "
                 "Both dates depend on the sighting of the moon.")
    hitos = hitos_html([("Ramadan begins", ini), ("Laylat al-Qadr (27th night, evening)", q27), ("Eid al-Fitr (expected)", eid)], hoy)
    aviso = ('<p class="rm-aviso"><b>Expected dates.</b> The Islamic month begins when the new crescent moon is seen after sunset. '
             'Your mosque or national authority confirms the date on the evening before, so it can move by one day.</p>')
    cielo, luna = _ramadan_decor()
    hero = heroe(h1, dias, respuesta, hitos + aviso, f"{base}/ramadan-{y}.ics", luna)

    filas = [
        ("Crescent watch for Ramadan", f"Evening of {corta(vispera - timedelta(days=1))} or {corta(vispera)}", "If the crescent is not seen, Sha'ban completes 30 days"),
        ("First tarawih prayer", f"Evening of {corta(vispera)}", "Night prayers start the evening before the first fast"),
        ("First day of fasting (1 Ramadan)", f"{corta(ini)}, {y}", "Expected start"),
        ("Last ten nights begin", f"Evening of {corta(ini + timedelta(days=19))}", "Nights 21 to 29 or 30"),
        ("Laylat al-Qadr (27th night)", f"Evening of {corta(q27)}", "Many communities observe the 27th night; it is sought in all the odd nights"),
        ("Crescent watch for Shawwal", f"Evening of {corta(eid - timedelta(days=1))}", "Decides whether Ramadan lasts 29 or 30 days"),
        ("Eid al-Fitr (1 Shawwal)", f"{corta(eid)} or {corta(eid2)}, {y}", f"{dias_r} or {dias_r + 1} days of fasting"),
    ]
    tabla = (f'<section class="ca-anio"><h2>Ramadan {y} calendar</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Moment</th><th>Date</th><th>Note</th></tr></thead><tbody>'
             + "".join(f'<tr><th scope="row">{esc(a)}</th><td>{esc(b)}</td><td>{esc(c_)}</td></tr>' for a, b, c_ in filas)
             + '</tbody></table></div><p class="ln-nota">In the Islamic calendar the day begins at sunset, so each date starts on the evening before.</p></section>')
    luna_t = (f'<section class="ca-anio"><h2>The new moons behind the dates</h2><div class="ca-m"><table class="ca-t"><thead><tr><th>Month</th><th>New moon (UTC)</th><th>US Eastern</th><th>What it means</th></tr></thead><tbody>'
              f'<tr><th scope="row">Ramadan {R["hijri"]}</th><td>{esc(corta(c_ram.astimezone(UTC).date()))}, {esc(hora(c_ram, UTC))}</td><td>{esc(corta(c_ram.astimezone(ET).date()))}, {esc(hora(c_ram, ET))}</td>'
              f'<td>Too young to see on the evening of {esc(md(c_ram.astimezone(UTC).date()))} in most places; widely visible the next evening</td></tr>'
              f'<tr><th scope="row">Shawwal {R["hijri"]}</th><td>{esc(corta(c_shw.astimezone(UTC).date()))}, {esc(hora(c_shw, UTC))}</td><td>{esc(corta(c_shw.astimezone(ET).date()))}, {esc(hora(c_shw, ET))}</td>'
              f'<td>Hard to see on the evening of {esc(md(c_shw.astimezone(UTC).date()))}: Eid is {esc(md(eid))} if it is sighted, {esc(md(eid2))} if not</td></tr>'
              '</tbody></table></div><p class="ln-nota">New moon (conjunction) times from the US Naval Observatory. The crescent becomes visible some hours after the conjunction, depending on place and weather.</p></section>')
    explica = ('<section><h2>Why the date of Ramadan is not fixed</h2>'
               f'<p>Ramadan is the ninth month of the Islamic lunar calendar. Lunar months last 29 or 30 days, so the Islamic year is about 11 days shorter than the solar year '
               f'and Ramadan moves about 11 days earlier every year: it began in mid-February in 2026 and is expected on {md(ini)} in {y}.</p>'
               '<p>Each month starts when the thin crescent is seen in the western sky after sunset. Some countries and organizations follow a local sighting, '
               'some follow Saudi Arabia, and some use an astronomical calculation fixed in advance. That is why two mosques in the same city can start a day apart.</p></section>')
    faq = [(f"When does Ramadan {y} start?", f"It is expected to start on {larga(ini)}, the first day of fasting. The first tarawih prayer is on the evening of {larga(vispera)}. The date is confirmed by moon sighting the evening before."),
           (f"When is Eid al-Fitr {y}?", f"Eid al-Fitr is expected on {larga(eid)} if the crescent is seen on the evening of {md(eid - timedelta(days=1))}, and on {larga(eid2)} if it is not."),
           (f"How many days is Ramadan {y}?", f"{dias_r} or 30 days. A lunar month never has more than 30 days, so if the crescent is not seen after the 29th fast, Ramadan completes 30 days and Eid is the next day."),
           ("Why do countries start Ramadan on different days?", "Because they use different methods: a local sighting of the crescent, the announcement from Saudi Arabia, or an astronomical calculation. When the crescent is hard to see, these methods can differ by one day."),
           (f"When is Laylat al-Qadr {y}?", f"It is sought in the odd nights of the last ten. Many communities observe the 27th night, which is expected on the evening of {larga(q27)}."),
           ("Is Eid al-Fitr a public holiday in the US?", "It is not a federal holiday. Some school districts, including New York City public schools, close for Eid; check your district's calendar.")]
    fuentes = (f'<li><a href="{R["fuente"][1]}" rel="nofollow noopener">{esc(R["fuente"][0])}</a></li>'
               + (f'<li><a href="https://aa.usno.navy.mil/api/moon/phases/year?year={y}" rel="nofollow noopener">US Naval Observatory: moon phases {y}</a></li>' if origen.get(y) == "usno" else ""))
    main_html = (hero + f'<div class="papel"><div class="w ssa-tabla">{tabla}{luna_t}</div><div class="w cuerpo"><div>{explica}</div><div>{faq_html(faq)}'
                 f'<div class="fuentes"><h2>Sources and updates</h2><ul>{fuentes}</ul><p>The dates are a forecast and will be updated when they are announced. '
                 f'Page updated on <time datetime="{hoy.isoformat()}">{larga(hoy)}</time>.</p>'
                 f'<p style="margin-top:10px">Also: <a href="{u["en_root"]}/full-moon-calendar/">full moon calendar</a>.</p></div></div></div></div>')
    ics_ev = [(f"Ramadan {y} begins (expected, moon sighting)", ini), (f"Eid al-Fitr {y} (expected, moon sighting)", eid)]
    (salida / f"ramadan-{y}.ics").write_text(_ca_ics(f"Ramadan and Eid al-Fitr {y}", ics_ev, f"{base}/"), encoding="utf-8")
    titulo = f"Ramadan {y}: Starts {M[ini.month - 1][:3]} {ini.day}, Eid al-Fitr {M[eid.month - 1][:3]} {eid.day} (Countdown)"
    desc = (f"Ramadan {y} is expected to begin on {D[ini.weekday()]}, {md(ini)}, and Eid al-Fitr on {md(eid)} or {md(eid2)}, subject to moon sighting. "
            "Countdown, key nights and calendar file.")
    miga = [(L["marca_inicio"], f"{u['en_base']}/"), (f"Ramadan {y}", f"{base}/")]
    pagina_web = {"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "url": f"{base}/", "inLanguage": "en-US",
                  "dateModified": hoy.isoformat(), "description": desc}
    estilo = ('<style>body{background:linear-gradient(180deg,#081B2E 0,#0F2E2A 560px,#0F2E2A 100%)}'
              '.rm-cielo{position:absolute;top:0;left:0;right:0;height:620px;overflow:hidden;pointer-events:none;z-index:0}.rm-cielo svg{width:100%;height:100%}'
              '.rm-luna{flex:0 0 230px;margin-top:8px}.rm-luna svg{width:230px;height:272px;filter:drop-shadow(0 0 30px rgba(232,185,90,.35))}'
              '.heroe .hitos li{background:#15403A;border-color:rgba(232,185,90,.45)}'
              '.papel{border-top:14px solid transparent;border-image:url("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 width=%2728%27 height=%2714%27%3E%3Crect width=%2728%27 height=%2714%27 fill=%27%230F2E2A%27/%3E%3Cpath d=%27M14 1l3 3h4v4l3 3-3 3h-4l-3 3-3-3H7v-4l-3-3 3-3V4h4z%27 fill=%27%23E8B95A%27 opacity=%27.8%27/%3E%3C/svg%3E") 14 round}'
              '@media (max-width:899px){.rm-luna{flex-basis:auto;position:absolute;top:22px;right:10px;margin:0}.rm-luna svg{width:64px;height:76px}}'
              '.ssa-tabla{padding-top:48px}.ssa-tabla .ca-t{width:100%}.ssa-tabla td{white-space:normal}.ln-nota{margin-top:8px;font-size:14px;color:var(--suave)}'
              '.rm-aviso{margin:14px 0 0;padding:10px 14px;border-left:3px solid var(--acento);font-size:15px;line-height:1.45;color:var(--suave);max-width:640px}.rm-aviso b{color:var(--texto)}'
              '@media (max-width:640px){.ssa-tabla td,.ssa-tabla th{padding:8px 5px;font-size:12.5px}}</style>')
    (salida / "index.html").write_text(pagina(ctx, TEMA_RAMADAN, titulo, desc, f"{base}/", {"cielo": cielo, "main": main_html}, miga, faq,
                                              objetivo, extra_head=CSS_CA + estilo, pagina_web=pagina_web), encoding="utf-8")
    print(f"Ramadán: 1 página en {slug}")
    return [[f"{base}/", hoy.isoformat()]]


def limpiar_raiz_en(raiz):
    """La raíz del sitio en inglés se regenera entera. Por seguridad solo se vacía si la creó este script."""
    if raiz.exists() and any(raiz.iterdir()):
        if not (raiz / MARCA_EN).exists():
            raise SystemExit(f"{raiz} no está vacía y no la generó cuentas.py: no se borra nada. Usa una carpeta propia para el inglés.")
        for x in raiz.iterdir():
            if x.name in (".git", ".nojekyll", "huellas-paginas.json"):  # las huellas guardan la fecha real de cada página (scripts/fechas.py)
                continue
            shutil.rmtree(x) if x.is_dir() else x.unlink()
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / MARCA_EN).write_text("Carpeta generada por scripts/cuentas.py --idioma en. Se vacía en cada ejecución.\n", encoding="utf-8")


def sitio_propio_en(raiz, u, urls, cfg, hoy=None):
    """Archivos de un sitio independiente: CNAME, robots.txt, sitemap.xml, ads.txt, 404 y urls.json."""
    dominio = u["sitio_en"].split("://", 1)[-1]
    if not dominio.startswith(("localhost", "127.0.0.1")):
        (raiz / "CNAME").write_text(dominio + "\n", encoding="utf-8")
    filas = "".join(f"<url><loc>{esc(x)}</loc><lastmod>{m}</lastmod>{IMP.sitemap_imagen(x)}</url>" for x, m in urls)
    (raiz / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">'
                                      f'{filas}</urlset>\n', encoding="utf-8")
    if cfg.get("adsense_pub"):
        (raiz / "ads.txt").write_text(f"google.com, {cfg['adsense_pub']}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    (raiz / ".nojekyll").write_text("", encoding="utf-8")
    pag404 = re.sub(r'<link rel="canonical"[^>]*>', '<meta name="robots" content="noindex">', (raiz / "index.html").read_text(encoding="utf-8"), count=1)
    (raiz / "404.html").write_text(pag404.replace("<title>", "<title>Page not found | ", 1), encoding="utf-8")
    (raiz / "urls.json").write_text(json.dumps(urls, ensure_ascii=False, indent=0), encoding="utf-8")
    sys.path.insert(0, str(RAIZ / "scripts"))
    import geo  # robots.txt, llms.txt y JSON-LD de la portada
    geo.escribir(raiz, u["sitio_en"].rstrip("/"), "en", [x for x, _ in urls])
    if cfg.get("indexnow_key_en") or cfg.get("indexnow_key"):  # clave propia de TCT: con la compartida IndexNow devolvía 403
        k = cfg.get("indexnow_key_en") or cfg["indexnow_key"]
        (raiz / f"{k}.txt").write_text(k, encoding="utf-8")
        if os.environ.get("GITHUB_ACTIONS") == "true" and not dominio.startswith(("localhost", "127.0.0.1")):
            sys.path.insert(0, str(RAIZ / "scripts"))
            from indexnow import avisar
            # Solo las URL que cambiaron hoy según scripts/fechas.py. Mandar las 120 cada día es el "batch mode"
            # del que avisa Bing, y le enseña que nuestros avisos no significan nada (dic 2026).
            dia = (hoy or date.today()).isoformat()
            avisar(u["sitio_en"].rstrip("/"), k, [x for x, m in urls if m[:10] == dia])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true", help="generar aunque config.json tenga cuentas_activas=false")
    ap.add_argument("--sitio", help="URL base (vista previa local)")
    ap.add_argument("--hoy", help="AAAA-MM-DD (pruebas)")
    ap.add_argument("--ahora", help="Instante ISO con zona, p. ej. 2026-12-16T02:00:00+00:00 (pruebas de zonas horarias)")
    ap.add_argument("--salida", default=str(RAIZ / "docs"), help="carpeta raíz del sitio (por defecto docs/)")
    ap.add_argument("--sitio-en", dest="sitio_en", help="dominio propio del inglés (vista previa); por defecto config.json sitio_en")
    ap.add_argument("--idioma", choices=["es", "en"], help="generar solo un idioma (el repositorio del sitio en inglés usa --idioma en)")
    args = ap.parse_args()
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    raiz = Path(args.salida)
    u = rutas(cfg, args)
    idiomas = [args.idioma] if args.idioma else cfg.get("cuentas_idiomas", ["es", "en"])
    if u["separado"] and not args.idioma:
        idiomas = [l for l in idiomas if l != "en"]  # el inglés lo publica su propio repositorio
    if not cfg.get("cuentas_activas") and not args.forzar:
        if args.idioma != "en":
            for d in (raiz / "cuenta-regresiva", raiz / "en"):
                if d.exists():
                    shutil.rmtree(d)
        print("Cuentas regresivas desactivadas en config.json (cuentas_activas=false). No se genera nada.")
        return
    hoja = (PLANT / "cuentas.css").read_text(encoding="utf-8")
    cfg["_css_v"] = hashlib.sha1(hoja.encode()).hexdigest()[:8]

    def recursos(carpeta, favicon="favicon"):
        (carpeta / "cuentas.css").write_text(hoja, encoding="utf-8")
        shutil.copy(PLANT / "anton.woff2", carpeta / "anton.woff2")
        shutil.copytree(RAIZ / "plantillas/fuentes", carpeta / "fuentes", dirs_exist_ok=True)
        for f in (RAIZ / "plantillas" / favicon).iterdir():  # favicon-en = variante roja de thecalendartoday.com
            shutil.copy(f, carpeta / f.name)
        (carpeta / "contador.js").write_text(CONTADOR_JS, encoding="utf-8")

    todas = []
    if "es" in idiomas:
        todas += generar("es", cfg, args, raiz) + generar_hoy_es(cfg, args, raiz) + generar_habiles_es(cfg, args, raiz) + generar_navidad_es(cfg, args, raiz)
        recursos(raiz / "cuenta-regresiva")
    if "en" in idiomas:
        urls_en = generar("en", cfg, args, raiz) + paginas_en(cfg, args, raiz) + generar_canada(cfg, args, raiz) + generar_uk(cfg, args, raiz) + generar_us(cfg, args, raiz) + generar_ssa(cfg, args, raiz) + generar_ca_pagos(cfg, args, raiz) + generar_beneficios(cfg, args, raiz) + generar_dst(cfg, args, raiz) + generar_luna_en(cfg, args, raiz) + generar_ramadan(cfg, args, raiz) + generar_estados(cfg, args, raiz) + generar_calculadora(cfg, args, raiz) + generar_hoy(cfg, args, raiz) + generar_navidad(cfg, args, raiz) + generar_puentes(cfg, args, raiz)
        if u["separado"]:
            sys.path.insert(0, str(RAIZ / "scripts"))
            from fechas import estabilizar  # lastmod y dateModified con la fecha del último cambio real, no la del build
            dia_build = date.fromisoformat(args.hoy) if args.hoy else date.today()
            urls_en = estabilizar(raiz, u["sitio_en"], urls_en, dia_build)
            sitio_propio_en(raiz, u, urls_en, cfg, dia_build)
            recursos(raiz, "favicon-en")
            print(f"Inglés en su propio dominio ({u['sitio_en']}): {len(urls_en)} páginas en {raiz}")
        else:
            todas += urls_en
        set_idioma("es")
    if "es" in idiomas:
        (raiz / "cuenta-regresiva" / "urls.json").write_text(json.dumps(todas, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"Total: {len(todas)} páginas en el sitio en español")


if __name__ == "__main__":
    main()
