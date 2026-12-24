import html, itertools, json, re, subprocess, sys, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import cuentas as c


class TestReglas(unittest.TestCase):
    def test_pascua_conocida(self):
        # Domingos de Resurrección publicados: 2026-04-05, 2027-03-28, 2028-04-16, 2030-04-21
        for y, esperado in [(2026, date(2026, 4, 5)), (2027, date(2027, 3, 28)), (2028, date(2028, 4, 16)), (2030, date(2030, 4, 21))]:
            self.assertEqual(c.pascua(y), esperado)

    def test_dia_madre_por_pais_2027(self):
        ev = next(e for e in json.loads((RAIZ / "data/cuentas/eventos.json").read_text(encoding="utf-8"))["eventos"] if e["id"] == "dia-madre")
        f = lambda p: c.fecha_de(ev["reglas"][p], 2027)
        self.assertEqual(f("co"), date(2027, 5, 9))    # 2.º domingo de mayo
        self.assertEqual(f("es"), date(2027, 5, 2))    # 1.er domingo de mayo
        self.assertEqual(f("mx"), date(2027, 5, 10))   # fijo
        self.assertEqual(f("ar"), date(2027, 10, 17))  # 3.er domingo de octubre

    def test_ultimo_domingo(self):
        self.assertEqual(c.fecha_de({"tipo": "enesimo", "mes": 5, "dia_semana": 6, "n": -1}, 2027), date(2027, 5, 30))
        self.assertEqual(c.fecha_de({"tipo": "enesimo", "mes": 12, "dia_semana": 6, "n": -1}, 2027), date(2027, 12, 26))

    def test_proxima_salta_de_anio(self):
        navidad = {"tipo": "fija", "mes": 12, "dia": 25}
        self.assertEqual(c.proxima(navidad, date(2026, 12, 25)), date(2026, 12, 25))
        self.assertEqual(c.proxima(navidad, date(2026, 12, 26)), date(2027, 12, 25))

    def test_describe_y_traslado(self):
        self.assertEqual(c.describe({"tipo": "enesimo", "mes": 6, "dia_semana": 6, "n": 3}), "el tercer domingo de junio")
        self.assertEqual(c.describe({"tipo": "enesimo", "mes": 4, "dia_semana": 5, "n": -1}), "el último sábado de abril")
        self.assertEqual(c.describe({"tipo": "fija", "mes": 5, "dia": 10}), "cada 10 de mayo")
        self.assertEqual(c.traslado_lunes(date(2027, 3, 19)), date(2027, 3, 22))
        self.assertEqual(c.traslado_lunes(date(2029, 3, 19)), date(2029, 3, 19))

    def test_reglas_con_fuentes(self):
        """Toda fecha que cambia por país debe citar fuentes y fecha de verificación."""
        for e in json.loads((RAIZ / "data/cuentas/eventos.json").read_text(encoding="utf-8"))["eventos"]:
            if "todos" not in e["reglas"]:
                self.assertTrue(e.get("fuentes"), e["id"])
                self.assertTrue(e.get("revisado"), e["id"])

    def test_dia_del_nino_y_padre_2027(self):
        ev = {e["id"]: e for e in json.loads((RAIZ / "data/cuentas/eventos.json").read_text(encoding="utf-8"))["eventos"]}
        f = lambda i, p: c.fecha_de(ev[i]["reglas"][p], 2027)
        self.assertEqual(f("dia-nino", "co"), date(2027, 4, 24))
        self.assertEqual(f("dia-nino", "ar"), date(2027, 8, 15))
        self.assertEqual(f("dia-padre", "mx"), date(2027, 6, 20))
        self.assertEqual(f("dia-padre", "es"), date(2027, 3, 19))

    def test_frases(self):
        self.assertEqual(c.frase_dias(1), ("Falta", "1", "día"))
        self.assertEqual(c.frase_dias(0)[0], "Es hoy")
        self.assertEqual(c.semanas_txt(166), "23 semanas y 5 días")
        self.assertEqual(c.semanas_txt(7), "1 semana")


