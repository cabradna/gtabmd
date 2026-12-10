#!/usr/bin/env python3
"""Tests v0.1 de GuitarTabsMD.

Corren con asserts planos:   python3 test_tabmd.py
o con pytest:                python3 -m pytest test_tabmd.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tabmd import expand, parse, render, render_measure, validate

CANONICO = """\
% tuning: standard
[Intro]
4/4  :8 5h7/3 3/3 5/3 5s3/3 :4 3/3 |
4/4  (5/3 5/4) :8 (3/3 3/4) 3/3 5/3 3/3 :4 3/3 |
"""


def test_canonico_cuadra_sin_warnings():
    doc = parse(CANONICO)
    avisos = validate(doc)
    assert avisos == [], "\n".join(str(a) for a in avisos)


def test_descuadre_produce_warning_con_desfase():
    # C1 sin la última nota: suma 6/8 → deben faltar 2/8
    doc = parse("4/4  :8 5h7/3 3/3 5/3 5s3/3 :4 |\n")
    avisos = validate(doc)
    assert len(avisos) == 1, [str(a) for a in avisos]
    msg = str(avisos[0])
    assert "línea 1" in msg
    assert "compás 1" in msg
    assert "faltan 2/8" in msg


def test_x3_expande():
    doc = parse("4/4  :8 3/3 3/3 3/3 3/3 3/3 3/3 3/3 3/3 x3\n")
    assert validate(doc) == []  # 8 corcheas = 8/8
    assert len(doc.measures) == 1
    assert doc.measures[0].repeat == 3
    assert len(expand(doc)) == 3  # 3 compases en el modelo
    out = render(doc).splitlines()
    sistemas = [ln for ln in out if ln and ln[1] == "|"]
    assert len(sistemas) == 18  # 3 sistemas de 6 líneas


def test_tuning_no_estandar_avisa_y_sigue():
    doc = parse("% tuning: drop-d\n4/4  3/3 3/3 3/3 3/3 |\n")
    avisos = validate(doc)
    assert len(avisos) == 1, [str(a) for a in avisos]
    assert "tuning" in avisos[0].message
    assert len(doc.measures) == 1  # no se rechaza: el render sigue
    assert render(doc).startswith("e|")


def test_acorde_alineado_en_columna():
    doc = parse(CANONICO)
    validate(doc)
    assert doc.warnings == []
    c2 = render_measure(doc.measures[1])  # sistema del 2º compás
    assert [ln[:2] for ln in c2] == ["e|", "B|", "G|", "D|", "A|", "E|"]
    # todas las líneas del sistema miden lo mismo
    assert len({len(ln) for ln in c2}) == 1
    g, d = c2[2], c2[3]
    # acorde (5/3 5/4): el «5» de G y el «5» de D en la MISMA columna de caracteres
    assert g.index("5") == d.index("5")
    # acorde (3/3 3/4): el «3» de G y el «3» de D en la MISMA columna
    assert g.index("3") == d.index("3")


def test_dead_note_cuenta_y_renderiza():
    doc = parse("4/4 x/2 x/2 x/2 x/2 |\n")
    assert validate(doc) == []
    out = render_measure(doc.measures[0])
    b = out[1]
    assert b.startswith("B|") and b.count("x") == 4, b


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
