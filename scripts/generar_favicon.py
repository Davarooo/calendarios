"""Genera los favicons de calendario de las dos webs (no forma parte del build diario).

Uso: pip install cairosvg pillow && python scripts/generar_favicon.py
Escribe plantillas/favicon/ (calendariohoy.com) y plantillas/favicon-en/ (thecalendartoday.com).
La rejilla es de 48 unidades con todo alineado a múltiplos de 3, para que a 16 px caiga en píxeles enteros.
"""
import io
from pathlib import Path

import cairosvg
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent

VARIANTES = {
    "favicon": {"cabecera": "#1B3A9E", "aro": "#0E1F5C", "celda": "#9AA9D9", "hoy": "#E2A23A", "fondo": "#FFFFFF"},      # calendariohoy: cobalto + oro
    "favicon-en": {"cabecera": "#C8372D", "aro": "#7A1D17", "celda": "#E3A9A3", "hoy": "#1B3A9E", "fondo": "#FFFFFF"},   # thecalendartoday: rojo calendario + día cobalto
}


def svg(c, tile=None):
    """Icono de calendario. tile = color de un fondo cuadrado (para apple-touch y PNG grandes)."""
    fondo = f"<rect width='48' height='48' rx='10' fill='{tile}'/>" if tile else ""
    t = "<g transform='translate(6 6) scale(.75)'>" if tile else "<g>"
    celdas = "".join(
        f"<rect x='{x}' y='{y}' width='6' height='6' rx='1' fill='{c['hoy'] if (x, y) == (33, 33) else c['celda']}'/>"
        for y in (21, 33) for x in (9, 21, 33))
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48'>{fondo}{t}"
            f"<rect x='3' y='6' width='42' height='39' rx='6' fill='{c['cabecera']}'/>"
            f"<rect x='6' y='18' width='36' height='24' rx='3' fill='{c['fondo']}'/>"
            f"{celdas}"
            f"<rect x='12' y='0' width='6' height='12' rx='3' fill='{c['aro']}'/>"
            f"<rect x='30' y='0' width='6' height='12' rx='3' fill='{c['aro']}'/>"
            f"</g></svg>")


def png(s, px):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(), output_width=px, output_height=px))).convert("RGBA")


def main():
    for carpeta, c in VARIANTES.items():
        d = RAIZ / "plantillas" / carpeta
        d.mkdir(parents=True, exist_ok=True)
        s = svg(c)
        (d / "favicon.svg").write_text(s, encoding="utf-8")
        for px in (32, 48):
            png(s, px).save(d / f"favicon-{px}.png")
        grande = svg(c, tile="#F8F9FC")
        for px in (192, 512):
            png(grande, px).save(d / f"icon-{px}.png")
        png(grande, 180).save(d / "apple-touch-icon.png")
        png(s, 48).save(d / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)],
                        append_images=[png(s, 16), png(s, 32)])  # cada tamaño renderizado a su escala, no reducido


if __name__ == "__main__":
    main()