class TestGenerador(unittest.TestCase):
    def test_genera_paginas_y_urls(self):
        with tempfile.TemporaryDirectory() as raiz:
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", "2026-11-24",
                            "--sitio", "https://ejemplo.test", "--salida", raiz], check=True, capture_output=True)
            tmp = Path(raiz) / "cuenta-regresiva"
            urls = json.loads((tmp / "urls.json").read_text(encoding="utf-8"))
            self.assertIn(["https://ejemplo.test/cuenta-regresiva/dia-de-la-madre/mexico/", "2026-11-24"], urls)
            nav = (tmp / "navidad/index.html").read_text(encoding="utf-8")
            self.assertIn("Faltan <b>31</b> días", nav)
            self.assertIn('data-fecha="2026-12-25"', nav)
            hombre = (tmp / "dia-del-hombre/colombia/index.html").read_text(encoding="utf-8")
            self.assertIn("¿Cuándo es el Día del Hombre 2027 en Colombia?", hombre)
            self.assertIn("<span>Día Internacional</span><strong>19 de noviembre</strong>", hombre)
            self.assertIn("lunes 22 de marzo de 2027", hombre)  # festivo de San José trasladado (Ley 51 de 1983)
            self.assertNotIn(" de el ", hombre)
            padre = (tmp / "dia-del-padre/mexico/index.html").read_text(encoding="utf-8")
            self.assertIn("En México, el Día del Padre 2027 es el domingo 20 de junio de 2027: se celebra el tercer domingo de junio.", padre)
            for u, _ in urls:
                ruta = Path(raiz) / u.split("https://ejemplo.test/")[1] / "index.html"
                self.assertTrue(ruta.exists(), u)
            # contador para insertar
            datos = json.loads((tmp / "datos.json").read_text(encoding="utf-8"))
            self.assertEqual(datos["eventos"]["navidad"]["fecha"], "2026-12-25")
            self.assertTrue((tmp / "contador.js").exists())
            self.assertIn('<meta name="p:domain_verify" content="0340618c513fd910e8429e32921cc6ff"/>', nav.split("</head>")[0])  # Pinterest también en calendariohoy.com
            self.assertIn('class="calendariohoy-contador"', (tmp / "insertar/index.html").read_text(encoding="utf-8"))

    def test_ingles(self):
        # El inglés vive en su propio dominio (thecalendartoday.com): se genera solo, en la raíz de la salida.
        with tempfile.TemporaryDirectory() as raiz:
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", "2026-11-24", "--idioma", "en",
                            "--sitio", "https://ejemplo.test", "--sitio-en", "https://thecalendartoday.test", "--salida", raiz],
                           check=True, capture_output=True)
            en = Path(raiz)
            uk = (en / "mothers-day/uk/index.html").read_text(encoding="utf-8")
            self.assertIn("When is Mother&#x27;s Day 2027 in the UK?", uk)
            self.assertIn("Sunday 7 March 2027", uk)  # Mothering Sunday 2027, formato británico
            us = (en / "mothers-day/us/index.html").read_text(encoding="utf-8")
            self.assertIn("Sunday, May 9, 2027", us)
            pancake = (en / "pancake-day/index.html").read_text(encoding="utf-8")
            self.assertIn("Tuesday 9 February 2027", pancake)
            thanks = (en / "thanksgiving/index.html").read_text(encoding="utf-8")
            self.assertIn("Thursday, November 26, 2026", thanks)
            self.assertIn("<b>2</b> days to go", thanks)
            self.assertIn('lang="en"', thanks)
            memorial = (en / "memorial-day/index.html").read_text(encoding="utf-8")
            self.assertIn("Monday, May 31, 2027", memorial)
            for slug in ("about", "privacy", "contact"):
                self.assertTrue((en / slug / "index.html").exists())
            self.assertEqual((en / "CNAME").read_text(encoding="utf-8").strip(), "thecalendartoday.test")
            # Verificación de Pinterest en el <head> de todas las páginas en inglés
            meta_p = '<meta name="p:domain_verify" content="0340618c513fd910e8429e32921cc6ff"/>'
            htmls = list(en.rglob("index.html"))
            self.assertTrue(htmls)
            for h in htmls:
                cab = h.read_text(encoding="utf-8").split("</head>")[0]
                self.assertIn(meta_p, cab, h)


class TestFechasNuevas(unittest.TestCase):
    def test_misma_fecha_mismos_dias_aunque_cambie_la_zona(self):
        # 02:00 UTC: en Londres ya es 16 dic y en EE. UU. todavía 15 dic. Pancake Day (Reino Unido) y
        # Mardi Gras (EE. UU.) caen el mismo día, así que las listas deben mostrar los mismos días.
        import re
        with tempfile.TemporaryDirectory() as raiz:
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--ahora", "2026-12-16T02:00:00+00:00",
                            "--idioma", "en", "--sitio", "https://ejemplo.test", "--sitio-en", "https://thecalendartoday.test",
                            "--salida", raiz], check=True, capture_output=True)
            cuentas = {}
            for h in Path(raiz).rglob("index.html"):
                for f, txt in re.findall(r'<em data-f="(\d{4}-\d{2}-\d{2})">([^<]*)</em>', h.read_text(encoding="utf-8")):
                    cuentas.setdefault(f, set()).add(txt)
            self.assertIn("2027-02-09", cuentas)
            for f, textos in cuentas.items():
                self.assertEqual(len(textos), 1, (f, textos))

    def test_traslado_y_lista(self):
        from cuentas import fecha_de, proxima
        self.assertEqual(fecha_de({"tipo": "fija", "mes": 1, "dia": 6, "traslado": "lunes"}, 2027), date(2027, 1, 11))
        self.assertEqual(fecha_de({"tipo": "fija", "mes": 1, "dia": 6, "traslado": "lunes"}, 2031), date(2031, 1, 6))  # ya es lunes
        lista = {"tipo": "fechas", "fechas": ["2026-12-21"]}
        fin = {"tipo": "fechas", "fechas": ["2027-01-05"]}
        self.assertEqual(proxima(lista, date(2026, 12, 30), fin), date(2026, 12, 21))  # en curso
        self.assertIsNone(fecha_de(lista, 2028))

    def test_vacaciones_sep_estados(self):
        for hoy, esperado in (("2026-11-25", "Faltan <b>26</b> días"), ("2026-12-28", ">En curso<"), ("2027-01-20", ">Terminaron<")):
            with tempfile.TemporaryDirectory() as raiz:
                subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", hoy,
                                "--sitio", "https://ejemplo.test", "--salida", raiz], check=True, capture_output=True)
                pag = (Path(raiz) / "cuenta-regresiva/vacaciones-de-invierno-sep/index.html").read_text(encoding="utf-8")
                self.assertIn(esperado, pag, hoy)
                self.assertNotIn("(-", pag)
                reyes = (Path(raiz) / "cuenta-regresiva/dia-de-reyes/index.html").read_text(encoding="utf-8")
                self.assertIn("lunes 11 de enero de 2027" if hoy < "2027-01-06" else "2028", reyes)


