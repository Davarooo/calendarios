#!/usr/bin/env python3
"""Calendario lunar de calendariohoy.com, pensado para México.

Escribe en docs/:
  calendario-lunar/                 luna de hoy, próximas fases y enlaces (portada de la sección)
  calendario-lunar-AAAA/            año completo (año en curso y siguiente)
  calendario-lunar-AAAA/<mes>/      un mes, día a día
  calendario-lunar/urls.json        para el sitemap (lo lee scripts/sitio.py)

Datos:
  - Instantes de las fases: tabla del USNO guardada en data/luna/usno-fases-AAAA.txt.
    Si falta el año, se usa el cálculo de scripts/luna_astro.py (Meeus) y la página lo dice.
  - Iluminación diaria: cálculo (Meeus cap. 48) a las 12:00 de la hora del centro de México,
    contrastado con la tabla del USNO en tests/test_luna.py.
Se ejecuta cada día en el workflow "Publicar sitio", antes de scripts/sitio.py.
"""
import hashlib
import html
import json
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import luna_astro as A  # noqa: E402
import sitio as S  # noqa: E402

RAIZ = S.RAIZ
DOCS = S.DOCS
DATOS = RAIZ / "data" / "luna"
MX = ZoneInfo("America/Mexico_City")
HUB = "calendario-lunar"

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
FASES = ["Luna nueva", "Cuarto creciente", "Luna llena", "Cuarto menguante"]
FASES_EN = {"New Moon": 0, "First Quarter": 1, "Full Moon": 2, "Last Quarter": 3}
ZONAS = [  # Ley de los Husos Horarios en los Estados Unidos Mexicanos (DOF 28-10-2022)
    ("America/Mexico_City", "Zona Centro (CDMX, Guadalajara, Monterrey, Puebla)"),
    ("America/Cancun", "Zona Sureste (Quintana Roo)"),
    ("America/Mazatlan", "Zona Pacífico (Sinaloa, Nayarit, BCS; Sonora igual)"),
    ("America/Tijuana", "Zona Noroeste (Baja California)"),
    ("UTC", "Tiempo universal (UTC)"),
]
LADO = {True: "La parte iluminada está a la derecha y crece cada noche.", False: "La parte iluminada está a la izquierda y mengua cada noche."}
FUENTE_USNO = "https://aa.usno.navy.mil/api/moon/phases/year?year={y}"
FUENTE_ILUM = "https://aa.usno.navy.mil/data/MoonFraction"
FUENTE_LEY = "https://www.diputados.gob.mx/LeyesBiblio/ref/lhheum.htm"
FUENTE_NASA = "https://science.nasa.gov/moon/moon-phases/"


# ---------- datos ----------

def fases_usno(y):
    ruta = DATOS / f"usno-fases-{y}.txt"
    if not ruta.exists():
        return None
    out = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.startswith("#") or not linea.strip():
            continue
        d, t, *f = linea.split()
        out.append((datetime.fromisoformat(f"{d}T{t}:00+00:00"), FASES_EN[" ".join(f)]))
    return out


def fases_anio(y):
    """(lista de (instante UTC, fase), origen) del año civil y en UTC."""
    usno = fases_usno(y)
    if usno is not None:
        return usno, "usno"
    return [(dt.replace(second=0, microsecond=0) + timedelta(minutes=dt.second >= 30), f)
            for dt, f in A.fases_entre(datetime(y, 1, 1, tzinfo=timezone.utc), datetime(y + 1, 1, 1, tzinfo=timezone.utc))], "calculo"


def fases_rango(y0, y1):
    ev, origen = [], {}
    for y in range(y0, y1 + 1):
        e, o = fases_anio(y)
        ev += e
        origen[y] = o
    return ev, origen


def dia_luna(d):
    """Iluminación (0-1) y si crece, a las 12:00 hora del centro del día d."""
    return A.iluminacion(datetime(d.year, d.month, d.day, 12, tzinfo=MX).astimezone(timezone.utc))


def eventos_por_dia(eventos, tz=MX):
    out = {}
    for dt, f in eventos:
        out.setdefault(dt.astimezone(tz).date(), []).append((dt, f))
    return out


def nombre_dia(k, crece, eventos_hoy):
    if eventos_hoy:
        return FASES[eventos_hoy[0][1]]
    if k < 0.02:
        return "Luna nueva"
    if k > 0.98:
        return "Luna llena"
    if crece:
        return "Luna creciente" if k < 0.5 else "Gibosa creciente"
    return "Luna menguante" if k < 0.5 else "Gibosa menguante"


# ---------- formato ----------

def cod(k, crece):
    """Porcentaje iluminado + 1, con signo: positivo si crece (así el 0 % conserva el sentido)."""
    return (round(k * 100) + 1) * (1 if crece else -1)


def larga(d):
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def hora(dt, tz=MX):
    t = dt.astimezone(tz)
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d} {'a. m.' if t.hour < 12 else 'p. m.'}"


def t_html(dt, con_dia=True):
    """<time> con el instante UTC; el script lo reescribe en la zona elegida."""
    local = dt.astimezone(MX)
    txt = (f"{larga(local.date())}, {hora(dt)}" if con_dia else hora(dt))
    return f'<time datetime="{dt.strftime("%Y-%m-%dT%H:%MZ")}" data-t="{"dh" if con_dia else "h"}">{txt}</time>'


