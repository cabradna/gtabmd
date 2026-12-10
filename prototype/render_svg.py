#!/usr/bin/env python3
"""GuitarTabsMD — render SVG: capa vectorial sobre el mismo parser.

Lee el mismo Document que el render ASCII (parse + validate) y dibuja sistemas de
tablatura con primitivas SVG: cuerdas sólidas, barras, dígitos con máscara, técnicas
h/p/s/b, acordes en columna, silencio de negra y métrica. Stdlib puro, sin Pillow.

Uso: python3 render_svg.py [-o salida.svg] archivo.gtab
"""

from __future__ import annotations

import html
import sys
import xml.etree.ElementTree as ET

from tabmd import (AIR, STRING_NAMES, Chord, Document, Note, Rest, Technique,
                   parse, validate)

# ------------------------------------------------------------------ estilo
W_UNIT = 13          # ancho de una columna (la del wireframe ASCII)
GAP = 26             # separación entre cuerdas
MARGEN = 16
GUTTER = 56          # hueco entre la barra inicial y las letras de cuerda
PER_SYS = 4          # compases por sistema (wrapping de v1)
SYS_SEP = 78         # aire entre sistemas
BAR = 1.6
PAPER, LINE, INK, GREY = "#faf8f3", "#3c3c41", "#16161a", "#696e78"
F_NUM, F_SYM, F_TS, F_LAB = "DejaVu Sans", "DejaVu Sans", "DejaVu Serif", "DejaVu Serif"
SZ_NUM, SZ_SYM, SZ_TS, SZ_LAB = 22, 18, 40, 18

# Silencio de negra: contorno canónico de 40 vértices (misma forma que
# design/specimen.py, medida sobre Noto Music como plantilla de proporciones).
# Deuda anotada: unificar el glifo en un módulo compartido.
REST = [(3.9,0.0),(7.4,0.0),(15.2,10.0),(17.5,12.6),(17.5,14.4),(10.3,25.0),(10.3,28.6),(13.2,34.0),
        (14.4,35.4),(17.5,38.0),(17.5,40.1),(15.7,41.9),(13.3,40.0),(8.5,40.0),(7.4,41.9),(6.3,44.0),
        (9.4,51.6),(10.2,52.6),(9.6,53.8),(8.2,53.4),(1.2,45.8),(0.2,43.0),(0.2,37.2),(1.0,36.2),
        (3.2,35.0),(9.4,35.0),(10.5,35.0),(11.2,34.0),(10.3,33.0),(9.3,31.8),(7.4,30.4),(5.0,27.2),
        (2.6,23.8),(1.0,21.2),(3.0,19.6),(5.6,16.8),(7.6,13.6),(8.6,10.0),(8.6,8.4),(6.2,4.6)]


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def _layout(meas):
    """Columnas de cada evento, replicando la retícula de render_measure."""
    out, col = [], 1                  # la columna 0 es el aire tras el gutter
    for ev in meas.events:
        item = ev.item
        if isinstance(item, (Rest, Note)):
            w = 1
        elif isinstance(item, Technique):
            w = len(item.glyph())
        else:                         # Chord
            w = max(len(n.glyph()) for n in item.notes)
        out.append((col, item))
        col += w + AIR[ev.figure]
    return out, col


def _compas(p, meas, x0, ys, marca_rep=False):
    """Un compás dentro del sistema: eventos y barra de cierre."""
    lay, cols = _layout(meas)
    for col, item in lay:
        x = x0 + col * W_UNIT
        if isinstance(item, Rest):
            k = 2 * GAP / 54.0
            yy = (ys[2] + ys[3]) / 2
            pts = " ".join(f"{(cx - 9.0) * k + x + W_UNIT / 2:.1f},{(cy - 27.0) * k + yy:.1f}"
                           for cx, cy in REST)
            p.append(f'<polygon points="{pts}" fill="{INK}"/>')
        elif isinstance(item, Note):
            y = ys[item.string - 1]
            p.append(f'<rect x="{x + 1}" y="{y - 12}" width="{W_UNIT - 2}" height="24" fill="{PAPER}"/>')
            p.append(f'<text x="{x + W_UNIT / 2}" y="{y}" font-family="{F_NUM}" font-size="{SZ_NUM}" '
                     f'font-weight="bold" fill="{INK}" text-anchor="middle" '
                     f'dominant-baseline="central">{esc(item.glyph())}</text>')
        elif isinstance(item, Technique):
            glyph = item.glyph()
            y = ys[item.string - 1]
            xa = x + W_UNIT * 0.5
            xb = x + (len(glyph) - 0.5) * W_UNIT
            p.append(f'<rect x="{x + 1}" y="{y - 12}" width="{len(glyph) * W_UNIT - 2}" '
                     f'height="24" fill="{PAPER}"/>')
            for gi, ch in enumerate(glyph):
                cxg = x + gi * W_UNIT + W_UNIT / 2
                fill, size = (INK, 20) if ch in "hpsb" else (INK, SZ_NUM)
                p.append(f'<text x="{cxg}" y="{y}" font-family="{F_SYM}" font-size="{size}" '
                         f'font-weight="bold" fill="{fill}" text-anchor="middle" '
                         f'dominant-baseline="central">{esc(ch)}</text>')
            if item.kind in ("h", "p"):
                lift = -GAP * 0.42 if item.kind == "h" else GAP * 0.30
                p.append(f'<path d="M {xa} {y + lift} Q {(xa + xb) / 2} {y + lift - 9} {xb} {y + lift}" '
                         f'stroke="{GREY}" stroke-width="1.8" fill="none"/>')
            elif item.kind == "s":
                # El trazo va BAJO la tinta: en tab impresa el glissando se marca
                # con una barra bajo las cifras cuando el vano no da para la diagonal.
                p.append(f'<line x1="{x + W_UNIT * 0.2}" y1="{y + 12}" x2="{x + W_UNIT * 2.8}" y2="{y + 15}" '
                         f'stroke="{GREY}" stroke-width="1.8"/>')
            else:
                p.append(f'<path d="M {xa} {y - 6} Q {(xa + xb) / 2} {y - 42} {xb} {y - 10}" '
                         f'stroke="{GREY}" stroke-width="1.8" fill="none"/>')
                p.append(f'<polygon points="{xb},{y - 14} {xb - 7},{y - 24} {xb + 3},{y - 23}" fill="{GREY}"/>')
        else:                         # Chord
            for note in item.notes:
                y = ys[note.string - 1]
                p.append(f'<rect x="{x + 0.5}" y="{y - 12}" width="{W_UNIT - 1}" height="24" fill="{PAPER}"/>')
            for note in item.notes:
                y = ys[note.string - 1]
                p.append(f'<text x="{x + W_UNIT / 2}" y="{y}" font-family="{F_NUM}" font-size="{SZ_NUM}" '
                         f'font-weight="bold" fill="{INK}" text-anchor="middle" '
                         f'dominant-baseline="central">{esc(note.glyph())}</text>')
    xb = x0 + cols * W_UNIT
    p.append(f'<line x1="{xb}" y1="{ys[0]}" x2="{xb}" y2="{ys[5]}" stroke="{LINE}" stroke-width="{BAR}"/>')
    if marca_rep and meas.repeat > 1:
        p.append(f'<text x="{xb - 4}" y="{ys[0] - 24}" font-family="{F_SYM}" font-size="{SZ_SYM}" '
                 f'font-weight="bold" fill="{INK}" text-anchor="end">x{meas.repeat}</text>')
    return cols * W_UNIT + 14


