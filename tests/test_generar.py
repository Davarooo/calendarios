import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import generar as g


class TestPuentes(unittest.TestCase):
    def test_jueves_y_viernes_santo_son_un_solo_bloque(self):
        p = g.calcular_puentes(2027, {"2027-03-25": "Jueves Santo", "2027-03-26": "Viernes Santo"})
        self.assertEqual(p, [{"tipo": "largo", "desde": "2027-03-25", "hasta": "2027-03-28", "dias": 4,
                              "fiestas": ["Jueves Santo", "Viernes Santo"]}])

    def test_puente_martes(self):
        p = g.calcular_puentes(2027, {"2027-10-12": "Fiesta Nacional de España"})
        self.assertEqual(p[0]["dia_puente"], "2027-10-11")
        self.assertEqual(p[0]["dias"], 4)

    def test_festivo_en_sabado_no_genera_nada(self):
        self.assertEqual(g.calcular_puentes(2027, {"2027-05-01": "Fiesta del Trabajo"}), [])


class TestExperimentoPDF(unittest.TestCase):
    """Prueba del '(PDF)' en el título (dic 2026): grupos sin solaparse y equilibrados."""
    def test_grupos_disjuntos_y_equilibrados(self):
        e = g._EXP
        for grupo in ("comunidades", "municipios"):
            sin, con = set(e[grupo]["sin_pdf"]), set(e[grupo]["con_pdf"])
            self.assertFalse(sin & con, grupo)
            self.assertLessEqual(abs(len(sin) - len(con)), 1, grupo)
        nuevos = set(e["comunidades"]["titulo_nuevo"])
        self.assertEqual(nuevos, set(g.TITULOS_SEO))
        self.assertFalse(nuevos & g.SIN_PDF)

    def test_titulo_segun_grupo(self):
        base = {"anio": 2027, "clave": "X", "total": 12}
        self.assertNotIn("(PDF)", g.titulo(dict(base, slug="castilla-la-mancha", region="Castilla-La Mancha")))
        self.assertIn("(PDF)", g.titulo(dict(base, slug="navarra", region="Navarra")))
        self.assertIn("(PDF)", g.titulo(dict(base, slug="municipio-nuevo", region="Nuevo")))  # fuera de la prueba: como siempre
        t, dsc = g.titulo(dict(base, slug="madrid", region="Comunidad de Madrid")), g.meta_desc(dict(base, slug="madrid", region="Comunidad de Madrid"))
        self.assertTrue(t.startswith("Calendario laboral Madrid 2027"))
        self.assertIn("Los 12 festivos", dsc)


if __name__ == "__main__":
    unittest.main()


class TestPinterest(unittest.TestCase):
    def test_meta_de_pinterest_en_el_head(self):
        import sitio
        doc = sitio.pagina("/estilo.css", "https://ejemplo.test", "Título", "Descripción", "https://ejemplo.test/x/", "<p>hola</p>")
        self.assertIn('<meta name="p:domain_verify" content="0340618c513fd910e8429e32921cc6ff"/>', doc.split("</head>")[0])


class TestFestivosComunes(unittest.TestCase):
    """Festivos de toda España: los que el BOE marca en las 19 columnas, con * o con ** (Reyes 2027)."""

    def setUp(self):
        import json
        raiz = Path(__file__).resolve().parent.parent
        self.base = json.loads((raiz / "data/es/festivos-2027.json").read_text())
        self.cfg = json.loads((raiz / "config.json").read_text())

    def test_2027_tiene_9_comunes_con_reyes(self):
        comunes = [f["fecha"] for f in self.base["fiestas"] if g.es_comun(f, self.base)]
        self.assertEqual(comunes, ["2027-01-01", "2027-01-06", "2027-03-26", "2027-05-01", "2027-10-12",
                                   "2027-11-01", "2027-12-06", "2027-12-08", "2027-12-25"])

    def test_jueves_santo_no_es_comun(self):
        jueves = next(f for f in self.base["fiestas"] if f["fecha"] == "2027-03-25")
        self.assertFalse(g.es_comun(jueves, self.base))  # no lo tienen Cataluña ni la Comunitat Valenciana

    def test_pagina_espana_cuenta_reyes_y_254_laborables(self):
        import json
        raiz = Path(__file__).resolve().parent.parent
        regiones = json.loads((raiz / "data/es/regiones.json").read_text(encoding="utf-8"))
        d = g.datos_region(self.base, "ES", self.cfg, regiones)
        self.assertEqual(d["total"], 9)
        self.assertEqual(d["totales_es"], 9)
        self.assertIn("2027-01-06", [f["fecha"] for f in d["fiestas"]])
        self.assertEqual(d["laborables_anio"], 254)
        self.assertEqual(d["con_islas"], ["Canarias"])
