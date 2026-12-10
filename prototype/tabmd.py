#!/usr/bin/env python3
"""GuitarTabsMD (``gtab``) v0.1 — parser, validador tolerante y render ASCII.

DSL propio de tablaturas de guitarra en bloques ```gtab de Markdown.
Python stdlib puro (re, fractions, dataclasses, sys). Sin dependencias.

Pipeline: parse(texto) -> Document ; validate(doc) -> [GTabWarning] ; render(doc) -> str
Las tres son funciones puras; main() lee stdin o un archivo.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from fractions import Fraction

# ------------------------------------------------------------------ constantes

STRING_NAMES = {1: "e", 2: "B", 3: "G", 4: "D", 5: "A", 6: "E"}  # cuerda 1 = e aguda

# Aire tras el glifo según la figura vigente: base 2 para la negra,
# -1 por duplicación (corchea = 1 guion). El ancho del número NO come aire.
AIR = {4: 2, 8: 1}
SUPPORTED_FIGURES = (4, 8)   # v0.1: negra y corchea
DEFAULT_FIGURE = 4           # duración sticky por defecto (se resetea en cada compás)
VALID_DENOMINATORS = (1, 2, 4, 8, 16, 32, 64)
MAX_NUMERATOR = 64

TS_RE = re.compile(r"^(\d+)/(\d+)$")
FIGURE_RE = re.compile(r"^:(\d+)$")
NOTE_RE = re.compile(r"^([xX]|\d+)/([1-6])$")
TECH_RE = re.compile(r"^(\d+)([hpsb])(\d+)/([1-6])$")
LOOSE_NOTE_RE = re.compile(r"^(\d+)/(\d+)$")
REPEAT_RE = re.compile(r"^x(\d+)$")
META_RE = re.compile(r"^%\s*([^:]+?)\s*:\s*(.*)$")
SECTION_RE = re.compile(r"^\[(.+)\]$")

# ------------------------------------------------------------------ modelo


@dataclass
class Note:
    fret: int | None          # None = dead note («x», mano apagada sobre la cuerda)
    string: int

    def glyph(self) -> str:
        return "x" if self.fret is None else str(self.fret)


@dataclass
class Technique:
    """5h7/3, 5p3/3, 5s3/3, 7b9/3 — dos frets de la MISMA cuerda, DOS eventos."""

    fret1: int
    kind: str  # 'h' | 'p' | 's' | 'b'
    fret2: int
    string: int

    def glyph(self) -> str:
        return f"{self.fret1}{self.kind}{self.fret2}"


@dataclass
class Chord:
    """(5/3 5/4) — notas simultáneas en columna; UNA duración para todo el acorde."""

    notes: list  # list[Note | Technique]


@dataclass
class Rest:
    pass


@dataclass
class Event:
    item: object        # Note | Technique | Chord | Rest
    figure: int         # denominador vigente: 4 negra, 8 corchea
    index: int          # ordinal del evento en su línea (para warnings)


@dataclass
class Measure:
    ts_num: int
    ts_den: int
    events: list
    line: int
    repeat: int = 1     # «xN» al final de la línea
    section: str | None = None


@dataclass
class GTabWarning:
    line: int
    message: str

    def __str__(self) -> str:
        return f"Warning (línea {self.line}): {self.message}"


@dataclass
class Document:
    metadata: dict = field(default_factory=dict)
    sections: list = field(default_factory=list)   # [(nombre, línea)]
    measures: list = field(default_factory=list)   # sin expandir (repeat >= 1)
    warnings: list = field(default_factory=list)

# ------------------------------------------------------------------ parse


def _parse_note_or_technique(token: str):
    m = TECH_RE.match(token)
    if m:
        return Technique(int(m[1]), m[2], int(m[3]), int(m[4]))
    m = NOTE_RE.match(token)
    if m:
        fret = None if m[1] in ("x", "X") else int(m[1])
        return Note(fret, int(m[2]))
    return None


def _collect_chord(body: list, i: int):
    """Recoge tokens dentro de «( ... )» empezando en body[i] (empieza con «(»).

    Devuelve (tokens_internos, siguiente_i, cerrado).
    """
    inner: list[str] = []
    first = body[i][1:]  # quita «(»
    j = i + 1
    closed = False
    if first:
        if first.endswith(")"):
            if first[:-1]:
                inner.append(first[:-1])
            closed = True
        else:
            inner.append(first)
    if not closed:
        while j < len(body):
            t = body[j]
            j += 1
            if t.endswith(")"):
                if t[:-1]:
                    inner.append(t[:-1])
                closed = True
                break
            inner.append(t)
    return inner, j, closed


def parse(text: str) -> Document:
    """Parsea el contenido de un bloque gtab. Tolerante: nunca lanza;
    todo problema se registra como GTabWarning y se sigue.
    """
    doc = Document()
    section = None

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue

        # --- metadata: % clave: valor (solo tuning tiene efecto) ---
        if line.startswith("%"):
            m = META_RE.match(line)
            if not m:
                doc.warnings.append(GTabWarning(
                    lineno, "metadata mal formada; se esperaba «% clave: valor»"))
                continue
            key = m[1].strip().lower()
            value = m[2].strip()
            doc.metadata[key] = value
            if key == "tuning" and value.lower() != "standard":
                doc.warnings.append(GTabWarning(
                    lineno,
                    f"tuning «{value}» no soportado en v0.1 (solo «standard»); "
                    "se continúa con standard"))
            continue

        # --- sección: [Nombre] (se registra; no afecta validación) ---
        m = SECTION_RE.match(line)
        if m:
            section = m[1].strip()
            doc.sections.append((section, lineno))
            continue

        # --- compás: abre con n/m ---
        tokens = line.split()
        mts = TS_RE.match(tokens[0])
        if not mts:
            doc.warnings.append(GTabWarning(
                lineno,
                f"línea no reconocida (un compás abre con «n/m»): «{line[:48]}»"))
            continue

        ts_num, ts_den = int(mts[1]), int(mts[2])
        if not (1 <= ts_num <= MAX_NUMERATOR) or ts_den not in VALID_DENOMINATORS:
            doc.warnings.append(GTabWarning(
                lineno,
                f"time signature «{ts_num}/{ts_den}» atípica "
                f"(denominador en {VALID_DENOMINATORS}, numerador <= {MAX_NUMERATOR}); "
                "se continúa con ella"))

        body = tokens[1:]

        # «xN» de repetición: último token (se toleran «|» después)
        repeat = 1
        scan = len(body) - 1
        while scan >= 0 and body[scan] == "|":
            scan -= 1
        if scan >= 0 and REPEAT_RE.match(body[scan]):
            repeat = int(REPEAT_RE.match(body[scan])[1])
            if repeat < 1:
                doc.warnings.append(GTabWarning(
                    lineno, f"repetición «x{repeat}» inválida; se toma x1"))
                repeat = 1
            body = body[:scan]

        events: list[Event] = []
        figure = DEFAULT_FIGURE
        ordinal = 0
        i = 0
        while i < len(body):
            tok = body[i]

            if tok == "|":  # barra visual en el origen: ignorar
                i += 1
                continue

            mfig = FIGURE_RE.match(tok)  # marcador sticky :4 / :8
            if mfig:
                den = int(mfig[1])
                if den in SUPPORTED_FIGURES:
                    figure = den
                else:
                    doc.warnings.append(GTabWarning(
                        lineno,
                        f"figura «:{den}» no soportada en v0.1 (solo :4 y :8); "
                        f"se mantiene :{figure}"))
                i += 1
                continue

            if tok.startswith("("):  # acorde
                chord_tokens, i, closed = _collect_chord(body, i)
                ordinal += 1
                notes = []
                for ct in chord_tokens:
                    if FIGURE_RE.match(ct):
                        doc.warnings.append(GTabWarning(
                            lineno,
                            f"duración divergente en acorde (evento {ordinal}): "
                            f"«{ct}» ignorado; el acorde tiene UNA figura (:{figure})"))
                        continue
                    item = _parse_note_or_technique(ct)
                    if item is None:
                        doc.warnings.append(GTabWarning(
                            lineno, f"nota no válida dentro del acorde: «{ct}»"))
                        continue
                    notes.append(item)
                if not closed:
                    doc.warnings.append(GTabWarning(
                        lineno, "acorde sin cerrar «)»; se toma hasta el final de la línea"))
                if notes:
                    events.append(Event(Chord(notes), figure, ordinal))
                else:
                    doc.warnings.append(GTabWarning(
                        lineno, f"acorde vacío (evento {ordinal}); ignorado"))
                continue

            if tok == "-":  # silencio: dura la figura vigente
                ordinal += 1
                events.append(Event(Rest(), figure, ordinal))
                i += 1
                continue

            item = _parse_note_or_technique(tok)
            if item is not None:
                ordinal += 1
                events.append(Event(item, figure, ordinal))
                i += 1
                continue

            if REPEAT_RE.match(tok):
                doc.warnings.append(GTabWarning(
                    lineno, f"«{tok}» debe ir al final de la línea; ignorado"))
                i += 1
                continue

            loose = LOOSE_NOTE_RE.match(tok)
            if loose and not 1 <= int(loose[2]) <= 6:
                doc.warnings.append(GTabWarning(
                    lineno,
                    f"cuerda {loose[2]} fuera de rango (1–6): «{tok}»; ignorado"))
            else:
                doc.warnings.append(GTabWarning(
                    lineno, f"evento no reconocido: «{tok}»; ignorado"))
            i += 1

        doc.measures.append(Measure(ts_num, ts_den, events, lineno, repeat, section))

    return doc

# ------------------------------------------------------------------ validate


def _fmt(fr: Fraction, unit: int) -> str:
    """Expresa la fracción en unidades de 1/unit (ej. 6/8), si es exacto."""
    k = fr / Fraction(1, unit)
    if k.denominator == 1:
        return f"{k.numerator}/{unit}"
    return f"{fr.numerator}/{fr.denominator}"


def validate(doc: Document) -> list:
    """Bar check tolerante estilo LilyPond: acumula figuras por compás
    (negra = 1/4, corchea = 1/8, en redondas) y compara con la TS.
    Nunca rechaza; solo agrega warnings con línea, compás y desfase exacto.
    """
    number = 1  # numeración de compases contando expansiones «xN»
    for meas in doc.measures:
        total = Fraction(0)
        units: list[int] = []
        for ev in meas.events:
            count = 2 if isinstance(ev.item, Technique) else 1
            total += Fraction(count, ev.figure)
            units.append(ev.figure)
        expected = Fraction(meas.ts_num, meas.ts_den)
        if total != expected:
            unit = min(units) if units else DEFAULT_FIGURE  # figura más corta usada
            diff = expected - total
            kind, amount = ("faltan", diff) if diff > 0 else ("sobra", -diff)
            rep = f" (x{meas.repeat})" if meas.repeat > 1 else ""
            doc.warnings.append(GTabWarning(
                meas.line,
                f"compás {number}{rep}: suma {_fmt(total, unit)}, "
                f"esperada {_fmt(expected, unit)} — {kind} {_fmt(amount, unit)}"))
        number += meas.repeat
    return doc.warnings

# ------------------------------------------------------------------ render


def expand(doc: Document) -> list:
    """Expande repeticiones «xN»: cada línea de compás pasa a N compases."""
    out = []
    for meas in doc.measures:
        out.extend([meas] * meas.repeat)
    return out


def _blank_col() -> list:
    return ["-"] * 6


def render_measure(meas: Measure) -> list:
    """Un sistema de 6 líneas: e arriba ... E abajo, «|» al cierre."""
    cols = [_blank_col()]  # 1 guion de aire tras el gutter
    for ev in meas.events:
        glyph_cols: list[list[str]] = []
        if isinstance(ev.item, Rest):
            glyph_cols = [_blank_col()]  # silencio: columna de guiones en las 6 cuerdas
        elif isinstance(ev.item, Note):
            c = _blank_col()
            c[ev.item.string - 1] = ev.item.glyph()
            glyph_cols = [c]
        elif isinstance(ev.item, Technique):
            for ch in ev.item.glyph():  # «5h7» tal cual; aire solo tras el 2º número
                c = _blank_col()
                c[ev.item.string - 1] = ch
                glyph_cols.append(c)
        elif isinstance(ev.item, Chord):
            glyphs = [n.glyph() for n in ev.item.notes]
            width = max(len(g) for g in glyphs)
            glyph_cols = [_blank_col() for _ in range(width)]
            for note, g in zip(ev.item.notes, glyphs):
                row = note.string - 1
                for ci, ch in enumerate(g):  # alineados a la izquierda en columna
                    glyph_cols[ci][row] = ch
        cols.extend(glyph_cols)
        cols.extend(_blank_col() for _ in range(AIR[ev.figure]))  # el nº no come aire
    return [
        STRING_NAMES[s] + "|" + "".join(c[s - 1] for c in cols) + "|"
        for s in range(1, 7)
    ]


def render(doc: Document) -> str:
    """Un sistema de 6 líneas por compás; cabecera de sección sobre el primero."""
    lines: list[str] = []
    last_section = object()
    for meas in expand(doc):
        if meas.section is not None and meas.section != last_section:
            lines.append(f"[{meas.section}]")
        lines.extend(render_measure(meas))
        lines.append("")  # línea en blanco entre sistemas
        last_section = meas.section
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n" if lines else ""

# ------------------------------------------------------------------ main


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        with open(argv[0], encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = sys.stdin.read()
    doc = parse(text)
    validate(doc)
    sys.stdout.write(render(doc))
    for w in doc.warnings:  # warnings a stderr; el render sigue siempre
        print(w, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