class TestInglesDominioPropio(unittest.TestCase):
    def test_sitio_independiente(self):
        with tempfile.TemporaryDirectory() as raiz:
            en = Path(raiz) / "en"
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--hoy", "2026-11-24",
                            "--sitio", "https://calendariohoy.test", "--sitio-en", "https://thecalendartoday.test", "--salida", str(en)],
                           check=True, capture_output=True)
            self.assertEqual((en / "CNAME").read_text().strip(), "thecalendartoday.test")
            for f in ("index.html", "christmas/index.html", "about/index.html", "embed/index.html", "sitemap.xml", "robots.txt", "cuentas.css", "contador.js", "404.html"):
                self.assertTrue((en / f).exists(), f)
            pag = (en / "pancake-day/index.html").read_text(encoding="utf-8")
            self.assertIn('rel="canonical" href="https://thecalendartoday.test/pancake-day/"', pag)
            self.assertIn('href="https://calendariohoy.test/cuenta-regresiva/">En español', pag)
            self.assertNotIn("calendariohoy.test/en/", pag)
            # segunda ejecución sobre la misma carpeta: se regenera sin error
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--hoy", "2026-11-25",
                            "--sitio", "https://calendariohoy.test", "--sitio-en", "https://thecalendartoday.test", "--salida", str(en)],
                           check=True, capture_output=True)

    def test_hojas_imprimibles(self):
        """Dic 2026: cada página-lista lleva su calendario 2027 en PNG y PDF, con alt, og:image, ImageObject y sitemap de imágenes."""
        import hashlib
        import re
        from PIL import Image
        paginas = (["us-federal-holidays", "full-moon-calendar"]
                   + [f"us-state-holidays/{e['slug']}" for e in json.loads((RAIZ / "data/cuentas/en/estados-us.json").read_text())["estados"]]
                   + [f"statutory-holidays/{j['slug']}" for j in json.loads((RAIZ / "data/cuentas/en/canada.json").read_text())["jurisdicciones"]]
                   + [f"uk-bank-holidays/{n}" for n in ("england-and-wales", "scotland", "northern-ireland")])
        with tempfile.TemporaryDirectory() as raiz:
            huellas = []
            for k in range(2):
                en = Path(raiz) / f"en{k}"
                subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--hoy", "2026-12-15",
                                "--sitio-en", "https://thecalendartoday.test", "--salida", str(en)], check=True, capture_output=True)
                huellas.append({p.relative_to(en).as_posix(): hashlib.sha1(p.read_bytes()).hexdigest() for p in en.rglob("*-calendar*.p*")})
            self.assertEqual(huellas[0], huellas[1], "misma entrada, mismos bytes: si no, git sube imágenes nuevas cada día")
            mapa = (en / "sitemap.xml").read_text(encoding="utf-8")
            for pg in paginas:
                html_ = (en / pg / "index.html").read_text(encoding="utf-8")
                img = re.search(r'<img src="(https://thecalendartoday.test/[^"]+-2027(?:-calendar)?\.png)" alt="([^"]{40,})"', html_)
                self.assertIsNotNone(img, pg)
                nombre = img.group(1).rsplit("/", 1)[1]
                self.assertIn("2027", img.group(2), pg)
                png = en / pg / nombre
                self.assertEqual(Image.open(png).size, (1275, 1650), pg)
                self.assertTrue(png.with_suffix(".pdf").exists(), pg)
                self.assertIn(f'<meta property="og:image" content="{img.group(1)}">', html_)
                self.assertIn('"primaryImageOfPage": {"@type": "ImageObject"', html_)
                self.assertIn(f"<image:loc>{img.group(1)}</image:loc>", mapa)
            fed = (en / "us-federal-holidays/index.html").read_text(encoding="utf-8")
            self.assertIn("with the 12 federal days off marked", fed)  # 11 + viernes 31 dic 2027 (Año Nuevo 2028 cae en sábado)
            ont = (en / "statutory-holidays/ontario/index.html").read_text(encoding="utf-8")
            self.assertIn("with all 9 stat holidays marked", ont)

    def test_no_borra_carpeta_ajena(self):
        with tempfile.TemporaryDirectory() as raiz:
            (Path(raiz) / "importante.txt").write_text("no borrar")
            r = subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--sitio-en", "https://x.test", "--salida", raiz],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue((Path(raiz) / "importante.txt").exists())

    def test_espanol_sin_ingles_cuando_es_aparte(self):
        with tempfile.TemporaryDirectory() as raiz:
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", "2026-11-24",
                            "--sitio", "https://calendariohoy.test", "--sitio-en", "https://thecalendartoday.test", "--salida", raiz],
                           check=True, capture_output=True)
            self.assertFalse((Path(raiz) / "en").exists())
            portada = (Path(raiz) / "cuenta-regresiva/index.html").read_text(encoding="utf-8")
            self.assertIn('hreflang="en" href="https://thecalendartoday.test/"', portada)


