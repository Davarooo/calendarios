import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


class TestLanzar(unittest.TestCase):
    def test_prepara_dominio(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(RAIZ / "config.json", Path(tmp) / "config.json")
            subprocess.run([sys.executable, str(RAIZ / "scripts/lanzar.py"), "https://CalendarioHoy.com/", "--sin-armar", "--raiz", tmp],
                           check=True, capture_output=True)
            cfg = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["sitio"], "https://calendariohoy.com")
            self.assertEqual(cfg["assets"], "https://calendariohoy.com")
            self.assertTrue(cfg["cuentas_activas"])
            self.assertEqual(cfg["cuentas_idiomas"], ["es", "en"])
            self.assertEqual((Path(tmp) / "docs/CNAME").read_text().strip(), "calendariohoy.com")
            self.assertIn(cfg["adsense_pub"], (Path(tmp) / "docs/ads.txt").read_text())

    def test_rechaza_www(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(RAIZ / "config.json", Path(tmp) / "config.json")
            r = subprocess.run([sys.executable, str(RAIZ / "scripts/lanzar.py"), "www.calendariohoy.com", "--sin-armar", "--raiz", tmp],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)

    def test_dominio_ingles(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(RAIZ / "config.json", Path(tmp) / "config.json")
            subprocess.run([sys.executable, str(RAIZ / "scripts/lanzar.py"), "calendariohoy.com", "--en", "thecalendartoday.com", "--sin-armar", "--raiz", tmp],
                           check=True, capture_output=True)
            cfg = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["sitio_en"], "https://thecalendartoday.com")


if __name__ == "__main__":
    unittest.main()
