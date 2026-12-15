"""Calendarios anuales imprimibles (PNG + PDF) para thecalendartoday.com.

Dic 2026: en calendariohoy.com casi todos los clics de Google Imágenes llegan a páginas que llevan
el calendario del año en PNG y PDF ("calendario laboral sevilla 2027", "... para imprimir").
TCT no tenía ninguna imagen. Este módulo dibuja la hoja anual de cada página-lista (festivos
estatales de EE. UU., federales, provincias de Canadá, naciones del Reino Unido y lunas llenas)
y devuelve lo que la página necesita: la figura HTML, el og:image y el ImageObject del schema.

Las imágenes se dibujan en cada build (la carpeta del sitio inglés se vacía en cada ejecución).
Salida determinista: mismos datos, mismos bytes, para que git no suba cambios vacíos.
"""
import calendar
import html
import math
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
FUENTES = RAIZ / "fonts"
ANCHO, ALTO = 1275, 1650  # carta US a 150 ppp (8,5 x 11 in)
S = 2  # se dibuja al doble y se reduce: bordes limpios en los números pequeños

# url de la página -> (url de la imagen, texto alternativo); sitio_propio_en lo usa para el sitemap de imágenes
IMAGENES = {}

PAPEL = (255, 255, 255)
TINTA = (28, 30, 38)
GRIS = (112, 117, 130)
LINEA = (222, 225, 232)
FINDE = (245, 246, 249)

MESES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
DIAS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Estilos por familia: colores de cada tema de cuentas.py y un motivo propio en la cabecera
ESTILOS = {
    "us": {"cabecera": "#14213D", "acento": "#B22234", "suave": "#C9D3E8", "marca_txt": "#FFFFFF", "motivo": "franjas", "lunes": False},
    "ca": {"cabecera": "#2B1715", "acento": "#C1272D", "suave": "#E9CFCB", "marca_txt": "#FFFFFF", "motivo": "triple", "lunes": False},
    "uk": {"cabecera": "#141B33", "acento": "#C8102E", "suave": "#C9D1E6", "marca_txt": "#FFFFFF", "motivo": "aspas", "lunes": True},
    "luna": {"cabecera": "#121A3D", "acento": "#E0A93A", "suave": "#AEB8DA", "marca_txt": "#121A3D", "motivo": "fases", "lunes": False},
}


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _f(nombre, px):
    return ImageFont.truetype(str(FUENTES / nombre), int(px * S))


def serif(px):
    return _f("YoungSerif-Regular.ttf", px)


def sans(px, peso="Regular"):
    return _f({"Regular": "FiraSans-Regular.ttf", "Medium": "FiraSans-Medium.ttf", "SemiBold": "FiraSans-SemiBold.ttf"}[peso], px)


def _motivo(g, est, x0, y0, x1, y1):
    """Motivo de la franja bajo la cabecera: no es una bandera, solo un guiño a cada país."""
    ac, cab, su = _rgb(est["acento"]), _rgb(est["cabecera"]), _rgb(est["suave"])
    if est["motivo"] == "franjas":  # franjas rojas y blancas finas
        h = (y1 - y0) / 5
        for i in range(5):
            g.rectangle((x0, y0 + i * h, x1, y0 + (i + 1) * h), fill=ac if i % 2 == 0 else PAPEL)
    elif est["motivo"] == "triple":  # rojo-blanco-rojo con un rombo en el centro
        g.rectangle((x0, y0, x1, y1), fill=ac)
        m, w = (x0 + x1) / 2, (x1 - x0) / 4
        g.rectangle((m - w, y0, m + w, y1), fill=PAPEL)
        r = (y1 - y0) * 0.36
        cy = (y0 + y1) / 2
        g.polygon([(m, cy - r), (m + r, cy), (m, cy + r), (m - r, cy)], fill=ac)
    elif est["motivo"] == "aspas":  # trama diagonal fina roja sobre azul
        g.rectangle((x0, y0, x1, y1), fill=cab)
        paso = 18 * S
        x = x0 - (y1 - y0)
        while x < x1:
            g.line((x, y1, x + (y1 - y0), y0), fill=ac, width=3 * S)
            g.line((x + paso / 2, y1, x + paso / 2 + (y1 - y0), y0), fill=PAPEL, width=1 * S)
            x += paso
        g.rectangle((x0, y0, x1, y0 + 2 * S), fill=PAPEL)
    else:  # fases de la luna en fila
        g.rectangle((x0, y0, x1, y1), fill=cab)
        n, r = 16, (y1 - y0) * 0.32
        for i in range(n):
            cx = x0 + (i + 0.5) * (x1 - x0) / n
            cy = (y0 + y1) / 2
            _luna(g, cx, cy, r, i / n, _rgb("#F2E8C9"), cab)


