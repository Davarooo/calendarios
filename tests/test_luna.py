"""Calendario lunar: el cálculo se contrasta con las tablas oficiales del USNO guardadas en data/luna/."""
import re
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import luna  # noqa: E402
import luna_astro as A  # noqa: E402


class TestFasesContraUSNO(unittest.TestCase):
    def test_tabla_usno_coincide_con_el_calculo(self):
        """Cada fase publicada por el USNO (redondeada al minuto) está a menos de 60 s del cálculo de Meeus."""
        for y in (2026, 2027):
            usno = luna.fases_usno(y)
            self.assertIsNotNone(usno, f"falta data/luna/usno-fases-{y}.txt")
            calc = A.fases_entre(datetime(y, 1, 1, tzinfo=timezone.utc), datetime(y + 1, 1, 1, tzinfo=timezone.utc))
            self.assertEqual(len(usno), len(calc), y)
            for (a, fa), (b, fb) in zip(usno, calc):
                self.assertEqual(fa, fb, a)
                self.assertLess(abs((b - a).total_seconds() - 30), 60, f"{a} USNO vs {b} cálculo")

    def test_conteo_2027(self):
        ev, _ = luna.fases_anio(2027)
        self.assertEqual(sum(f == 2 for _, f in ev), 12)
        self.assertEqual(sum(f == 0 for _, f in ev), 13)

    def test_iluminacion_contra_usno_2027(self):
        """Fracción iluminada a las 12:00 de la hora del centro, contra la tabla del USNO (2 decimales)."""
        n = 0
        for linea in (RAIZ / "data/luna/usno-iluminacion-2027.txt").read_text(encoding="utf-8").splitlines():
            if linea.startswith("#"):
                continue
            p = linea.split()
            for m, v in enumerate(p[1:], 1):
                if v == "--":
                    continue
                k, _ = luna.dia_luna(date(2027, m, int(p[0])))
                self.assertLessEqual(abs(k - float(v)), 0.01, f"2027-{m:02d}-{p[0]}")
                n += 1
        self.assertEqual(n, 365)

    def test_hora_de_mexico(self):
        # USNO: luna llena 22-01-2027 12:17 UT -> 6:17 a. m. en la zona centro (UTC-6 todo el año)
        ev, _ = luna.fases_anio(2027)
        dt = next(d for d, f in ev if f == 2)
        self.assertEqual(luna.hora(dt), "6:17 a. m.")
        self.assertEqual(dt.astimezone(luna.MX).date(), date(2027, 1, 22))

    def test_luna_azul_mayo_2026(self):
        ev, _ = luna.fases_anio(2026)
        self.assertEqual(list(luna.lunas_azules(ev)), [(2026, 5)])
        ev, _ = luna.fases_anio(2027)
        self.assertEqual(luna.lunas_azules(ev), {})

    def test_sentido_de_la_luz(self):
        self.assertTrue(luna.dia_luna(date(2027, 1, 12))[1])   # entre nueva (7) y llena (22): crece
        self.assertFalse(luna.dia_luna(date(2027, 1, 26))[1])  # después de la llena: mengua
        self.assertEqual(luna.cod(0.0, True), 1)
        self.assertEqual(luna.cod(0.0, False), -1)


class TestPaginas(unittest.TestCase):
    def test_genera_paginas_con_fuentes(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = luna.DOCS
            luna.DOCS = Path(tmp)
            try:
                luna.main()
            finally:
                luna.DOCS = original
            paginas = list(Path(tmp).rglob("index.html"))
            self.assertEqual(len(paginas), 27)  # portada + 2 años + 24 meses
            for p in paginas:
                html = p.read_text(encoding="utf-8")
                self.assertIn("aa.usno.navy.mil", html, p)
                self.assertIn("Aviso legal", html, p)
                self.assertIn('rel="canonical"', html, p)
                self.assertNotRegex(html, r"@gmail\.com", p)
                self.assertNotIn("@@", html, p)
                self.assertNotIn("BOE", html, p)
                self.assertIsNone(re.search(r"\{[a-z_]+\}", html), p)
            self.assertTrue((Path(tmp) / "calendario-lunar" / "urls.json").exists())


if __name__ == "__main__":
    unittest.main()
