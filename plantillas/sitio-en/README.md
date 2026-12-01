# thecalendartoday.com

Sitio en inglés (EE. UU. y Reino Unido) de Calendario Hoy. **No se edita aquí:** el código, las fechas y las reglas viven en
[Davarooo/calendarios](https://github.com/Davarooo/calendarios) (`data/cuentas/en/`, `scripts/cuentas.py`).

- `.github/workflows/publish.yml` descarga ese repositorio cada día, ejecuta `cuentas.py --idioma en --salida docs` y guarda `docs/`.
- GitHub Pages sirve `docs/` desde `main`, con el dominio `thecalendartoday.com` (archivo `docs/CNAME`, lo escribe el generador).
- El sitio se enciende y se apaga con `cuentas_activas` en `config.json` del repositorio principal; el dominio sale de `sitio_en`.
