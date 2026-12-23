"""IndexNow: avisa a Bing (y a Yandex, Seznam, Naver) de las URLs que cambiaron, para que no esperen a rastrear el sitemap.

Uso:
  python scripts/indexnow.py --clave [--salida docs]            escribe el archivo de clave en la raíz del sitio
  python scripts/indexnow.py --avisar --desde HEAD~1 [--salida docs] [--sitio URL]
                                                               avisa de las páginas que cambiaron entre ese commit y HEAD
  python scripts/indexnow.py --avisar --urls urls.json --sitio URL   avisa de una lista [[url, fecha], ...]
  python scripts/indexnow.py --avisar --hoy [AAAA-MM-DD]          avisa de las URLs del sitemap con lastmod de ese día (por defecto hoy, UTC)

Nunca hace fallar la publicación: si el servicio no responde, lo informa y sale con 0.
"""
import argparse, json, os, subprocess, sys, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FIN = "https://api.indexnow.org/indexnow"


def clave(cfg):
    return cfg.get("indexnow_key", "")


def escribir_clave(salida, k):
    (Path(salida) / f"{k}.txt").write_text(k, encoding="utf-8")


def cambiadas(desde, salida, sitio):
    r = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM", desde, "HEAD", "--", str(salida)],
                       capture_output=True, text=True, cwd=RAIZ)
    urls = []
    for linea in r.stdout.split():
        p = Path(linea)
        if p.name != "index.html":
            continue
        rel = p.parent.relative_to(Path(salida).name if not Path(salida).is_absolute() else salida).as_posix()
        urls.append(f"{sitio}/" if rel in ("", ".") else f"{sitio}/{rel}/")
    return urls


def cambiadas_hoy(salida, dia):
    """URLs del sitemap con lastmod = dia. lastmod sale de scripts/fechas.py, que solo lo mueve con un cambio real;
    git diff, en cambio, marca casi todas las páginas cada día por las cuentas de días."""
    import re
    xml = (Path(salida) / "sitemap.xml").read_text(encoding="utf-8")
    return [loc for loc, mod in re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml) if mod[:10] == dia]


def avisar(sitio, k, urls):
    urls = [u for u in dict.fromkeys(urls) if u.startswith(sitio)]
    if not urls:
        print("IndexNow: no hay URLs que avisar")
        return
    host = sitio.split("://", 1)[1].rstrip("/")
    for i in range(0, len(urls), 9000):
        cuerpo = json.dumps({"host": host, "key": k, "keyLocation": f"{sitio}/{k}.txt", "urlList": urls[i:i + 9000]}).encode()
        req = urllib.request.Request(FIN, data=cuerpo, headers={"Content-Type": "application/json; charset=utf-8",
                                                                       "User-Agent": "calendartoday-bot/1.0 (+https://thecalendartoday.com/about/)"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                print(f"IndexNow {host}: {len(urls[i:i + 9000])} URLs, respuesta {resp.status}")
        except Exception as e:  # 403 = la clave aún no está publicada; 429 = demasiadas peticiones
            print(f"IndexNow {host}: no se pudo avisar ({e}). No es grave: Bing también lee el sitemap.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clave", action="store_true")
    ap.add_argument("--avisar", action="store_true")
    ap.add_argument("--desde")
    ap.add_argument("--urls")
    ap.add_argument("--hoy", nargs="?", const="", help="avisa de las URLs del sitemap con lastmod de hoy (o de la fecha dada)")
    ap.add_argument("--salida", default="docs")
    ap.add_argument("--sitio")
    a = ap.parse_args()
    cfg = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    k = clave(cfg)
    if not k:
        print("IndexNow: falta indexnow_key en config.json")
        return
    sitio = (a.sitio or cfg["sitio"]).rstrip("/")
    if a.clave:
        escribir_clave(a.salida, k)
    if a.avisar:
        if a.hoy is not None:
            from datetime import datetime, timezone
            urls = cambiadas_hoy(a.salida, a.hoy or datetime.now(timezone.utc).date().isoformat())
        elif a.urls:
            urls = [u for u, _ in json.loads(Path(a.urls).read_text(encoding="utf-8"))]
        else:
            urls = cambiadas(a.desde or "HEAD~1", a.salida, sitio)
        avisar(sitio, k, urls)


if __name__ == "__main__":
    main()
