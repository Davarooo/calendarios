# Lanzamiento en calendariohoy.com (español e inglés el mismo día)

Todo el código ya está listo. El día de la compra solo hay que mover el dominio y correr un comando.
Orden pensado para que el sitio nunca quede caído: primero GitHub conoce el dominio, después el DNS apunta a GitHub.

## Antes del día (ya hecho)

- [x] Versión en español y en inglés de las cuentas regresivas, contador para insertar, nuevos colores del calendario.
- [x] Inglés en dominio propio (`thecalendartoday.com`): `cuentas.py --idioma en` genera un sitio completo (CNAME, sitemap, robots, ads.txt, 404); plantilla del repositorio en `plantillas/sitio-en/`. Simulacro: 22 páginas, 0 enlaces rotos.
- [x] `scripts/lanzar.py`: cambia el dominio en `config.json`, enciende los dos idiomas, escribe `docs/CNAME` y `docs/ads.txt`, arma el sitio y comprueba que no quede ningún enlace a `davarooo.github.io`.
- [x] Simulacro completo con `calendariohoy.com` (25-11-2026, repetido tras Reyes, SEP, Carnaval y Día de la Mujer): 421 URL en el sitemap (22 en inglés), cero enlaces rotos, cero enlaces al dominio viejo.

## El día de la compra

Dos dominios: `calendariohoy.com` (español) y `thecalendartoday.com` (inglés). Cada uno es un repositorio con su GitHub Pages.

| # | Quién | Paso |
|---|---|---|
| 1 | Tú | Comprar `calendariohoy.com` y `thecalendartoday.com`. Sin extras: GitHub da el HTTPS gratis. |
| 2 | Tú (recomendado) | Verificar los dos dominios en GitHub: foto de perfil → Settings → Pages → Add a domain. GitHub da un registro TXT por dominio. |
| 3 | Yo, con tu sí | Traer lo último de `main`, correr `python scripts/lanzar.py calendariohoy.com --en thecalendartoday.com`, commit y push a `main`. |
| 4 | Yo, con tu sí (o tú) | Crear el repositorio público `Davarooo/thecalendartoday` con los archivos de `plantillas/sitio-en/` y un primer `docs/` generado con `python scripts/cuentas.py --idioma en --salida <repo>/docs`. |
| 5 | Tú | En cada repositorio: Settings → Pages → Source: rama `main`, carpeta `/docs`. Custom domain: `calendariohoy.com` y `thecalendartoday.com` respectivamente (si ya aparece por el `CNAME`, solo confirmar). |
| 6 | Tú | DNS de **cada** dominio en el registrador (borrar antes los registros de "parking"): |
|   |   | `A @ 185.199.108.153` · `A @ 185.199.109.153` · `A @ 185.199.110.153` · `A @ 185.199.111.153` |
|   |   | `AAAA @ 2606:50c0:8000::153` · `8001::153` · `8002::153` · `8003::153` |
|   |   | `CNAME www davarooo.github.io` |
| 7 | Tú | Cuando GitHub termine cada certificado (de minutos a horas): marcar "Enforce HTTPS" en los dos repositorios. |
| 8 | Yo | Lanzar a mano "Publicar sitio" (español) y "Publish site" (inglés) y revisar: portada de cada uno, una página por idioma, `sitemap.xml`, `ads.txt`, el enlace "En español" y que `davarooo.github.io/calendarios/` redirija. |
| 9 | Tú | Search Console: dos propiedades de dominio (registro TXT cada una) y enviar `https://calendariohoy.com/sitemap.xml` y `https://thecalendartoday.com/sitemap.xml`. |
| 10 | Tú | AdSense: añadir los dos sitios. Los `ads.txt` ya quedan publicados. |

## Después

- Semana 1: Search Console cada 2 o 3 días (cobertura, errores de HTTPS).
- Desde ahí: revisión semanal según `ESTRATEGIA.md`.
- Las páginas viejas de `davarooo.github.io/calendarios/...` redirigen solas al dominio mientras exista `docs/CNAME`. No borrarlo.

## Si algo sale mal

- El sitio no carga en el dominio: revisar el paso 5 con `dig calendariohoy.com +noall +answer` (deben salir las 4 IP).
- HTTPS no se activa: quitar el dominio en Settings → Pages, guardar y volver a ponerlo.
- Volver atrás: `git revert` del commit del paso 3 y push. El sitio vuelve a `davarooo.github.io/calendarios` con las cuentas apagadas; el repositorio en inglés deja de generar porque lee `cuentas_activas` del principal.