def luna_svg(k, crece, tam=20, clase="lu"):
    """Disco lunar con la parte iluminada (hemisferio norte: crece por la derecha)."""
    r = 9.2
    c = 10
    rx = abs(1 - 2 * k) * r
    if k < 0.005:
        luz = ""
    elif k > 0.995:
        luz = f'<circle cx="{c}" cy="{c}" r="{r}" class="l"/>'
    else:
        borde = 1 if crece else 0          # semicírculo iluminado: derecha si crece
        giba = 1 if k > 0.5 else 0          # el terminador abomba hacia la sombra si es gibosa
        term = (giba if crece else 1 - giba)
        luz = (f'<path class="l" d="M{c} {c - r:.1f}A{r} {r} 0 0 {borde} {c} {c + r:.1f}'
               f'A{rx:.2f} {r} 0 0 {term} {c} {c - r:.1f}Z"/>')
    return (f'<svg class="{clase}" viewBox="0 0 20 20" width="{tam}" height="{tam}" aria-hidden="true">'
            f'<circle cx="{c}" cy="{c}" r="{r}" class="o"/>{luz}</svg>')


def friso_uri():
    """Banda de la cabecera: las ocho fases sobre cielo nocturno (sustituye al friso de azulejos)."""
    pasos = [(0.0, True), (0.2, True), (0.5, True), (0.8, True), (1.0, True), (0.8, False), (0.5, False), (0.2, False)]
    g = []
    for i, (k, cr) in enumerate(pasos):
        s = luna_svg(k, cr).replace('class="o"', 'fill="#27305E"').replace('class="l"', 'fill="#F2E8C9"')
        s = s.replace('<svg class="lu" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">', "").replace("</svg>", "")
        g.append(f'<g transform="translate({i * 48 + 12} 12) scale(1.2)">{s}</g>')
    estrellas = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#C9D2F0" opacity=".7"/>' for x, y, r in
                        ((6, 8, .7), (40, 40, .6), (95, 6, .5), (140, 42, .7), (190, 9, .6), (238, 41, .5), (286, 7, .7), (332, 43, .6), (380, 10, .5)))
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 384 48"><rect width="384" height="48" fill="#121A3D"/>{estrellas}{"".join(g)}</svg>'
    return "data:image/svg+xml," + quote(svg, safe="=:/ ,.()-")


