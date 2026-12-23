import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import fechas as F  # noqa: E402

PAG = ('<script type="application/ld+json">{"dateModified": "%(iso)s"}</script>'
       '<p>Faltan <b>%(n)d días</b> · in %(n)d days · <span>%(n)d d</span></p>'
       '<p>Page updated on <time datetime="%(iso)s">%(larga)s</time>.</p><p>Fecha fija: 25 de diciembre</p>')


def escribir(raiz, d, n, extra=""):
    (raiz / "x").mkdir(parents=True, exist_ok=True)
    (raiz / "x" / "index.html").write_text(PAG % {"iso": d.isoformat(), "n": n, "larga": F.formas_largas(d)[0]} + extra, encoding="utf-8")


class Fechas(unittest.TestCase):
    def test_conserva_fecha_si_solo_cambia_la_cuenta_de_dias(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            d1, d2 = date(2026, 12, 13), date(2026, 12, 14)
            escribir(raiz, d1, 12)
            self.assertEqual(F.estabilizar(raiz, "https://e.com", [["https://e.com/x/", d1.isoformat()]], d1), [["https://e.com/x/", "2026-12-13"]])
            escribir(raiz, d2, 11)
            self.assertEqual(F.estabilizar(raiz, "https://e.com", [["https://e.com/x/", d2.isoformat()]], d2), [["https://e.com/x/", "2026-12-13"]])
            html = (raiz / "x" / "index.html").read_text(encoding="utf-8")
            self.assertIn('"dateModified": "2026-12-13"', html)
            self.assertIn('<time datetime="2026-12-13">Sunday, December 13, 2026</time>', html)

    def test_cambio_real_toma_la_fecha_de_hoy(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            d1, d2 = date(2026, 12, 13), date(2026, 12, 14)
            escribir(raiz, d1, 12)
            F.estabilizar(raiz, "https://e.com", [["https://e.com/x/", d1.isoformat()]], d1)
            escribir(raiz, d2, 11, extra="<p>Nueva fecha oficial</p>")
            self.assertEqual(F.estabilizar(raiz, "https://e.com", [["https://e.com/x/", d2.isoformat()]], d2)[0][1], "2026-12-14")

    def test_primera_vez_respeta_la_fecha_de_publicacion(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            escribir(raiz, date(2026, 12, 13), 5)
            r = F.estabilizar(raiz, "https://e.com", [["https://e.com/x/", "2026-11-20"]], date(2026, 12, 13))
            self.assertEqual(r[0][1], "2026-11-20")
            self.assertEqual(json.loads((raiz / F.ARCHIVO).read_text())["https://e.com/x/"]["fecha"], "2026-11-20")

    def test_texto_fecha_mismo_estilo(self):
        hoy, d = date(2026, 12, 14), date(2026, 12, 1)
        self.assertEqual(F.texto_fecha("lunes 14 de diciembre de 2026", d, hoy), "martes 1 de diciembre de 2026")
        self.assertEqual(F.texto_fecha("14 de diciembre", d, hoy), "1 de diciembre")
        self.assertEqual(F.texto_fecha("Monday, December 14, 2026", d, hoy), "Tuesday, December 1, 2026")
        self.assertEqual(F.texto_fecha("Monday 14 December 2026", d, hoy), "Tuesday 1 December 2026")

    def test_fecha_fija_igual_a_hoy_no_cambia_al_dia_siguiente(self):
        d1, d2 = date(2026, 12, 22), date(2026, 12, 23)
        pag = lambda hoy, n: (f'<p>Checked on Tuesday, December 22, 2026.</p><p>{n} {"day" if n == 1 else "days"} to go</p>'
                              f'<p>{"tomorrow" if n == 1 else f"in {n} days"}</p>')
        self.assertEqual(F.huella(pag(d1, 2), d1), F.huella(pag(d2, 1), d2))

    def test_cuenta_desde_hoy_si_se_normaliza(self):
        d1, d2 = date(2026, 12, 22), date(2026, 12, 23)
        pag = lambda hoy, n: f"<p>{n} days, counting from {F.formas_largas(hoy)[0]}.</p>"
        self.assertEqual(F.huella(pag(d1, 40), d1), F.huella(pag(d2, 39), d2))

    def test_tira_de_proximas_no_cuenta(self):
        d = date(2026, 12, 22)
        a = '<main>X</main><section class="w proximas"><h2>Upcoming</h2><em data-f="2026-12-23">1 day</em></section>'
        b = '<main>X</main><section class="w proximas"><h2>Upcoming</h2><em data-f="2026-12-25">3 days</em></section>'
        self.assertEqual(F.huella(a, d), F.huella(b, d))

    def test_paso_a_v2_conserva_la_fecha(self):
        with tempfile.TemporaryDirectory() as t:
            raiz = Path(t)
            d1, d2 = date(2026, 12, 13), date(2026, 12, 14)
            escribir(raiz, d1, 12)
            txt = (raiz / "x" / "index.html").read_text(encoding="utf-8")
            (raiz / F.ARCHIVO).write_text(json.dumps({"https://e.com/x/": {"huella": F.huella_v1(txt, d1), "fecha": "2026-12-01"}}))
            escribir(raiz, d2, 11)
            self.assertEqual(F.estabilizar(raiz, "https://e.com", [["https://e.com/x/", d2.isoformat()]], d2)[0][1], "2026-12-01")
            self.assertEqual(json.loads((raiz / F.ARCHIVO).read_text())["https://e.com/x/"]["v"], F.VERSION)


class IndexNow(unittest.TestCase):
    def test_solo_urls_con_lastmod_de_hoy(self):
        import indexnow
        with tempfile.TemporaryDirectory() as t:
            Path(t, "sitemap.xml").write_text('<urlset><url><loc>https://e.com/a/</loc><lastmod>2026-12-23</lastmod></url>'
                                              '<url><loc>https://e.com/b/</loc><lastmod>2026-12-01</lastmod></url></urlset>')
            self.assertEqual(indexnow.cambiadas_hoy(t, "2026-12-23"), ["https://e.com/a/"])


if __name__ == "__main__":
    unittest.main()