def _luna(g, cx, cy, r, fase, luz, sombra):
    """Disco lunar con la parte iluminada según la fase (0 nueva, 0,5 llena)."""
    g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=sombra, outline=luz, width=max(1, int(r / 7)))
    k = math.cos(2 * math.pi * fase)  # 1 nueva, -1 llena
    puntos = []
    derecha = fase < 0.5  # creciente: luz a la derecha
    for i in range(41):
        a = math.pi * (i / 40) - math.pi / 2
        y = cy + r * math.sin(a)
        xb = r * math.cos(a)
        puntos.append((cx + xb if derecha else cx - xb, y))
    for i in range(40, -1, -1):
        a = math.pi * (i / 40) - math.pi / 2
        y = cy + r * math.sin(a)
        xb = r * math.cos(a) * k
        puntos.append((cx + xb if derecha else cx - xb, y))
    if abs(k) < 0.999 or k < 0:
        g.polygon(puntos, fill=luz)


def dibujar(ruta_png, ruta_pdf, *, familia, anio, etiqueta, lugar, marcas, cifra, cifra_txt, fuente, notas=None):
    """Hoja anual. marcas: lista de dicts {fecha, nombre, real (fecha legal si el día libre se traslada, o None)}."""
    est = ESTILOS[familia]
    W, H = ANCHO * S, ALTO * S
    im = Image.new("RGB", (W, H), PAPEL)
    g = ImageDraw.Draw(im)
    cab, ac, su = _rgb(est["cabecera"]), _rgb(est["acento"]), _rgb(est["suave"])
    mx = 64 * S
    # Cabecera
    hc = 262 * S
    g.rectangle((0, 0, W, hc), fill=cab)
    g.text((mx - 4 * S, 150 * S), str(anio), font=serif(112), fill=PAPEL, anchor="ls")
    g.text((mx, 192 * S), etiqueta.upper(), font=sans(20, "SemiBold"), fill=su, anchor="ls")
    g.text((mx, 236 * S), lugar, font=serif(34), fill=PAPEL, anchor="ls")
    # Ficha con la cifra
    fw, fh = 210 * S, 168 * S
    fx, fy = W - mx - fw - 10 * S, 44 * S
    g.rectangle((fx + 10 * S, fy + 10 * S, fx + fw + 10 * S, fy + fh + 10 * S), fill=ac)
    g.rectangle((fx, fy, fx + fw, fy + fh), fill=PAPEL)
    g.text((fx + fw / 2, fy + 72 * S), str(cifra), font=serif(92), fill=cab, anchor="mm")
    g.text((fx + fw / 2, fy + 136 * S), cifra_txt, font=sans(19, "SemiBold"), fill=TINTA, anchor="mm")
    _motivo(g, est, 0, hc, W, hc + 22 * S)
    # Meses: 3 columnas x 4 filas
    por_dia = {}
    reales = {}
    for m_ in marcas:
        por_dia.setdefault(m_["fecha"], []).append(m_)
        if m_.get("real") and m_["real"] != m_["fecha"]:
            reales[m_["real"]] = m_
    lunes = est["lunes"]
    ini = "MTWTFSS" if lunes else "SMTWTFS"
    cw, gx = 345 * S, 56 * S
    x_ini, y_ini = mx, hc + 56 * S
    paso, alto, ch = cw / 7, 28 * S, 258 * S
    cal = calendar.Calendar(firstweekday=0 if lunes else 6)
    for m in range(12):
        x0, y0 = x_ini + (m % 3) * (cw + gx), y_ini + (m // 3) * ch
        g.text((x0 + 4 * S, y0), MESES[m], font=serif(27), fill=cab)
        g.line((x0 + 4 * S, y0 + 44 * S, x0 + cw - 4 * S, y0 + 44 * S), fill=LINEA, width=2 * S)
        for i, c in enumerate(ini):
            g.text((x0 + i * paso + paso / 2, y0 + 64 * S), c, font=sans(14, "SemiBold"), fill=GRIS, anchor="mm")
        for fila_, semana in enumerate(cal.monthdatescalendar(anio, m + 1)):
            for col, d in enumerate(semana):
                if d.month != m + 1:
                    continue
                cx, cy = x0 + col * paso + paso / 2, y0 + 90 * S + fila_ * alto
                r = 12.5 * S
                finde = d.weekday() >= 5
                if d in por_dia:
                    if familia == "luna":
                        g.ellipse((cx - r - 3 * S, cy - r - 3 * S, cx + r + 3 * S, cy + r + 3 * S), fill=(250, 238, 205))
                    g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ac)
                    g.text((cx, cy), str(d.day), font=sans(16, "SemiBold"), fill=_rgb(est["marca_txt"]), anchor="mm")
                elif d in reales:
                    g.ellipse((cx - r, cy - r, cx + r, cy + r), outline=ac, width=2 * S)
                    g.text((cx, cy), str(d.day), font=sans(16, "Medium"), fill=ac, anchor="mm")
                else:
                    if finde:
                        g.rounded_rectangle((cx - paso / 2 + 3 * S, cy - alto / 2 + 2 * S, cx + paso / 2 - 3 * S, cy + alto / 2 - 2 * S), 3 * S, fill=FINDE)
                    g.text((cx, cy), str(d.day), font=sans(16, "Regular" if finde else "Medium"), fill=GRIS if finde else TINTA, anchor="mm")
    # Lista de fechas en dos columnas
    yl = y_ini + 4 * ch - 4 * S
    g.line((mx, yl, W - mx, yl), fill=LINEA, width=2 * S)
    filas = sorted(marcas, key=lambda x: x["fecha"])
    mitad = (len(filas) + 1) // 2
    cols = [filas[:mitad], filas[mitad:]]
    lh = min(25 * S, (H - 96 * S - yl - 30 * S) / max(1, mitad))
    tam = 15 if lh >= 22 * S else 13
    for c, grupo in enumerate(cols):
        x = mx + c * (W - 2 * mx) / 2
        for i, mk in enumerate(grupo):
            y = yl + 26 * S + i * lh
            d = mk["fecha"]
            g.ellipse((x, y - 5 * S, x + 10 * S, y + 5 * S), fill=ac)
            g.text((x + 22 * S, y), f"{DIAS[d.weekday()][:3]}, {MESES[d.month - 1][:3]} {d.day}", font=sans(tam, "SemiBold"), fill=TINTA, anchor="lm")
            nombre = mk["nombre"]
            fnt = sans(tam)
            maxw = (W - 2 * mx) / 2 - 170 * S
            if g.textlength(nombre, font=fnt) > maxw:
                while g.textlength(nombre + "…", font=fnt) > maxw and len(nombre) > 4:
                    nombre = nombre[:-1]
                nombre = nombre.rstrip(" ,(") + "…"
            g.text((x + 150 * S, y), nombre, font=fnt, fill=TINTA, anchor="lm")
    # Pie
    yp = H - 62 * S
    if notas:
        g.text((mx, yp - 30 * S), notas, font=sans(13), fill=GRIS, anchor="lm")
    g.text((mx, yp), fuente, font=sans(13), fill=GRIS, anchor="lm")
    g.text((W - mx, yp), "thecalendartoday.com", font=serif(20), fill=cab, anchor="rm")
    g.rectangle((0, H - 18 * S, W, H), fill=cab)
    final = im.resize((ANCHO, ALTO), Image.LANCZOS)
    final.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(ruta_png, optimize=True)
    fija = date(anio - 1, 12, 1).timetuple()  # fechas fijas en el PDF: mismos datos, mismo archivo
    final.save(ruta_pdf, "PDF", resolution=150, creationDate=fija, modDate=fija, title=f"{lugar} {etiqueta} {anio}")