CSS = """
.top{background:#121A3D var(--grano)}
.top::before{background:url("@@FRISO@@") 0 0/384px 48px;box-shadow:inset 0 -3px 0 rgba(0,0,0,.3)}
.marca i{background:#F2E8C9;border-radius:50%;box-shadow:inset -7px 0 0 #27305E,0 0 0 1px rgba(255,255,255,.35)}
.ln{--noche:#121A3D;--noche2:#1C2654;--luz:#F2E8C9;--sombra:#2E386B;--plata:#AEB8DA}
.ln svg.lu .o{fill:var(--sombra)}.ln svg.lu .l{fill:var(--luz)}
.ln-cielo{background:radial-gradient(120% 140% at 85% 0,#2A3570 0,var(--noche) 55%) ,var(--noche);color:#E6EAF7;border-radius:4px;padding:28px;display:grid;grid-template-columns:1fr auto;gap:8px 32px;align-items:center;margin-top:28px;position:relative;overflow:hidden}
.ln-cielo::after{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(1px 1px at 12% 30%,#fff8 50%,#0000 51%),radial-gradient(1px 1px at 38% 78%,#fff6 50%,#0000 51%),radial-gradient(1.4px 1.4px at 64% 18%,#fff9 50%,#0000 51%),radial-gradient(1px 1px at 52% 52%,#fff5 50%,#0000 51%),radial-gradient(1.2px 1.2px at 22% 86%,#fff7 50%,#0000 51%)}
.ln-cielo p{margin:0}.ln-resp{font:400 1.45rem/1.3 var(--serif);max-width:34ch;color:#fff}
.ln-dato{color:var(--plata);font-size:.95rem;margin-top:10px!important}
.ln-cielo>[data-h=svg]{grid-row:1/span 2;grid-column:2;line-height:0}.ln-gran{width:min(34vw,210px);height:auto;grid-row:1/span 2;grid-column:2;filter:drop-shadow(0 0 28px rgba(242,232,201,.28))}
.ln-cuatro{list-style:none;padding:0;margin:18px 0 0;display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#ffffff22;grid-column:1/-1}
.ln-cuatro li{background:var(--noche);padding:12px 14px;display:flex;gap:10px;align-items:center}
.ln-cuatro b{display:block;font:400 1.6rem/1 var(--serif);color:#fff}.ln-cuatro span{font-size:.8rem;color:var(--plata);display:block}
.ln-zona{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin:18px 0 0;font-size:.92rem;color:var(--gris)}
.ln-zona select{font:inherit;padding:6px 8px;border:1px solid var(--junta);border-radius:3px;background:#fff;color:var(--tinta);max-width:100%}
.ln h2{font-size:1.8rem;margin:40px 0 12px}
.ln-mes{background:var(--noche);border-radius:4px;padding:18px;color:#E6EAF7}
.ln-mes ol{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
.ln-mes .cab7{font-size:.72rem;text-transform:uppercase;letter-spacing:.1em;color:var(--plata);text-align:center;padding-bottom:4px}
.ln-mes li.d{background:var(--noche2);border-radius:3px;padding:6px 4px 8px;text-align:center;min-height:86px;display:flex;flex-direction:column;align-items:center;gap:3px}
.ln-mes li.d>b{font:600 .85rem var(--sans,system-ui);align-self:flex-start;color:#C9D2F0;padding-left:2px}
.ln-mes li.d svg{width:34px;height:34px}
.ln-mes li.d small{font-size:.72rem;color:var(--plata)}
.ln-mes li.d em{font-style:normal;font-size:.68rem;line-height:1.15;color:var(--luz);font-weight:600}
.ln-mes li.ev{background:#2B3670;box-shadow:inset 0 0 0 1px #F2E8C955}
.ln-mes li.hoy{outline:2px solid var(--ocre);outline-offset:1px}
.ln-mes li.v{background:transparent}
.ln-lista{list-style:none;padding:0;margin:0;border-top:1px solid var(--junta)}
.ln-lista li{display:grid;grid-template-columns:44px 1fr auto;gap:14px;align-items:center;padding:12px 0;border-bottom:1px solid var(--junta)}
.ln-lista svg{width:40px;height:40px}.ln-lista svg .o{fill:#D6DCEC}.ln-lista svg .l{fill:#1C2654}
.ln-lista strong{display:block}.ln-lista time{color:var(--gris);font-size:.95rem}
.ln-lista a{font-size:.9rem;white-space:nowrap}
.ln-anio{overflow-x:auto;background:var(--noche);border-radius:4px;padding:14px 14px 10px;color:#C9D2F0}
.ln-anio table{border-collapse:collapse;min-width:820px;width:100%;table-layout:fixed}.ln-anio th[scope=row],.ln-anio thead th:first-child{width:46px}
.ln-anio th{font:600 .78rem system-ui;text-align:left;padding:0 8px 0 0;white-space:nowrap}.ln-anio th a{color:#F2E8C9}
.ln-anio thead th{text-align:center;color:var(--plata);font-weight:400;padding:0 0 4px}
.ln-anio td{padding:1px;text-align:center;width:24px;height:24px}.ln-anio td svg{width:22px;height:22px;display:block;margin:auto}
.ln-anio td.ev svg{filter:drop-shadow(0 0 4px #F2E8C9aa)}
.ln-meses{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.ln-meses li{border:1px solid var(--junta);background:#fff;padding:14px 16px;border-radius:3px}
.ln-meses h3{font-size:1.2rem;margin-bottom:6px}.ln-meses h3 a{color:var(--tinta)}
.ln-meses p{margin:4px 0;font-size:.9rem;color:var(--gris);padding-left:22px;text-indent:-22px}.ln-meses p svg{vertical-align:-3px;margin-right:6px}
.ln-meses svg{width:16px;height:16px}.ln-meses svg .o{fill:#D6DCEC}.ln-meses svg .l{fill:#1C2654}
.ln-nav{display:flex;justify-content:space-between;gap:12px;margin:14px 0 0;flex-wrap:wrap}
.ln-txt{max-width:72ch}.ln-txt p,.ln-txt li{margin:.4em 0}
.ln-fuentes{font-size:.9rem;color:var(--gris);border-left:4px solid var(--ocre);background:#fff;padding:12px 16px;margin-top:28px}
.ln-fuentes ul{margin:6px 0 0;padding-left:18px}
.ln-faq details{border-bottom:1px solid var(--junta);padding:10px 0}.ln-faq summary{font-weight:600;cursor:pointer}
.ln-aviso{background:#FFF6E0;border:1px solid #F0D79A;padding:10px 14px;font-size:.92rem}
@media (max-width:719px){.ln-cielo{grid-template-columns:1fr;padding:20px}.ln-gran,.ln-cielo>[data-h=svg]{grid-row:auto;grid-column:1;width:140px;justify-self:center}
.ln-cuatro{grid-template-columns:1fr 1fr}.ln-mes{padding:8px}.ln-mes ol{gap:2px}.ln-mes li.d{min-height:70px;padding:4px 1px}.ln-mes li.d svg{width:24px;height:24px}
.ln-mes li.d em{font-size:.6rem}.ln h2{font-size:1.45rem}}
@media print{.ln-zona,.ln-nav{display:none}.ln-cielo,.ln-mes,.ln-anio{background:#fff;color:#000}.ln svg.lu .o{fill:#ddd}.ln svg.lu .l{fill:#fff;stroke:#000;stroke-width:.4}}
"""