if __name__ == "__main__":
    unittest.main()


# ---------- Festivos de Canadá ----------
def test_victoria_day_lunes_antes_del_25():
    from datetime import date
    r = {"tipo": "lunes_antes", "mes": 5, "dia": 25}
    assert c.fecha_de(r, 2026) == date(2026, 5, 18)  # el 25 es lunes: cuenta el lunes anterior
    assert c.fecha_de(r, 2027) == date(2027, 5, 24)
    assert c.fecha_de(r, 2025) == date(2025, 5, 19)


def test_canada_day_domingo_pasa_al_lunes():
    from datetime import date
    r = {"tipo": "fija", "mes": 7, "dia": 1, "domingo": "lunes"}
    assert c.fecha_de(r, 2029) == date(2029, 7, 2)
    assert c.fecha_de(r, 2027) == date(2027, 7, 1)


def test_canada_cuentas_oficiales():
    import json
    d = json.loads((c.RAIZ / "data/cuentas/en/canada.json").read_text(encoding="utf-8"))
    n = {j["corto"]: len(j["festivos"]) for j in d["jurisdicciones"]}
    assert n == {"ON": 9, "BC": 11, "AB": 9, "QC": 8, "SK": 10, "MB": 9, "NS": 6, "NB": 8, "PE": 8, "NL": 6,
                 "YT": 11, "NT": 11, "NU": 11, "Federal": 10}
    for j in d["jurisdicciones"]:
        assert j["fuentes"], j["slug"]
        for x in j["festivos"]:
            assert (x if isinstance(x, str) else x[0]) in d["festivos"]


def test_puentes_canada():
    from datetime import date
    c.set_idioma("en")
    p = c._ca_puentes([("Canada Day", date(2027, 7, 1))], date(2027, 1, 1), date(2027, 12, 31))
    assert p == [("Canada Day", date(2027, 7, 1), date(2027, 7, 4), 4, [date(2027, 7, 2)])]
    p = c._ca_puentes([("Christmas Day", date(2029, 12, 25)), ("Boxing Day", date(2029, 12, 26))], date(2029, 1, 1), date(2029, 12, 31))
    assert p == [("Christmas Day and Boxing Day", date(2029, 12, 22), date(2029, 12, 26), 5, [date(2029, 12, 24)])]
    assert c._ca_puentes([("Victoria Day", date(2027, 5, 24))], date(2027, 1, 1), date(2027, 12, 31))[0][4] == []


def test_hoy_federal_y_bancos_2027():
    # OPM: Juneteenth 2027 (sábado) se toma el viernes 18-jun; la Reserva Federal (K.8) abre ese viernes.
    # Navidad 2027 (sábado): oficinas federales cierran el 24-dic, bancos abren. 4 de julio 2027 (domingo): ambos cierran el lunes 5.
    from datetime import date
    c.set_idioma("en")
    u = {"en_root": "https://thecalendartoday.com", "es_base": "https://calendariohoy.com/cuenta-regresiva"}
    d = c._hoy_datos(u, date(2027, 1, 2))
    fed, ban = d["us"]["d"], d["us-banks"]["d"]
    assert "2027-06-18" in fed and "2027-06-18" not in ban
    assert "2027-12-24" in fed and "2027-12-24" not in ban
    assert "2027-07-05" in fed and "2027-07-05" in ban
    assert "2027-12-31" in fed and "2027-12-31" not in ban  # Año Nuevo 2028 cae sábado
    assert "2027-11-25" in fed and "2027-11-25" in ban      # Thanksgiving, cuarto jueves
    assert d["uk-england-and-wales"]["d"]["2027-12-28"][0].startswith("Boxing Day")  # sustituto de GOV.UK


class TestSueltas(unittest.TestCase):
    """unittest no recoge las funciones test_* sueltas; esta clase las corre para que también frenen la publicación."""
    def test_funciones_sueltas(self):
        sueltas = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
        self.assertGreaterEqual(len(sueltas), 5)
        for f in sueltas:
            with self.subTest(f.__name__):
                f()


def test_hoy_es_comunidades_e_islas():
    from datetime import date
    d = c._hoy_datos_es("https://calendariohoy.com", date(2026, 12, 7))
    assert "2026-12-07" in d["castilla-y-leon"]["d"] and "2026-12-07" not in d["cataluna"]["d"]
    assert "2026-12-07" not in d["es"]["d"] and "2026-12-08" in d["es"]["d"]
    assert d["cataluna"]["d"]["2026-12-26"][0] == "San Esteban"
    assert d["canarias-tenerife"]["d"]["2027-02-02"][0] == "Virgen de la Candelaria"
    assert "2027-02-02" not in d["canarias"]["d"] and "2027-03-26" in d["canarias-tenerife"]["d"]


# ---------- Fechas de pago de beneficios (data/cuentas/en/beneficios.json) ----------
_AB_FEST = {date(*x) for x in [  # días no hábiles del Gobierno de Alberta (incluye el 30 de septiembre, que su tabla de 2026 salta)
    (2026, 1, 1), (2026, 2, 16), (2026, 4, 3), (2026, 4, 6), (2026, 5, 18), (2026, 7, 1), (2026, 8, 3), (2026, 9, 7), (2026, 9, 30), (2026, 10, 12),
    (2026, 11, 11), (2026, 12, 25), (2026, 12, 28), (2027, 1, 1), (2027, 2, 15), (2027, 3, 26), (2027, 3, 29), (2027, 5, 24), (2027, 7, 1),
    (2027, 8, 2), (2027, 9, 6), (2027, 9, 30), (2027, 10, 11), (2027, 11, 11), (2027, 12, 27), (2027, 12, 28)]}


