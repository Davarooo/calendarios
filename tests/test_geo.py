"""llms.txt, robots.txt y JSON-LD de la portada (scripts/geo.py)."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib import robotparser

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import geo  # noqa: E402

S = "https://thecalendartoday.test"


class TestGeo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.en = Path(cls.tmp.name) / "en"
        subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--hoy", "2026-12-23",
                        "--sitio", "https://calendariohoy.test", "--sitio-en", S, "--salida", str(cls.en)], check=True, capture_output=True)
        cls.llms = (cls.en / "llms.txt").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_robots_permite_a_todos(self):
        r = robotparser.RobotFileParser()
        r.parse((self.en / "robots.txt").read_text().splitlines())
        for b in geo.BOTS + ["Mediapartners-Google", "OtroBot"]:
            self.assertTrue(r.can_fetch(b, S + "/easter/"), b)
        self.assertEqual(r.site_maps(), [S + "/sitemap.xml"])

    def test_llms_enlaza_paginas_que_existen_y_sin_repetir(self):
        enlaces = re.findall(r"^- \[.*?\]\((\S+)\)$", self.llms, re.M)
        self.assertGreater(len(enlaces), 100)
        self.assertEqual(len(enlaces), len(set(enlaces)))
        mapa = (self.en / "sitemap.xml").read_text()
        for u in enlaces:
            self.assertIn(f"<loc>{u}</loc>", mapa)

    def test_los_datos_salen_de_las_paginas(self):
        datos = self.llms.split("## Key facts")[1].split("## Sources")[0].strip().splitlines()
        self.assertEqual(len(datos), len(geo.SITIOS["en"]["datos"]))
        for d in datos:
            ruta = re.search(r"\(" + S + r"/(.*?)/?\)$", d).group(1)
            pares = [f"- {q} {a}" for q, a in geo.preguntas((self.en / ruta / "index.html").read_text(encoding="utf-8"))]
            self.assertTrue(any(d.startswith(p) for p in pares), d)
            self.assertNotRegex(d, geo.VOLATIL)

    def test_portada_con_organizacion_y_sin_cambios_visibles(self):
        t = (self.en / "index.html").read_text(encoding="utf-8")
        self.assertEqual(t.count("data-geo>"), 1)
        self.assertLess(t.index("data-geo>"), t.index("</head>"))
        grafo = json.loads(re.search(r"data-geo>(.*?)</script>", t, re.S).group(1))["@graph"]
        self.assertEqual([x["@type"] for x in grafo], ["Organization", "WebSite"])
        self.assertTrue((self.en / grafo[0]["logo"]["url"].rsplit("/", 1)[1]).exists())
        self.assertNotIn("sameAs", grafo[0])


if __name__ == "__main__":
    unittest.main()