JS = """<script>(function(){
var Z=document.getElementById("ln-zona");if(!Z)return;
function f(tz,iso,dh){var d=new Date(iso),o={timeZone:tz,hour:"numeric",minute:"2-digit",hour12:true};
var h=new Intl.DateTimeFormat("es-MX",o).format(d);if(dh!="dh")return h;
var w=new Intl.DateTimeFormat("es-MX",{timeZone:tz,weekday:"long",day:"numeric",month:"long"}).format(d).replace(",","");return w+", "+h}
function ymd(tz,iso){return new Intl.DateTimeFormat("en-CA",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(iso))}
function pinta(){var tz=Z.value;
document.querySelectorAll("time[data-t]").forEach(function(t){t.textContent=f(tz,t.getAttribute("datetime"),t.dataset.t)});
var cel=document.querySelectorAll("[data-d]");if(!cel.length)return;var por={};
cel.forEach(function(c){por[c.dataset.d]=c;c.classList.remove("ev");var e=c.querySelector("em.f");if(e)e.textContent=""});
(window.LN_EV||[]).forEach(function(e){var c=por[ymd(tz,e[0])];if(c){c.classList.add("ev");var x=c.querySelector("em.f");if(x)x.textContent=e[1]}})}
try{var mi=Intl.DateTimeFormat().resolvedOptions().timeZone;for(var i=0;i<Z.options.length;i++)if(Z.options[i].value==mi)Z.value=mi}catch(e){}
Z.addEventListener("change",pinta);pinta();
var hoy=ymd(Z.value,new Date().toISOString()),c=document.querySelector('[data-d="'+hoy+'"]');if(c)c.classList.add("hoy")})()</script>"""


def selector_zona():
    ops = "".join(f'<option value="{z}">{html.escape(n)}</option>' for z, n in ZONAS)
    return (f'<p class="ln-zona"><label for="ln-zona">Horas en</label><select id="ln-zona">{ops}</select>'
            f'<span>México no cambia de horario desde 2022, salvo la franja fronteriza del norte.</span></p>')


def js_eventos(eventos):
    return "<script>window.LN_EV=" + json.dumps([[dt.strftime("%Y-%m-%dT%H:%MZ"), FASES[f]] for dt, f in eventos], ensure_ascii=False) + "</script>"


def jsonld(miga, faq):
    bloques = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(miga)]}]
    if faq:
        bloques.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    return '<script type="application/ld+json">' + json.dumps(bloques, ensure_ascii=False) + "</script>"


def faq_html(faq):
    return '<section class="ln-faq"><h2>Preguntas frecuentes</h2>' + "".join(
        f"<details><summary>{html.escape(q)}</summary><p>{html.escape(a)}</p></details>" for q, a in faq) + "</section>"


def fuentes_html(anios, origen):
    usno = [y for y in anios if origen.get(y) == "usno"]
    calc = [y for y in anios if origen.get(y) != "usno"]
    li = "".join(f'<li>Instantes de las fases de {y}: <a href="{FUENTE_USNO.format(y=y)}" rel="nofollow">Observatorio Naval de EE. UU. (USNO)</a>, en tiempo universal, pasados a la hora de México.</li>' for y in usno)
    li += "".join(f"<li>Fases de {y}: cálculo propio con los algoritmos de Jean Meeus (Astronomical Algorithms, cap. 49), a la espera de la tabla del USNO.</li>" for y in calc)
    li += (f'<li>Porcentaje iluminado de cada día: cálculo a las 12:00 de la hora del centro (Meeus, cap. 48), comparado con la '
           f'<a href="{FUENTE_ILUM}" rel="nofollow">tabla de fracción iluminada del USNO</a>.</li>'
           f'<li>Husos horarios: <a href="{FUENTE_LEY}" rel="nofollow">Ley de los Husos Horarios en los Estados Unidos Mexicanos</a>.</li>'
           f'<li>Qué es cada fase: <a href="{FUENTE_NASA}" rel="nofollow">NASA, fases de la Luna</a>.</li>')
    return f'<aside class="ln-fuentes"><strong>De dónde salen los datos</strong><ul>{li}</ul></aside>'


def pagina(ctx, slug, titulo, desc, h1, miga, cuerpo, faq=None, indexable=True):
    sitio = ctx["sitio"]
    url = f"{sitio}/{slug}/"
    miga_html = '<p class="miga">' + " / ".join(f'<a href="{u}">{html.escape(n)}</a>' for n, u in miga[:-1]) + "</p>" if len(miga) > 1 else ""
    extra = f"<style>{ctx['css']}</style>" + jsonld(miga, faq)
    if not indexable:  # meses ya pasados: siguen visibles para quien llega, pero fuera del índice y del sitemap
        extra = '<meta name="robots" content="noindex, follow">' + extra
    doc = S.pagina(ctx["hoja"], sitio, titulo, desc, url, f'<div class="ln">{cuerpo}</div>', h1=h1, miga=miga_html, extra_head=extra,
                   pie="Fases de la Luna: Observatorio Naval de EE. UU. (USNO); iluminación: cálculo astronómico.")
    destino = DOCS / slug / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(doc, encoding="utf-8")
    if indexable:
        ctx["urls"].append([url, ctx["hoy"].isoformat()])
    return url


# ---------- piezas ----------

def rejilla_mes(y, m, por_dia, hoy=None):
    primero = date(y, m, 1)
    dias = (date(y + (m == 12), m % 12 + 1, 1) - primero).days
    cab = "".join(f'<li class="cab7" aria-hidden="true">{d}</li>' for d in ("Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"))
    vacios = "".join('<li class="v" aria-hidden="true"></li>' for _ in range((primero.weekday() + 1) % 7))
    celdas = []
    for i in range(dias):
        d = primero + timedelta(days=i)
        k, crece = dia_luna(d)
        ev = por_dia.get(d, [])
        nombre = nombre_dia(k, crece, ev)
        etiqueta = FASES[ev[0][1]] if ev else ""
        clase = "d ev" if ev else "d"
        celdas.append(f'<li class="{clase}" data-d="{d.isoformat()}" title="{d.day} de {MESES[m - 1]}: {nombre}, {round(k * 100)} % iluminada">'
                      f'<b>{d.day}</b>{luna_svg(k, crece)}<small>{round(k * 100)} %</small><em class="f">{etiqueta}</em></li>')
    return f'<div class="ln-mes"><ol>{cab}{vacios}{"".join(celdas)}</ol></div>'