def _ben():
    d = json.loads((c.RAIZ / "data/cuentas/en/beneficios.json").read_text(encoding="utf-8"))
    return {p["slug"]: p for p in d["paginas"]}


def test_beneficios_estructura_y_fuentes():
    oficiales = ("alberta.ca", "ontario.ca", "dfas.mil", "law.cornell.edu", "va.gov", "federalreserve.gov")
    for slug, p in _ben().items():
        assert p["fuentes"] and all(u.startswith("https://") and any(o in u for o in oficiales) for _, u in p["fuentes"]), slug
        ids = [x["id"] for x in p["columnas"]]
        for col in ids:
            fs = [c._ben_fecha(f["fechas"][col])[0] for f in p["filas"] if col in f["fechas"]]
            assert fs == sorted(fs) and len(fs) >= 12, (slug, col)
            assert all(f.weekday() < 5 for f in fs), (slug, col)


def test_aish_regla_oficial():
    # Tabla oficial de alberta.ca (revisada el 9-dic-2026): mes de asistencia -> fecha de pago. Diciembre (pago de enero) es especial.
    of = {2: "2026-01-27", 3: "2026-02-24", 4: "2026-03-26", 5: "2026-04-27", 6: "2026-05-26", 7: "2026-06-25", 8: "2026-07-28",
          9: "2026-08-26", 10: "2026-09-24", 11: "2026-10-27", 12: "2026-11-25"}
    for m, f in of.items():
        assert c._ben_habiles_antes(date(2026, m, 1), 4, _AB_FEST) == date.fromisoformat(f), m
    p = _ben()["aish-payment-dates"]
    meses = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    oficiales_aish = {"January 2027": ("2026-12-18", "2026-12-22"), "December 2026": ("2026-11-25", "2026-11-25")}
    for fila in p["filas"]:
        if fila["mes"] in oficiales_aish:
            assert (fila["fechas"]["aish"], fila["fechas"]["is"]) == oficiales_aish[fila["mes"]]
            continue
        nombre, y = fila["mes"].split()
        esperada = c._ben_habiles_antes(date(int(y), meses.index(nombre) + 1, 1), 4, _AB_FEST)
        for col in ("aish", "is"):
            f, est = c._ben_fecha(fila["fechas"][col])
            assert est and f == esperada, (fila["mes"], col)


def test_militar_y_va():
    banco = c._us_festivos_banco(2025, 2028)
    # Tabla oficial DFAS 2026 de servicio activo: la regla (día hábil anterior al 15 y al 1) la reproduce.
    dfas26 = {1: ("2026-01-15", "2026-01-30"), 2: ("2026-02-13", "2026-02-27"), 3: ("2026-03-13", "2026-04-01"), 4: ("2026-04-15", "2026-05-01"),
              5: ("2026-05-15", "2026-06-01"), 6: ("2026-06-15", "2026-07-01"), 7: ("2026-07-15", "2026-07-31"), 8: ("2026-08-14", "2026-09-01"),
              9: ("2026-09-15", "2026-10-01"), 10: ("2026-10-15", "2026-10-30"), 11: ("2026-11-13", "2026-12-01"), 12: ("2026-12-15", "2026-12-31")}
    for m, (mid, eom) in dfas26.items():
        sig = date(2026 + (m == 12), m % 12 + 1, 1)
        assert c._ssa_habil(date(2026, m, 15), banco) == date.fromisoformat(mid), m
        assert c._ssa_habil(sig, banco) == date.fromisoformat(eom), m
    mil = _ben()["military-pay-dates"]["filas"]
    for i, fila in enumerate(mil[1:], 1):
        f = fila["fechas"]
        assert c._ben_fecha(f["mid"]) == (c._ssa_habil(date(2027, i, 15), banco), True), fila["mes"]
        assert c._ben_fecha(f["eom"])[0] == date.fromisoformat(f["ret"]), fila["mes"]  # coincide con la tabla oficial de retirados
    va = _ben()["va-payment-dates"]["filas"]
    assert [x["fechas"]["va"] for x in va] == [x["fechas"]["ret"] for x in mil]  # 38 U.S.C. 5120(e) = misma regla que DFAS retirados
    meses = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    for x in va:
        nombre, y = x["mes"].split()
        m, y = meses.index(nombre) + 1, int(y)
        assert c._ssa_habil(date(y + (m == 12), m % 12 + 1, 1), banco) == date.fromisoformat(x["fechas"]["va"]), x["mes"]

