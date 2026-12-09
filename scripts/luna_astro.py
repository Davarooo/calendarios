"""Fases de la Luna por cálculo astronómico, sin dependencias.

Fuente del método: Jean Meeus, "Astronomical Algorithms", 2.ª ed. (1998),
cap. 49 (instantes de las fases) y cap. 48 (fracción iluminada).
El resultado se contrasta en tests/test_luna.py con la tabla del
Observatorio Naval de EE. UU. (USNO), guardada en tests/fixtures/.
"""
from datetime import datetime, timedelta, timezone
from math import cos, floor, radians, sin

# Fases principales: 0 nueva, 1 cuarto creciente, 2 llena, 3 cuarto menguante
NUEVA, CRECIENTE, LLENA, MENGUANTE = range(4)
# TT - UTC = 32.184 s + 37 s intercalares (IERS, sin cambios anunciados hasta 2027)
DELTA_T = 69.184
_J2000 = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)


def jd_a_utc(jde):
    """Día juliano en tiempo dinámico -> datetime UTC."""
    return _J2000 + timedelta(days=jde - 2451545.0, seconds=-DELTA_T)


def utc_a_jde(dt):
    return 2451545.0 + (dt - _J2000).total_seconds() / 86400 + DELTA_T / 86400


def _s(x):
    return sin(radians(x))


def instante_fase(k):
    """k entero = luna nueva; +0.25 cuarto creciente; +0.5 llena; +0.75 cuarto menguante (Meeus 49.1)."""
    T = k / 1236.85
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * T**2
           - 0.000000150 * T**3 + 0.00000000073 * T**4)
    E = 1 - 0.002516 * T - 0.0000074 * T**2
    M = 2.5534 + 29.10535670 * k - 0.0000014 * T**2 - 0.00000011 * T**3
    Mp = 201.5643 + 385.81693528 * k + 0.0107582 * T**2 + 0.00001238 * T**3 - 0.000000058 * T**4
    F = 160.7108 + 390.67050284 * k - 0.0016118 * T**2 - 0.00000227 * T**3 + 0.000000011 * T**4
    Om = 124.7746 - 1.56375588 * k + 0.0020672 * T**2 + 0.00000215 * T**3
    fase = round((k - floor(k)) * 4) % 4
    if fase in (NUEVA, LLENA):
        a = (-0.40720, 0.17241, 0.01608, 0.01039, 0.00739, -0.00514, 0.00208) if fase == NUEVA else \
            (-0.40614, 0.17302, 0.01614, 0.01043, 0.00734, -0.00515, 0.00209)
        c = (a[0] * _s(Mp) + a[1] * E * _s(M) + a[2] * _s(2 * Mp) + a[3] * _s(2 * F)
             + a[4] * E * _s(Mp - M) + a[5] * E * _s(Mp + M) + a[6] * E * E * _s(2 * M)
             - 0.00111 * _s(Mp - 2 * F) - 0.00057 * _s(Mp + 2 * F) + 0.00056 * E * _s(2 * Mp + M)
             - 0.00042 * _s(3 * Mp) + 0.00042 * E * _s(M + 2 * F) + 0.00038 * E * _s(M - 2 * F)
             - 0.00024 * E * _s(2 * Mp - M) - 0.00017 * _s(Om) - 0.00007 * _s(Mp + 2 * M)
             + 0.00004 * _s(2 * Mp - 2 * F) + 0.00004 * _s(3 * M) + 0.00003 * _s(Mp + M - 2 * F)
             + 0.00003 * _s(2 * Mp + 2 * F) - 0.00003 * _s(Mp + M + 2 * F) + 0.00003 * _s(Mp - M + 2 * F)
             - 0.00002 * _s(Mp - M - 2 * F) - 0.00002 * _s(3 * Mp + M) + 0.00002 * _s(4 * Mp))
    else:
        c = (-0.62801 * _s(Mp) + 0.17172 * E * _s(M) - 0.01183 * E * _s(Mp + M) + 0.00862 * _s(2 * Mp)
             + 0.00804 * _s(2 * F) + 0.00454 * E * _s(Mp - M) + 0.00204 * E * E * _s(2 * M)
             - 0.00180 * _s(Mp - 2 * F) - 0.00070 * _s(Mp + 2 * F) - 0.00040 * _s(3 * Mp)
             - 0.00034 * E * _s(2 * Mp - M) + 0.00032 * E * _s(M + 2 * F) + 0.00032 * E * _s(M - 2 * F)
             - 0.00028 * E * E * _s(Mp + 2 * M) + 0.00027 * E * _s(2 * Mp + M) - 0.00017 * _s(Om)
             - 0.00005 * _s(Mp - M - 2 * F) + 0.00004 * _s(2 * Mp + 2 * F) - 0.00004 * _s(Mp + M + 2 * F)
             + 0.00004 * _s(Mp - 2 * M) + 0.00003 * _s(Mp + M - 2 * F) + 0.00003 * _s(3 * M)
             + 0.00002 * _s(2 * Mp - 2 * F) + 0.00002 * _s(Mp - M + 2 * F) - 0.00002 * _s(3 * Mp + M))
        W = (0.00306 - 0.00038 * E * cos(radians(M)) + 0.00026 * cos(radians(Mp))
             - 0.00002 * cos(radians(Mp - M)) + 0.00002 * cos(radians(Mp + M)) + 0.00002 * cos(radians(2 * F)))
        c += W if fase == CRECIENTE else -W
    A = (299.77 + 0.107408 * k - 0.009173 * T**2, 251.88 + 0.016321 * k, 251.83 + 26.651886 * k,
         349.42 + 36.412478 * k, 84.66 + 18.206239 * k, 141.74 + 53.303771 * k, 207.14 + 2.453732 * k,
         154.84 + 7.306860 * k, 34.52 + 27.261239 * k, 207.19 + 0.121824 * k, 291.34 + 1.844379 * k,
         161.72 + 24.198154 * k, 239.56 + 25.513099 * k, 331.55 + 3.592518 * k)
    coef = (0.000325, 0.000165, 0.000164, 0.000126, 0.000110, 0.000062, 0.000060,
            0.000056, 0.000047, 0.000042, 0.000040, 0.000037, 0.000035, 0.000023)
    c += sum(x * _s(a) for x, a in zip(coef, A))
    return jd_a_utc(jde + c), fase