def lista_fases(eventos, enlaces=None):
    filas = []
    for dt, f in eventos:
        k = 0 if f == 0 else 1 if f == 2 else .5
        crece = f == 1
        enlace = ""
        if enlaces:
            loc = dt.astimezone(MX)
            u = enlaces.get((loc.year, loc.month))
            enlace = f'<a href="{u}">Ver el mes</a>' if u else ""
        filas.append(f'<li>{luna_svg(k, crece)}<div><strong>{FASES[f]}</strong>{t_html(dt)}</div>{enlace}</li>')
    return f'<ol class="ln-lista">{"".join(filas)}</ol>'


def lunas_azules(eventos):
    """Meses (hora del centro) con dos lunas llenas."""
    c = {}
    for dt, f in eventos:
        if f == 2:
            l = dt.astimezone(MX)
            c.setdefault((l.year, l.month), []).append(dt)
    return {k: v for k, v in c.items() if len(v) > 1}


# ---------- páginas ----------

def pagina_mes(ctx, y, m, eventos):
    sitio = ctx["sitio"]
    mes = MESES[m - 1]
    del_mes = [(dt, f) for dt, f in eventos if (dt.astimezone(MX).year, dt.astimezone(MX).month) == (y, m)]
    por_dia = eventos_por_dia(eventos)
    llenas = [dt for dt, f in del_mes if f == 2]
    nuevas = [dt for dt, f in del_mes if f == 0]
    ll = llenas[0].astimezone(MX)
    resp = (f"La luna llena de {mes} de {y} es el {larga(ll.date())} a las {hora(llenas[0])}"
            + (f", y hay una segunda el {larga(llenas[1].astimezone(MX).date())}" if len(llenas) > 1 else "")
            + ", hora del centro de México.")
    cuatro = "".join(f'<li>{luna_svg(0 if f == 0 else 1 if f == 2 else .5, f == 1, 28)}<div><b>{dt.astimezone(MX).day}</b><span>{FASES[f]}</span></div></li>' for dt, f in del_mes[:4])
    gran = luna_svg(1, True, 210, "lu ln-gran")
    hero = (f'<section class="ln-cielo"><p class="ln-resp">{resp}</p>'
            f'<p class="ln-dato">Fases principales de {mes}, día a día en el calendario de abajo.</p>{gran}<ul class="ln-cuatro">{cuatro}</ul></section>')
    anterior = date(y, m, 1) - timedelta(days=1)
    siguiente = date(y, m, 28) + timedelta(days=5)
    nav = []
    for d, txt in ((anterior, "← "), (siguiente, "")):
        u = ctx["meses"].get((d.year, d.month))
        if u:
            nav.append(f'<a href="{u}">{txt}{MESES[d.month - 1].capitalize()} {d.year}{"" if txt else " →"}</a>')
    nav_html = f'<p class="ln-nav">{"".join(nav)}</p>' if nav else ""
    texto_nuevas = " y ".join(f"el {larga(dt.astimezone(MX).date())} a las {hora(dt)}" for dt in nuevas) or "fuera de este mes"
    faq = [(f"¿Cuándo es la luna llena de {mes} {y}?", resp),
           (f"¿Cuándo hay luna nueva en {mes} {y}?", f"La luna nueva de {mes} de {y} es {texto_nuevas}, hora del centro de México."),
           ("¿A qué hora es en Cancún o en Tijuana?",
              "Quintana Roo va una hora por delante de la hora del centro. Baja California va dos horas por detrás en invierno y una en verano, porque mantiene el horario de verano de la frontera. Elige tu zona arriba del calendario y las horas se recalculan.")]
    cuerpo = (hero + selector_zona()
              + f"<h2>Calendario lunar de {mes} {y}</h2>" + rejilla_mes(y, m, por_dia)
              + nav_html
              + f"<h2>Fases de la Luna en {mes} {y}</h2>" + lista_fases(del_mes)
              + f'<p>Todas las fases del año en el <a href="{ctx["anios"][y]}">calendario lunar {y}</a>. La luna de esta noche está en la <a href="{sitio}/{HUB}/">fase lunar de hoy</a>.</p>'
              + faq_html(faq) + fuentes_html([y], ctx["origen"]) + js_eventos(del_mes) + JS)
    titulo = f"Calendario lunar {mes} {y}: fases de la Luna en México"
    desc = f"Luna llena el {ll.day} de {mes} de {y}. Fases de la Luna de {mes} {y} con hora exacta de México, porcentaje iluminado de cada día y calendario."
    miga = [("Calendario lunar", f"{sitio}/{HUB}/"), (str(y), ctx["anios"][y]), (mes.capitalize(), ctx["meses"][(y, m)])]
    # Dic 2026: los meses ya pasados eran casi iguales a los del año siguiente (similitud 0,80) y casi nadie los busca
    pasado = (y, m) < (ctx["hoy"].year, ctx["hoy"].month)
    return pagina(ctx, f"calendario-lunar-{y}/{mes}", titulo, desc, f"Calendario lunar de {mes} {y}", miga, cuerpo, faq, indexable=not pasado)