def render_svg(doc: Document) -> str:
    measures = []                     # (medida, es_última copia del grupo)
    for m in doc.measures:
        for k in range(m.repeat):
            measures.append((m, k == m.repeat - 1))
    chunks = [measures[i:i + PER_SYS] for i in range(0, len(measures), PER_SYS)] or [[]]
    anchos = [sum(_layout(m[0])[1] * W_UNIT + 14 for m in ch) for ch in chunks]
    width = MARGEN * 2 + GUTTER + max(anchos or [0]) + 34
    staff_h = 5 * GAP
    height = 56 + len(chunks) * (staff_h + SYS_SEP) + 8

    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
         f'viewBox="0 0 {width} {height}">',
         f'<rect width="100%" height="100%" fill="{PAPER}"/>']

    prev_sec = None
    for si, ch in enumerate(chunks):
        y0 = 56 + si * (staff_h + SYS_SEP)
        ys = [y0 + i * GAP for i in range(6)]
        x_ini = MARGEN + GUTTER
        x_end = x_ini + anchos[si]

        # cuerdas continuas del sistema
        for y in ys:
            p.append(f'<line x1="{x_ini}" y1="{y}" x2="{x_end}" y2="{y}" '
                     f'stroke="{LINE}" stroke-width="1.6"/>')
        # barra inicial
        p.append(f'<line x1="{x_ini}" y1="{ys[0]}" x2="{x_ini}" y2="{ys[5]}" '
                 f'stroke="{LINE}" stroke-width="{BAR}"/>')
        # gutter
        for i, y in enumerate(ys):
            p.append(f'<text x="{x_ini - 10}" y="{y}" font-family="{F_SYM}" font-size="{SZ_SYM}" '
                     f'font-weight="bold" fill="{GREY}" text-anchor="end" '
                     f'dominant-baseline="central">{STRING_NAMES[i + 1]}</text>')
        # métrica del sistema: corta las cuerdas y se traba alrededor de la media
        if ch:
            meas = ch[0][0]
            p.append(f'<rect x="{x_ini - 58}" y="{ys[1] - 18}" width="30" height="{2 * GAP + 36}" fill="{PAPER}"/>')
            for part, yy in (("num", ys[1] + 7), ("den", ys[3] - 7)):
                val = meas.ts_num if part == "num" else meas.ts_den
                p.append(f'<text x="{x_ini - 43}" y="{yy}" font-family="{F_TS}" font-size="{SZ_TS}" '
                         f'font-weight="bold" fill="{INK}" text-anchor="middle" '
                         f'dominant-baseline="central">{val}</text>')
        # sección: solo cuando cambia
        if ch and ch[0][0].section and ch[0][0].section != prev_sec:
            p.append(f'<text x="{x_ini}" y="{ys[0] - 28}" font-family="{F_LAB}" font-size="{SZ_LAB + 2}" '
                     f'font-weight="bold" fill="{INK}">[{esc(ch[0][0].section)}]</text>')
        if ch:
            prev_sec = ch[0][0].section
        # compases
        x = x_ini
        for meas, ult in ch:
            x += _compas(p, meas, x, ys, ult)

    p.append('</svg>')
    return "\n".join(p)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    out = None
    if "-o" in argv:
        i = argv.index("-o")
        out = argv[i + 1]
        del argv[i:i + 2]
    src = argv[0] if argv else None
    text = open(src, encoding="utf-8").read() if src else sys.stdin.read()
    doc = parse(text)
    validate(doc)
    svg = render_svg(doc)
    ET.fromstring(svg)  # el propio render garantiza XML bien formado
    if out:
        open(out, "w", encoding="utf-8").write(svg)
        print(f"OK: {out}", file=sys.stderr)
    else:
        sys.stdout.write(svg + "\n")
    for w in doc.warnings:
        print(w, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
