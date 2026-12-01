#!/usr/bin/env python3
"""Deja el repositorio listo para publicar en el dominio propio, con español e inglés encendidos.

Hace, en un solo paso:
  1. config.json: "sitio" y "assets" pasan a https://<dominio>, se encienden las cuentas regresivas
     ("cuentas_activas": true) en los dos idiomas.
  2. docs/CNAME con el dominio (GitHub Pages lo usa para servir el sitio en ese dominio y
     redirigir davarooo.github.io/calendarios hacia él).
  3. docs/ads.txt con el editor de AdSense de config.json ("adsense_pub").
  4. Arma el sitio completo en local con el dominio nuevo y corre los chequeos, para no subir nada roto.

Uso (el día que se compre el dominio):
  python scripts/lanzar.py calendariohoy.com
  python scripts/lanzar.py calendariohoy.com --sin-armar     # solo cambia config, CNAME y ads.txt
"""
import argparse
import json
import re
import subprocess
import tempfile
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ADS_GOOGLE = "f08c47fec0942fa0"  # identificador fijo de Google en ads.txt


def limpio(d):
    d = d.strip().lower().removeprefix("https://").removeprefix("http://").strip("/")
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", d) or d.startswith("www."):
        raise SystemExit(f"Dominio no válido: {d!r}. Usa el dominio sin www ni https, por ejemplo calendariohoy.com")
    return d


def preparar(raiz, dominio, dominio_en=""):
    dominio = limpio(dominio)
    ruta = raiz / "config.json"
    cfg = json.loads(ruta.read_text(encoding="utf-8"))
    base = f"https://{dominio}"
    cfg.update({"sitio": base, "assets": base, "cuentas_activas": True, "cuentas_idiomas": ["es", "en"],
                "actualizado": date.today().isoformat()})
    if dominio_en:
        cfg["sitio_en"] = f"https://{limpio(dominio_en)}"
    ruta.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    docs = raiz / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "CNAME").write_text(dominio + "\n", encoding="utf-8")
    (docs / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")  # copia pública, igual que generar.py
    pub = cfg.get("adsense_pub", "")
    if pub:
        (docs / "ads.txt").write_text(f"google.com, {pub}, DIRECT, {ADS_GOOGLE}\n", encoding="utf-8")
    return base, pub


def armar(raiz):
    for paso in (["scripts/generar.py", "2027"], ["scripts/chequeos.py"], ["scripts/cuentas.py"],
                 ["scripts/sitio.py"], ["scripts/chequeos.py", "--docs"]):
        print("→", " ".join(paso), flush=True)
        subprocess.run([sys.executable, *paso], cwd=raiz, check=True)


def revisar(raiz, base):
    """Ninguna página debe seguir apuntando al dominio viejo."""
    viejas = []
    for f in (raiz / "docs").rglob("*"):
        if f.suffix in (".html", ".xml", ".json", ".txt", ".js") and "davarooo.github.io" in f.read_text(encoding="utf-8", errors="ignore"):
            viejas.append(str(f.relative_to(raiz)))
    if viejas:
        raise SystemExit("Quedan enlaces al dominio viejo en: " + ", ".join(viejas[:10]))
    mapa = (raiz / "docs/sitemap.xml").read_text(encoding="utf-8")
    print(f"OK: sin enlaces al dominio viejo. Sitemap con {mapa.count('<url>')} URL, {mapa.count(base + '/en/')} en inglés.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dominio")
    ap.add_argument("--en", default="", help="dominio propio del sitio en inglés, p. ej. thecalendartoday.com")
    ap.add_argument("--sin-armar", action="store_true")
    ap.add_argument("--raiz", default=str(RAIZ), help="(pruebas) carpeta del repositorio")
    a = ap.parse_args()
    raiz = Path(a.raiz)
    base, pub = preparar(raiz, a.dominio, a.en)
    print(f"config.json → {base} con cuentas regresivas en español e inglés. docs/CNAME escrito."
          + (f" docs/ads.txt con {pub}." if pub else " Sin adsense_pub en config.json: no se escribió ads.txt."))
    if a.en:
        print(f"Inglés en https://{limpio(a.en)}: lo publica el repositorio del sitio en inglés (plantillas/sitio-en/).")
    if not a.sin_armar:
        armar(raiz)
        revisar(raiz, base)
        if a.en:
            prueba = Path(tempfile.mkdtemp()) / "en"
            subprocess.run([sys.executable, "scripts/cuentas.py", "--idioma", "en", "--salida", str(prueba)], cwd=raiz, check=True)
            print(f"OK: el sitio en inglés se genera ({len(json.loads((prueba / 'urls.json').read_text()))} páginas).")
    print("Listo para commit y push. Pasos siguientes en LANZAMIENTO.md.")


if __name__ == "__main__":
    main()