def pagina_anio(ctx, y, eventos):
    sitio = ctx["sitio"]
    del_anio = [(dt, f) for dt, f in eventos if dt.astimezone(MX).year == y]
    por_dia = eventos_por_dia(eventos)
    n = [sum(1 for _, f in del_anio if f == q) for q in range(4)]
    azules = lunas_azules(del_anio)
    azul_txt = (" Hay luna azul (dos llenas en un mes) en " + ", ".join(f"{MESES[mm - 1]}" for (_, mm) in azules) + ".") if azules else " No hay ningún mes con dos lunas llenas."
    resp = f"En {y} hay {n[2]} lunas llenas y {n[0]} lunas nuevas en México.{azul_txt}"
    cuatro = "".join(f'<li>{luna_svg(0 if q == 0 else 1 if q == 2 else .5, q == 1, 28)}<div><b>{n[q]}</b><span>{FASES[q]}</span></div></li>' for q in range(4))
    hero = (f'<section class="ln-cielo"><p class="ln-resp">{resp}</p><p class="ln-dato">Horas en la zona centro. Cambia la zona más abajo.</p>'
            f'{luna_svg(.62, False, 210, "lu ln-gran")}<ul class="ln-cuatro">{cuatro}</ul></section>')
    # almanaque: 12 filas x 31 dias
    filas = []
    for m in range(1, 13):
        celdas = []
        for d in range(1, 32):
            try:
                f = date(y, m, d)
            except ValueError:
                celdas.append("<td></td>")
                continue
            k, crece = dia_luna(f)
            ev = por_dia.get(f)
            tit = f"{d} de {MESES[m - 1]}: " + (FASES[ev[0][1]] if ev else f"{round(k * 100)} %")
            celdas.append(f'<td{" class=ev" if ev else ""} title="{tit}" data-k="{cod(k, crece)}"></td>')
        filas.append(f'<tr><th scope="row"><a href="{ctx["meses"][(y, m)]}">{MESES[m - 1][:3].capitalize()}</a></th>{"".join(celdas)}</tr>')
    cab = "<tr><th></th>" + "".join(f"<th>{d}</th>" for d in range(1, 32)) + "</tr>"
    almanaque = f'<div class="ln-anio" role="region" aria-label="Las fases de {y} día a día" tabindex="0"><table><thead>{cab}</thead><tbody>{"".join(filas)}</tbody></table></div>'
    # meses en tarjetas
    tarjetas = []
    for m in range(1, 13):
        fx = [(dt, f) for dt, f in del_anio if dt.astimezone(MX).month == m]
        ps = "".join(f'<p>{luna_svg(0 if f == 0 else 1 if f == 2 else .5, f == 1)}<b>{FASES[f]}</b>, {t_html(dt)}</p>' for dt, f in fx)
        tarjetas.append(f'<li><h3><a href="{ctx["meses"][(y, m)]}">{MESES[m - 1].capitalize()}</a></h3>{ps}</li>')
    llenas = [dt for dt, f in del_anio if f == 2]
    primera, ultima = llenas[0].astimezone(MX), llenas[-1].astimezone(MX)
    faq = [(f"¿Cuántas lunas llenas hay en {y}?", f"{n[2]}: la primera el {larga(primera.date())} y la última el {larga(ultima.date())}, hora del centro de México."),
           (f"¿Hay luna azul en {y}?", azul_txt.strip()),
           ("¿Por qué otros calendarios ponen la luna llena un día distinto?",
            "Las fases ocurren en un instante para todo el planeta. Los calendarios de España o de Estados Unidos usan su propia hora, así que una luna llena de madrugada en Madrid puede ser la noche anterior en México.")]
    otros = [f'<a href="{u}">Calendario lunar {yy}</a>' for yy, u in ctx["anios"].items() if yy != y]
    cuerpo = (hero + selector_zona()
              + f"<h2>Las fases de {y} de un vistazo</h2><p>Cada fila es un mes y cada luna, un día a las 12:00 del centro. Las que brillan son luna nueva, cuartos o luna llena.</p>" + almanaque
              + f"<h2>Fases de la Luna por mes en {y}</h2><ul class=\"ln-meses\">{''.join(tarjetas)}</ul>"
              + faq_html(faq)
              + f'<p>{" · ".join(otros + [f"<a href=\"{sitio}/{HUB}/\">Fase lunar de hoy</a>"])}</p>'
              + fuentes_html([y], ctx["origen"]) + js_eventos(del_anio) + JS + JS_ALMANAQUE)
    titulo = f"Calendario lunar {y} México: fases de la Luna mes a mes"
    desc = f"Las {n[2]} lunas llenas, {n[0]} lunas nuevas y todos los cuartos de {y} con fecha y hora de México. Calendario lunar día a día con el porcentaje iluminado."
    miga = [("Calendario lunar", f"{sitio}/{HUB}/"), (str(y), ctx["anios"][y])]
    return pagina(ctx, f"calendario-lunar-{y}", titulo, desc, f"Calendario lunar {y}", miga, cuerpo, faq)