def hoja(destino, url_pagina, nombre, *, alt, titulo_fig, **kw):
    """Dibuja la hoja en la carpeta de la página y devuelve (figura_html, head_html, image_object)."""
    png, pdf = destino / f"{nombre}.png", destino / f"{nombre}.pdf"
    dibujar(png, pdf, **kw)
    url_png, url_pdf = f"{url_pagina}{nombre}.png", f"{url_pagina}{nombre}.pdf"
    IMAGENES[url_pagina] = (url_png, alt)
    e = html.escape
    figura = (f'<section class="ca-anio imp"><h2>{e(titulo_fig)}</h2>'
              f'<figure><a href="{url_pdf}"><img src="{url_png}" alt="{e(alt)}" width="{ANCHO}" height="{ALTO}" loading="lazy" decoding="async"></a>'
              f'<figcaption>One page, US Letter size; it also prints on A4. <a href="{url_pdf}" download="{nombre}.pdf">Download the PDF</a> '
              f'or <a href="{url_png}" download="{nombre}.png">the PNG image</a>. Free for personal use.</figcaption></figure></section>')
    head = (f'<meta property="og:image" content="{url_png}"><meta property="og:image:width" content="{ANCHO}">'
            f'<meta property="og:image:height" content="{ALTO}"><meta property="og:image:alt" content="{e(alt)}">'
            '<meta name="twitter:card" content="summary_large_image">'
            '<style>.imp figure{margin:0}.imp img{display:block;width:100%;max-width:560px;height:auto;border:1px solid var(--linea,#ddd);'
            'box-shadow:0 10px 28px rgba(20,25,40,.12);background:#fff}.imp figcaption{font-size:14px;color:var(--suave);margin-top:12px;max-width:560px}</style>')
    objeto = {"@type": "ImageObject", "contentUrl": url_png, "url": url_png, "width": ANCHO, "height": ALTO,
              "caption": alt, "encodingFormat": "image/png", "representativeOfPage": True}
    return figura, head, objeto


def sitemap_imagen(url):
    """Etiqueta image:image para la URL de la página, si tiene hoja."""
    if url not in IMAGENES:
        return ""
    return f"<image:image><image:loc>{html.escape(IMAGENES[url][0])}</image:loc></image:image>"