def fases_entre(desde, hasta):
    """Fases principales con instante UTC dentro de [desde, hasta)."""
    anio = desde.year + (desde.timetuple().tm_yday - 1) / 365.25
    k = floor((anio - 2000) * 12.3685) - 2
    out = []
    while True:
        for q in range(4):
            dt, f = instante_fase(k + q / 4)
            if dt >= hasta:
                return out
            if dt >= desde:
                out.append((dt, f))
        k += 1


def iluminacion(dt):
    """Fracción iluminada del disco (0 a 1) y si crece, en el instante UTC dt (Meeus 48.4, error < 0,5 %)."""
    T = (utc_a_jde(dt) - 2451545.0) / 36525
    D = (297.8501921 + 445267.1114034 * T - 0.0018819 * T**2 + T**3 / 545868 - T**4 / 113065000) % 360
    M = (357.5291092 + 35999.0502909 * T - 0.0001536 * T**2 + T**3 / 24490000) % 360
    Mp = (134.9633964 + 477198.8675055 * T + 0.0087414 * T**2 + T**3 / 69699 - T**4 / 14712000) % 360
    i = (180 - D - 6.289 * _s(Mp) + 2.100 * _s(M) - 1.274 * _s(2 * D - Mp)
         - 0.658 * _s(2 * D) - 0.214 * _s(2 * Mp) - 0.110 * _s(D))
    return (1 + cos(radians(i))) / 2, D < 180