def pagina_hub(ctx, eventos, y0, y1):
    sitio = ctx["sitio"]
    hoy = ctx["hoy"]
    k, crece = dia_luna(hoy)
    por_dia = eventos_por_dia(eventos)
    nombre = nombre_dia(k, crece, por_dia.get(hoy, []))
    ahora = datetime(hoy.year, hoy.month, hoy.day, 12, tzinfo=MX).astimezone(timezone.utc)
    previas = [dt for dt, f in eventos if f == 0 and dt <= ahora]
    edad = (ahora - previas[-1]).total_seconds() / 86400 if previas else 0
    prox = [(dt, f) for dt, f in eventos if dt > ahora][:4]
    edad_txt = f"{edad:.1f}".replace(".", ",")
    # datos diarios compactos para que el script muestre la luna del día real del visitante
    ini = date(y0, 1, 1)
    dias = (date(y1 + 1, 1, 1) - ini).days
    serie = []
    for i in range(dias):
        kk, cc = dia_luna(ini + timedelta(days=i))
        serie.append(cod(kk, cc))
    datos = {"ini": ini.isoformat(), "k": serie, "ev": [[dt.strftime("%Y-%m-%dT%H:%MZ"), f] for dt, f in eventos]}
    hero = (f'<section class="ln-cielo" id="ln-hoy"><p class="ln-resp"><span data-h="fecha">{larga(hoy).capitalize()}</span>: '
            f'<span data-h="nombre">{nombre}</span>, con el <span data-h="pct">{round(k * 100)}</span> % del disco iluminado.</p>'
            f'<p class="ln-dato">Edad: <span data-h="edad">{edad_txt}</span> días desde la última luna nueva. '
            f'<span data-h="lado">{LADO[crece]}</span></p>'
            f'<span data-h="svg">{luna_svg(k, crece, 210, "lu ln-gran")}</span>'
            f'<ul class="ln-cuatro">' + "".join(
                f'<li>{luna_svg(0 if f == 0 else 1 if f == 2 else .5, f == 1, 28)}<div><b>{dt.astimezone(MX).day} {MESES[dt.astimezone(MX).month - 1][:3]}</b><span>{FASES[f]}</span></div></li>'
                for dt, f in prox) + "</ul></section>")
    m_actual = ctx["meses"].get((hoy.year, hoy.month))
    lista = lista_fases(prox, ctx["meses"])
    enl_anios = "".join(f'<li><a href="{u}">Calendario lunar {yy}</a></li>' for yy, u in ctx["anios"].items())
    faq = [("¿En qué fase está la Luna hoy?", f"El {larga(hoy)} la Luna está en {nombre.lower()} con el {round(k * 100)} % iluminado (a las 12:00 del centro de México)."),
           ("¿Cada cuánto hay luna llena?", "Cada 29,5 días de media, el mes sinódico. Por eso casi todos los años tienen 12 lunas llenas y algunos 13."),
           ("¿La fase es la misma en todo México?", "Sí. La fase es un instante para todo el planeta; lo que cambia es la hora del reloj en cada zona. El porcentaje iluminado apenas varía unas décimas en un mismo día.")]
    script = ("<script>window.LN_HOY=" + json.dumps(datos, separators=(",", ":")) + "</script>" + JS_HOY)
    cuerpo = (hero + selector_zona()
              + "<h2>Próximas fases de la Luna</h2>" + lista
              + (f"<h2>Este mes</h2>" + rejilla_mes(hoy.year, hoy.month, por_dia) + (f'<p class="ln-nav"><a href="{m_actual}">Calendario lunar de {MESES[hoy.month - 1]} {hoy.year} completo</a></p>' if m_actual else ""))
              + f'<h2>Calendario lunar por año</h2><ul>{enl_anios}</ul>'
              + '<section class="ln-txt"><h2>Cómo leer las fases</h2>'
              + "<p><strong>Luna nueva:</strong> la Luna queda entre la Tierra y el Sol y no se ve. <strong>Cuarto creciente:</strong> media Luna iluminada por la derecha, visible por la tarde y primera mitad de la noche. "
              + "<strong>Luna llena:</strong> el disco completo, sale al anochecer. <strong>Cuarto menguante:</strong> media Luna iluminada por la izquierda, visible de madrugada.</p>"
              + "<p>Entre una fase principal y la siguiente pasan unos 7,4 días. En México, por estar cerca del trópico, la Luna creciente se ve más tumbada que en Europa: a veces parece una sonrisa.</p></section>"
              + faq_html(faq) + fuentes_html(sorted(ctx["anios"]), ctx["origen"]) + js_eventos([e for e in eventos if e[0].astimezone(MX).year == hoy.year and e[0].astimezone(MX).month == hoy.month]) + JS + script)
    titulo = "Calendario lunar: fase de la Luna hoy en México"
    desc = "En qué fase está la Luna hoy, porcentaje iluminado y las próximas lunas llena y nueva con hora de México. Calendario lunar mes a mes."
    return pagina(ctx, HUB, titulo, desc, "Fase de la Luna hoy", [("Calendario lunar", f"{sitio}/{HUB}/")], cuerpo, faq)


