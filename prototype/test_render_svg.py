#!/usr/bin/env python3
"""Tests v0.1 del render SVG de GuitarTabsMD.

Corren con asserts planos:   python3 test_render_svg.py
"""

import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from render_svg import render_svg
from tabmd import parse, validate

NS = {'s': 'http://www.w3.org/2000/svg'}

CANONICO = """\
% tuning: standard
[Intro]
4/4  :8 5h7/3 3/3 5/3 5s3/3 :4 3/3 |
4/4  (5/3 5/4) :8 (3/3 3/4) 3/3 5/3 3/3 :4 3/3 |
"""


def _svg(text):
    doc = parse(text)
    validate(doc)
    return ET.fromstring(render_svg(doc))


def test_svg_valido_con_seis_cuerdas_por_sistema():
    r = _svg(CANONICO)
    lineas = r.findall('.//s:line', NS)
    cuerdas = [l for l in lineas if l.get('y1') == l.get('y2')]
    assert len(cuerdas) == 6, len(cuerdas)     # un sistema de seis cuerdas
    textos = [t.text for t in r.findall('.//s:text', NS)]
    assert set('eBGDAE') <= set(textos), textos[:8]
    assert '5' in textos and '7' in textos and 'h' in textos


def test_svg_dibuja_silencio_y_repite_una_vez():
    r = _svg("4/4 - 5/3 5/3 5/3 |\n")
    assert len(r.findall('.//s:polygon', NS)) == 1      # el silencio
    r2 = _svg("4/4 3/3 3/3 3/3 3/3 | x2\n")
    marcas = [t for t in r2.findall('.//s:text', NS) if (t.text or '').endswith('x2')]
    assert len(marcas) == 1, [t.text for t in marcas]


if __name__ == "__main__":
    fallos = 0
    total = 0
    for nombre in sorted(dir()):
        if nombre.startswith("test_"):
            total += 1
            try:
                globals()[nombre]()
                print(f"PASS  {nombre}")
            except AssertionError as exc:
                fallos += 1
                print(f"FAIL  {nombre}: {exc!r}")
    print(f"\n{'OK: %d/%d' % (total, total) if fallos == 0 else f'FALLOS: {fallos} de {total}'}")
    sys.exit(1 if fallos else 0)