def test_beneficios_genera_paginas():
    with tempfile.TemporaryDirectory() as raiz:
        subprocess.run([sys.executable, str(c.RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", "2026-12-09", "--idioma", "en",
                        "--sitio", "https://ejemplo.test", "--sitio-en", "https://thecalendartoday.test", "--salida", raiz], check=True, capture_output=True)
        r = Path(raiz)
        aish = (r / "aish-payment-dates/index.html").read_text(encoding="utf-8")
        assert "Next payment: <b>AISH and ADAP</b>, Friday, December 18, 2026" in aish
        assert 'class="est"' in aish and "alberta.ca/aish-adap-and-income-support-payment-dates" in aish
        ow = (r / "ontario-works-payment-dates/index.html").read_text(encoding="utf-8")
        assert "Thursday, December 31, 2026" in ow and 'class="est"' not in ow
        assert "Tuesday, December 22, 2026" in (r / "odsp-payment-dates/index.html").read_text(encoding="utf-8")
        assert "Tuesday, December 15, 2026" in (r / "military-pay-dates/index.html").read_text(encoding="utf-8")
        assert "DTSTART;VALUE=DATE:20261231" in (r / "va-payment-dates/payment-dates.ics").read_text(encoding="utf-8")
        mapa = (r / "sitemap.xml").read_text(encoding="utf-8")
        for s in ("aish", "odsp", "ontario-works"):
            assert f"/{s}-payment-dates/" in mapa
        assert "/military-pay-dates/" in mapa and "/va-payment-dates/" in mapa


def test_luna_llena_nombres_2027():
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    import luna as LN
    ev, origen = LN.fases_rango(2027, 2027)
    assert origen[2027] == "usno"
    llenas = [d for d, f in ev if f == 2]
    n = c._luna_nombres(llenas, ZoneInfo("America/New_York"))
    assert len(llenas) == 12 and "Blue Moon" not in n.values()
    sep = next(d for d in llenas if d.month == 9)
    assert n[sep] == "Harvest Moon" and sep == datetime(2027, 9, 15, 23, 3, tzinfo=timezone.utc)
    assert n[next(d for d in llenas if d.month == 10)] == "Hunter's Moon"


def test_luna_llena_genera_pagina():
    with tempfile.TemporaryDirectory() as raiz:
        subprocess.run([sys.executable, str(c.RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", "2026-12-12", "--idioma", "en",
                        "--sitio", "https://ejemplo.test", "--sitio-en", "https://thecalendartoday.test", "--salida", raiz], check=True, capture_output=True)
        r = Path(raiz)
        p = (r / "full-moon-calendar/index.html").read_text(encoding="utf-8")
        assert "Cold Moon on Wednesday, December 23, 2026, at 8:28 p.m. ET" in p
        assert "1:28 a.m. GMT on Thu, Dec 24" in p and "aa.usno.navy.mil/api/moon/phases/year?year=2027" in p
        assert "Full moon calendar 2027" in p and "Hunter&#x27;s Moon" in p
        assert 'class="lunag"' in p and "Moon phases this month: December 2026" in p and "2027 at a glance" in p and "data-k=" in p
        assert "DTSTART;VALUE=DATE:20261223" in (r / "full-moon-calendar/full-moons.ics").read_text(encoding="utf-8")
        assert "/full-moon-calendar/" in (r / "sitemap.xml").read_text(encoding="utf-8")


def test_beneficios_montos():
    pags = _ben()
    va = pags["va-payment-dates"]["montos"]
    assert va["fuente"][1].startswith("https://www.va.gov/")
    solo = [float(f[1].strip("$").replace(",", "")) for f in va["filas"]]
    pareja = [float(f[2].strip("$").replace(",", "")) for f in va["filas"]]
    assert solo == sorted(solo) and len(solo) == 10 and all(p >= s for s, p in zip(solo, pareja))
    assert solo[-1] == 4080.37  # va.gov, vigente desde el 1-dic-2026
    for slug in ("odsp-payment-dates", "ontario-works-payment-dates"):
        assert pags[slug]["montos"]["fuente"][1].startswith("https://www.ontario.ca/")


def test_ramadan_genera_pagina():
    with tempfile.TemporaryDirectory() as raiz:
        subprocess.run([sys.executable, str(c.RAIZ / "scripts/cuentas.py"), "--forzar", "--hoy", "2026-12-13", "--idioma", "en",
                        "--sitio", "https://ejemplo.test", "--sitio-en", "https://thecalendartoday.test", "--salida", raiz], check=True, capture_output=True)
        r = Path(raiz)
        p = (r / "ramadan/index.html").read_text(encoding="utf-8")
        assert "expected to begin on Monday, February 8, 2027" in p and "Tuesday, March 9, 2027" in p and "Wednesday, March 10, 2027" in p
        assert "Sat, Feb 6, 3:56 p.m." in p and "Mon, Mar 8, 9:29 a.m." in p  # conjunciones USNO (UTC)
        assert "depend on the sighting of the moon" in p and "khaleejtimes.com" in p
        ics = (r / "ramadan/ramadan-2027.ics").read_text(encoding="utf-8")
        assert "DTSTART;VALUE=DATE:20270208" in ics and "DTSTART;VALUE=DATE:20270309" in ics
        assert "/ramadan/" in (r / "sitemap.xml").read_text(encoding="utf-8")


class TestContenidoPropio(unittest.TestCase):
    """Textos propios en inglés (dic 2026, tras el rechazo de AdSense por contenido de bajo valor)."""
    @classmethod
    def setUpClass(cls):
        cls.cont = json.loads((RAIZ / "data/cuentas/en/contenido.json").read_text(encoding="utf-8"))
        cls.eventos = json.loads((RAIZ / "data/cuentas/en/eventos.json").read_text(encoding="utf-8"))["eventos"]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.en = Path(cls.tmp.name)
        subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--hoy", "2026-12-24",
                        "--sitio", "https://calendariohoy.test", "--sitio-en", "https://thecalendartoday.test", "--salida", str(cls.en)],
                       check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_cada_evento_tiene_texto_y_fuente(self):
        claves = {e["id"] for e in self.eventos} | {f"{e['slug']}/{p}" for e in self.eventos if len(e["reglas"]) > 1 for p in e["reglas"]}
        self.assertEqual(set(self.cont["eventos"]), claves)
        for k, x in self.cont["eventos"].items():
            self.assertGreaterEqual(len(json.dumps(x["secciones"], ensure_ascii=False).split()), 150, k)
            self.assertTrue(x["fuentes"], k)
            for s in x["secciones"]:
                for b in s["bloques"]:
                    if isinstance(b, dict) and "tabla" in b:
                        self.assertEqual(len({len(f) for f in b["tabla"]}), 1, (k, s["h2"]))

    def test_enlaces_del_texto_existen(self):
        for ruta in set(re.findall(r"\]\((/[^)]*)\)", json.dumps([self.cont["eventos"], self.cont["portadas"]]))):
            self.assertTrue((self.en / ruta.strip("/") / "index.html").exists(), ruta)

    def test_navidad_2026_orden_ejecutiva_y_50_estados(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(RAIZ / "scripts/cuentas.py"), "--forzar", "--idioma", "en", "--hoy", "2026-12-24", "--salida", tmp],
                           check=True, capture_output=True)
            leer = lambda p: (Path(tmp) / p / "index.html").read_text(encoding="utf-8")
            nav, hoy_ = leer("christmas-holidays"), leer("is-today-a-holiday")
            self.assertIn("15 of 50", nav)
            self.assertNotRegex(nav + hoy_, r"of 10<|ten largest|10 largest")
            self.assertIn("federal offices are closed by executive order", nav)
            self.assertIn('id="h-r" aria-live="polite">Yes.', hoy_)
            self.assertIn("Banks that follow the Federal Reserve schedule are open.", hoy_)

    def test_estados_con_texto_propio(self):
        est = json.loads((RAIZ / "data/cuentas/en/estados-us.json").read_text(encoding="utf-8"))["estados"]
        cont = json.loads((RAIZ / "data/cuentas/en/contenido-estados.json").read_text(encoding="utf-8"))["estados"]
        self.assertEqual(set(cont), {e["slug"] for e in est})
        for ruta in set(re.findall(r"\]\((/[^)]*)\)", json.dumps(cont))):
            self.assertTrue((self.en / ruta.strip("/") / "index.html").exists(), ruta)
        huellas = {}
        for e in est:
            h = (self.en / "us-state-holidays" / e["slug"] / "index.html").read_text(encoding="utf-8")
            for s in cont[e["slug"]]["secciones"]:
                self.assertGreater(len(s["bloques"]), 0, e["slug"])
                if s.get("anio", 2027) == 2027:
                    self.assertIn(f"<h2>{html.escape(s['h2'], quote=False)}</h2>", html.unescape(h).replace("&", "&amp;"), e["slug"])
            principal = re.sub(r"<(script|style|svg).*?</\1>", " ", h[h.index("<main"):h.index("</main>")], flags=re.S)
            self.assertNotIn("**", principal, e["slug"])
            pal = re.findall(r"\w+", re.sub(r"\d+", "#", re.sub(r"<[^>]+>", " ", principal).lower()))
            huellas[e["slug"]] = {tuple(pal[i:i + 5]) for i in range(len(pal) - 4)}
        for a, b in itertools.combinations(huellas, 2):  # antes del texto propio llegaban a 0,66
            self.assertLess(len(huellas[a] & huellas[b]) / len(huellas[a] | huellas[b]), 0.4, (a, b))

    def test_provincias_y_naciones_con_texto_propio(self):
        cont = json.loads((RAIZ / "data/cuentas/en/contenido-lugares.json").read_text(encoding="utf-8"))
        ca = {j["slug"] for j in json.loads((RAIZ / "data/cuentas/en/canada.json").read_text(encoding="utf-8"))["jurisdicciones"]}
        self.assertEqual(set(cont["canada"]), ca)
        self.assertEqual({f[0] for f in cont["comparar_pago"]}, ca)
        self.assertEqual(set(cont["uk"]), {n["slug"] for n in c.UK_NACIONES})
        for grupo, carpeta in (("canada", "statutory-holidays"), ("uk", "uk-bank-holidays")):
            huellas = {}
            for slug, x in cont[grupo].items():
                h = (self.en / carpeta / slug / "index.html").read_text(encoding="utf-8")
                self.assertIn(html.escape(x["secciones"][0]["h2"], quote=False), html.unescape(h).replace("&", "&amp;"), slug)
                self.assertIn(html.escape(x["faq"][0][0], quote=False), html.unescape(h).replace("&", "&amp;"), slug)
                principal = re.sub(r"<(script|style|svg).*?</\1>", " ", h[h.index("<main"):h.index("</main>")], flags=re.S)
                self.assertNotIn("**", principal, slug)
                pal = re.findall(r"\w+", re.sub(r"\d+", "#", re.sub(r"<[^>]+>", " ", principal).lower()))
                huellas[slug] = {tuple(pal[i:i + 5]) for i in range(len(pal) - 4)}
            for a, b in itertools.combinations(huellas, 2):  # antes llegaban a 0,64
                self.assertLess(len(huellas[a] & huellas[b]) / len(huellas[a] | huellas[b]), 0.42, (a, b))

    def test_planificador_de_puentes(self):
        fest = {date(2027, 11, 11): "x", date(2027, 11, 25): "y", date(2027, 12, 24): "z", date(2027, 12, 31): "w"}
        cands = c.puentes_candidatos(fest, date(2027, 11, 1), date(2027, 12, 31))
        self.assertIn((date(2027, 11, 11), date(2027, 11, 14), 4, 1), cands)     # jueves festivo + viernes pedido
        self.assertIn((date(2027, 12, 24), date(2028, 1, 2), 10, 4), cands)      # une Navidad y Año Nuevo
        self.assertNotIn((date(2027, 11, 6), date(2027, 11, 7), 2, 0), cands)    # un fin de semana normal no cuenta
        for n in (0, 1, 2, 5, 10):
            plan = c.puentes_plan(cands, n)
            self.assertLessEqual(sum(x[3] for x in plan), n)
            for a, b in zip(plan, plan[1:]):
                self.assertLess(a[1], b[0])
            if n <= 2:  # contra todas las combinaciones posibles
                buenas = max(sum(x[2] for x in combo) for k in range(len(cands) + 1 if len(cands) < 9 else 5) for combo in itertools.combinations([x for x in cands if x[3] <= n], k)
                             if sum(x[3] for x in combo) <= n and all(p[1] < q[0] for p, q in zip(sorted(combo), sorted(combo)[1:])))
                self.assertEqual(sum(x[2] for x in plan), buenas)
        h = (self.en / "long-weekends" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Long weekend planner", h)
        self.assertNotIn("%DATOS%", h)

    def test_vecinos_reciprocos_y_uno_de_enero_en_sabado(self):
        for a, vs in c.VECINOS_US.items():
            for b in vs:
                self.assertIn(a, c.VECINOS_US[b])
        est = {e["slug"]: e for e in json.loads((RAIZ / "data/cuentas/en/estados-us.json").read_text(encoding="utf-8"))["estados"]}
        cierres = lambda s: {x["cierre"] for x in c.lista_estado(est[s], 2027)}
        for s in ("florida", "ohio", "illinois"):
            self.assertIn(date(2027, 12, 31), cierres(s))
        for s in ("california", "texas"):
            self.assertNotIn(date(2027, 12, 31), cierres(s))

    def test_se_pinta_y_no_deja_marcas(self):
        for f in (self.en / "easter/index.html", self.en / "mothers-day/uk/index.html", self.en / "index.html", self.en / "us-state-holidays/index.html"):
            h = f.read_text(encoding="utf-8")
            self.assertIn('<section class="txt">', h, f)
            self.assertNotIn("**", re.sub(r"<script.*?</script>", "", h, flags=re.S), f)

    def test_father_fusionada_y_embed_fuera_de_google(self):
        mapa = (self.en / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("https://thecalendartoday.test/fathers-day/</loc>", mapa)
        for v in ("us", "uk"):
            self.assertNotIn(f"/fathers-day/{v}/", mapa)
            h = (self.en / f"fathers-day/{v}/index.html").read_text(encoding="utf-8")
            self.assertIn('url=https://thecalendartoday.test/fathers-day/"', h)
        self.assertNotIn("/embed/", mapa)
        self.assertIn('content="noindex, follow"', (self.en / "embed/index.html").read_text(encoding="utf-8"))
        # los contadores ya insertados en otras webs siguen funcionando
        d = json.loads((self.en / "datos.json").read_text(encoding="utf-8"))["eventos"]
        self.assertEqual(d["fathers-day-us"]["fecha"], d["fathers-day"]["fecha"])
        self.assertEqual(d["fathers-day-uk"]["url"], "https://thecalendartoday.test/fathers-day/")


class TestSeoPropio(unittest.TestCase):
    """Títulos y descripciones propios (dic 2026): que quepan sin que recortar_meta los corte."""
    def test_largos(self):
        ev = json.loads((RAIZ / "data/cuentas/en/eventos.json").read_text(encoding="utf-8"))
        es = json.loads((RAIZ / "data/cuentas/en/estados-us.json").read_text(encoding="utf-8"))
        lista = ev["eventos"] if isinstance(ev, dict) else ev
        for x in lista + es["estados"]:
            for anio, v in x.get("seo", {}).items():
                if int(anio) < 2027:  # first-day-of-winter 2026 (200 car.) caduca el 21 dic 2026
                    continue
                self.assertLessEqual(len(v["desc"]), c.META_MAX, (x["slug"], anio))
                self.assertLessEqual(len(v["titulo"]), 75, (x["slug"], anio))

    def test_enlaces_extra_validos(self):
        ids = {x["id"] for x in (lambda d: d["eventos"] if isinstance(d, dict) else d)(json.loads((RAIZ / "data/cuentas/en/eventos.json").read_text(encoding="utf-8")))}
        for ev_id, claves in c.ENLACES_EXTRA_EN.items():
            self.assertIn(ev_id, ids)
            for k in claves:
                self.assertIn(k, c.PAGINAS_EXTRA_EN)