JS_ALMANAQUE = """<script>document.querySelectorAll(".ln-anio td[data-k]").forEach(function(c){var v=+c.dataset.k,k=(Math.abs(v)-1)/100,cr=v>0,rx=Math.abs(1-2*k)*9.2,
s='<svg class="lu" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9.2" class="o"/>';
if(k>.995)s+='<circle cx="10" cy="10" r="9.2" class="l"/>';else if(k>=.005){var g=k>.5?1:0;s+='<path class="l" d="M10 .8A9.2 9.2 0 0 '+(cr?1:0)+' 10 19.2A'+rx.toFixed(2)+' 9.2 0 0 '+(cr?g:1-g)+' 10 .8Z"/>'}
c.innerHTML=s+"</svg>"})</script>"""


JS_HOY = """<script>(function(){var D=window.LN_HOY;if(!D)return;
var tz=(document.getElementById("ln-zona")||{}).value||"America/Mexico_City";
var hoy=new Intl.DateTimeFormat("en-CA",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
var i=Math.round((Date.parse(hoy+"T12:00:00Z")-Date.parse(D.ini+"T12:00:00Z"))/864e5);if(i<0||i>=D.k.length)return;
var v=D.k[i],k=(Math.abs(v)-1)/100,cr=v>0,F=["Luna nueva","Cuarto creciente","Luna llena","Cuarto menguante"];
var nombre=null;D.ev.forEach(function(e){var d=new Intl.DateTimeFormat("en-CA",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(e[0]));if(d==hoy)nombre=F[e[1]]});
if(!nombre)nombre=k<.02?"Luna nueva":k>.98?"Luna llena":cr?(k<.5?"Luna creciente":"Gibosa creciente"):(k<.5?"Luna menguante":"Gibosa menguante");
var ahora=Date.now(),ult=null;D.ev.forEach(function(e){var t=Date.parse(e[0]);if(e[1]==0&&t<=ahora)ult=t});
var M=["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"],S=["domingo","lunes","martes","miércoles","jueves","viernes","sábado"];
var p=hoy.split("-"),fd=new Date(Date.UTC(+p[0],+p[1]-1,+p[2],12));
function q(s){return document.querySelector('[data-h="'+s+'"]')}
var w=S[fd.getUTCDay()];q("fecha").textContent="Hoy, "+w+" "+(+p[2])+" de "+M[+p[1]-1];
q("nombre").textContent=nombre.charAt(0).toLowerCase()+nombre.slice(1);q("lado").textContent=cr?"La parte iluminada está a la derecha y crece cada noche.":"La parte iluminada está a la izquierda y mengua cada noche.";q("pct").textContent=Math.round(k*100);
if(ult)q("edad").textContent=((ahora-ult)/864e5).toFixed(1).replace(".",",");
var r=9.2,rx=Math.abs(1-2*k)*r,s='<svg class="lu ln-gran" viewBox="0 0 20 20" width="210" height="210" aria-hidden="true"><circle cx="10" cy="10" r="9.2" class="o"/>';
if(k>.995)s+='<circle cx="10" cy="10" r="9.2" class="l"/>';else if(k>=.005){var b=cr?1:0,g=k>.5?1:0,t=cr?g:1-g;s+='<path class="l" d="M10 .8A9.2 9.2 0 0 '+b+' 10 19.2A'+rx.toFixed(2)+' 9.2 0 0 '+t+' 10 .8Z"/>'}
q("svg").innerHTML=s+"</svg>"})()</script>"""


def main():
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    sitio = cfg["sitio"].rstrip("/")
    hoja = S.minificar((RAIZ / "plantillas/estilo.css").read_text(encoding="utf-8"))
    hoy = datetime.now(timezone.utc).astimezone(MX).date()
    y0, y1 = hoy.year, hoy.year + 1
    eventos, origen = fases_rango(y0 - 1, y1 + 1)
    ctx = {"sitio": sitio, "hoy": hoy, "urls": [], "origen": origen,
           "hoja": f"{sitio}/estilo.css?v={hashlib.sha1(hoja.encode()).hexdigest()[:8]}",
           "css": S.minificar(CSS.replace("@@FRISO@@", friso_uri())),
           "anios": {y: f"{sitio}/calendario-lunar-{y}/" for y in (y0, y1)},
           "meses": {(y, m): f"{sitio}/calendario-lunar-{y}/{MESES[m - 1]}/" for y in (y0, y1) for m in range(1, 13)}}
    # se retiran los años que ya no se generan
    for d in DOCS.glob("calendario-lunar-*"):
        if d.is_dir() and d.name not in {f"calendario-lunar-{y}" for y in (y0, y1)}:
            shutil.rmtree(d)
    for y in (y0, y1):
        for m in range(1, 13):
            pagina_mes(ctx, y, m, eventos)
        pagina_anio(ctx, y, eventos)
    pagina_hub(ctx, eventos, y0, y1)
    (DOCS / HUB / "urls.json").write_text(json.dumps(ctx["urls"], ensure_ascii=False, indent=0), encoding="utf-8")
    sin_usno = [y for y in (y0, y1) if origen[y] != "usno"]
    print(f"Calendario lunar: {len(ctx['urls'])} páginas ({y0}-{y1})." + (f" AVISO: falta la tabla del USNO de {sin_usno}; se usa el cálculo." if sin_usno else ""))


if __name__ == "__main__":
    main()
