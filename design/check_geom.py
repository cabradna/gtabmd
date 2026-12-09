#!/usr/bin/env python3
"""Verificación geométrica del specimen (plan B sin visión).
Afirma: containment por región/celda, sin solapes texto-texto, orden
whiteout→dígito (nada se come nada), whiteouts que no tocan cuerdas vecinas,
centrado óptico de dígitos, conexiones slur/slide/bend, barras que abarcan
el pentagrama, TS sin invadir la línea media, jerarquía tipográfica,
márgenes/gutters limpios por píxel e identidad de los signos vectoriales
contra su plantilla canónica (shapes/).
Uso: python3 check_geom.py [specimen.py] [salida.png]
Sale con código 1 si hay defectos; imprime «0 defecto(s)» si está limpio.
"""
import importlib.util, sys, math, os
from itertools import combinations
from PIL import Image

SPEC = sys.argv[1] if len(sys.argv) > 1 else '/home/snickers/tabmd/design/specimen.py'
PNG  = sys.argv[2] if len(sys.argv) > 2 else '/home/snickers/.hermes/cache/scratch/geom_out.png'

sys.argv = ['specimen.py', PNG]
spec = importlib.util.spec_from_file_location('specimen_mod', SPEC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

P, R = m.PRIMS, m.REGIONS
DEF = []
def flag(msg): DEF.append(msg)

def inter(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return max(0, x1 - x0) * max(0, y1 - y0)

def gapy(a, b):  # separación horizontal entre cajas (negativo = solape)
    return max(a[0], b[0]) - min(a[2], b[2])

TEXTK = {'digit', 'lab', 'desc', 'numtag', 'gutter', 'sym'}

# 1) containment: todo trazo dentro del rect de su región
for p in P:
    if p['kind'] in ('cellframe', 'staffline', 'rule'):
        continue
    r = R.get(p['region'], {}).get('rect')
    if not r:
        flag(f"FUERA: región sin rect {p['region']} ({p['kind']} {p['bb']})"); continue
    bb = p['bb']
    if bb[0] < r[0] - 1 or bb[1] < r[1] - 1 or bb[2] > r[2] + 1 or bb[3] > r[3] + 1:
        flag(f"FUERA: {p['kind']} {bb} escapa de {p['region']} {r}")

# 2) solapes texto-texto dentro de la misma región
byreg = {}
for p in P:
    if p['kind'] in TEXTK:
        byreg.setdefault(p['region'], []).append(p)
for reg, ps in byreg.items():
    for a, b in combinations(ps, 2):
        if a['kind'] == b['kind'] == 'gutter':
            continue
        ov = inter(a['bb'], b['bb'])
        if ov > 4:
            flag(f"SOLAPE: {reg} {a['kind']}{a['bb']} × {b['kind']}{b['bb']} ({ov}px²)")

# 3) orden: un whiteout posterior no puede comerse un dígito previo de OTRA cuerda
for i, a in enumerate(P):
    if a['kind'] != 'digit':
        continue
    for b in P[i + 1:]:
        if b['kind'] == 'whiteout' and b['region'] == a['region'] \
           and inter(a['bb'], b['bb']) > 0 \
           and abs(b['meta'].get('y', -99) - a['meta'].get('y', -99)) > 2:
            flag(f"ORDER: en {a['region']} whiteout y={b['meta'].get('y')} {b['bb']} se come dígito previo {a['bb']}")

# 4) whiteouts no tocan cuerdas vecinas (el TS es la excepción de grabado: corta el
#    sistema completo por diseño, como las cifras de compás en una partitura impresa)
for p in P:
    if p['kind'] != 'whiteout' or p['meta'].get('ts'):
        continue
    ys = R.get(p['region'], {}).get('ys')
    if not ys:
        continue
    yw = p['meta'].get('y')
    lw = m.STAFF_LW
    for y in ys:
        if yw is not None and abs(y - yw) < m.STAFF_STEP / 2:
            continue
        if y + lw // 2 >= p['bb'][1] and y - lw // 2 <= p['bb'][3]:
            flag(f"WHITEOUT come cuerda vecina: {p['region']} {p['bb']} toca y={y} (propia y={yw})")

# 5) centrado óptico del dígito sobre su cuerda
for p in P:
    if p['kind'] == 'digit':
        y = p['meta'].get('y')
        mid = (p['bb'][1] + p['bb'][3]) / 2
        if y is not None and abs(mid - y) > 2:
            flag(f"CENTRADO: {p['region']} '{p['meta'].get('label')}' centro {mid:.1f} vs cuerda y={y} (Δ{mid - y:+.1f})")

# 6) conexiones slur / slide / bend
for p in P:
    reg, si = p['region'], p['meta'].get('si')
    ds = [q for q in P if q['kind'] == 'digit' and q['region'] == reg and q['meta'].get('si') == si]
    if p['kind'] == 'arc' and not p['meta'].get('bend'):
        left  = [q for q in ds if q['bb'][2] <= p['bb'][0] + 4]
        right = [q for q in ds if q['bb'][0] >= p['bb'][2] - 4]
        dl = max(left,  key=lambda q: q['bb'][2], default=None)
        dr = min(right, key=lambda q: q['bb'][0], default=None)
        if not dl or not dr:
            flag(f"SLUR sin sus dos notas: {reg} arco {p['bb']}")
        else:
            if (gi := p['bb'][0] - dl['bb'][2]) > 12:
                flag(f"SLUR no toca nota izq: {reg} gap {gi:.0f}px")
            if (gd := dr['bb'][0] - p['bb'][2]) > 12:
                flag(f"SLUR no toca nota der: {reg} gap {gd:.0f}px")
        for q in ds:
            if inter(p['bb'], q['bb']) > 6:
                flag(f"SLUR atraviesa dígito: {reg} {p['bb']} × {q['bb']}")
    if p['kind'] == 'slide':
        near_l = any(q['bb'][0] - 10 <= p['bb'][0] <= q['bb'][2] + 10 for q in ds)
        near_r = any(q['bb'][0] - 10 <= p['bb'][2] <= q['bb'][2] + 10 for q in ds)
        if not (near_l and near_r):
            flag(f"SLIDE no conecta sus dos dígitos: {reg} {p['bb']}")
def arc_path(bx, a0=200, a1=340):
    """Muestreo del camino del arco (el bbox completo miente en las esquinas)."""
    cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
    rx, ry = (bx[2] - bx[0]) / 2, (bx[3] - bx[1]) / 2
    return [(cx + rx * math.cos(math.radians(t)), cy + ry * math.sin(math.radians(t)))
            for t in range(a0, a1 + 1, 4)]

for p in P:
    reg, si = p['region'], p['meta'].get('si')
    ds = [q for q in P if q['kind'] == 'digit' and q['region'] == reg and q['meta'].get('si') == si]
    if p['kind'] == 'arc' and p['meta'].get('bend'):
        for q in ds:
            qb = q['bb']
            if any(qb[0] - 2 <= ax <= qb[2] + 2 and qb[1] - 2 <= ay <= qb[3] + 2
                   for ax, ay in arc_path(p['bb'])):
                flag(f"BEND atraviesa dígito: {reg}")
        ar = [q for q in P if q['kind'] == 'arrow' and q['region'] == reg]
        if ar:
            # extremo del arco en 340° (x = cx + rx·cos, y = cy + ry·sin, y hacia abajo)
            bx = p['bb']; cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
            rx, ry = (bx[2] - bx[0]) / 2, (bx[3] - bx[1]) / 2
            ex, ey = cx + rx * math.cos(math.radians(340)), cy + ry * math.sin(math.radians(340))
            ab = ar[0]['bb']
            if not (ab[0] - 3 <= ex <= ab[2] + 3 and ab[1] - 3 <= ey <= ab[3] + 3):
                flag(f"BEND flecha no remata el arco: {reg} punta arco ({ex:.0f},{ey:.0f}) vs flecha {ab}")

# 7) barras abarcan el pentagrama
for p in P:
    if p['kind'] == 'bar':
        ys = R.get(p['region'], {}).get('ys')
        if ys and (abs(p['bb'][1] - ys[0]) > 1 or abs(p['bb'][3] - ys[5]) > 1):
            flag(f"BARRA no abarca pentagrama: {p['region']} {p['bb']} ys {ys[0]}..{ys[5]}")
        if p['meta'].get('w') not in (3, 6):
            flag(f"BARRA grosor fuera de sistema: {p['region']} w={p['meta'].get('w')}")

# 8) TS apilada: numerador/denominador sin invadir la línea media ni cruzar cuerdas
#    salvo que un whiteout de la misma región las cubra (grabado de partitura).
for p in P:
    if p['kind'] == 'sym' and p['meta'].get('part') in ('num', 'den'):
        r = R.get(p['region'], {})
        ys = r.get('ys')
        if not ys:
            continue
        ymid = ys[2]
        if p['meta']['part'] == 'num' and p['bb'][3] > ymid - 2:
            flag(f"TS numerador invade línea media: {p['region']} {p['bb']} (media y={ymid})")
        if p['meta']['part'] == 'den' and p['bb'][1] < ymid + 2:
            flag(f"TS denominador invade línea media: {p['region']} {p['bb']}")
        whs = [w['bb'] for w in P if w['kind'] == 'whiteout' and w['region'] == p['region']]
        for y in ys:
            if p['bb'][1] < y < p['bb'][3]:
                covered = any(w[0] <= p['bb'][0] and p['bb'][2] <= w[2] and w[1] <= y <= w[3]
                              for w in whs)
                if not covered:
                    flag(f"TS '{p['meta']['part']}' cruza cuerda y={y} sin whiteout: {p['region']} {p['bb']}")

# 9) jerarquía tipográfica TIT > LAB > signos > DES, y el TS con escala propia
#    de partitura (tinta entre 1.25 y 2.4 pasos de cuerda, mayor que un dígito de traste).
s = m.FSIZES
signs = max(s['NUM'], s['TEC'], s['SM'])
if not (s['TIT'] > s['LAB'] > signs > s['DES']):
    flag(f"JERARQUÍA: {s} — se exige TIT({s['TIT']}) > LAB({s['LAB']}) > signos({signs}) > DES({s['DES']})")
if not (1.25 * m.STAFF_STEP <= s['TS'] <= 2.4 * m.STAFF_STEP):
    flag(f"TS ESCALA: {s['TS']}pt fuera del rango {1.25*m.STAFF_STEP:.0f}–{2.4*m.STAFF_STEP:.0f}pt")
if not (1.0 * m.STAFF_STEP <= s['TSS'] <= 1.6 * m.STAFF_STEP):
    flag(f"TSS ESCALA: {s['TSS']}pt fuera del rango {1.0*m.STAFF_STEP:.0f}–{1.6*m.STAFF_STEP:.0f}pt")

# 9b) centrado óptico del bloque de signos dentro del pentagrama de su celda/sistema

SIGNK = {'digit', 'arc', 'slide', 'arrow', 'whiteout', 'sym', 'dot', 'bar'}
for reg, r in R.items():
    if not (reg.startswith('cell') or reg.startswith('phrase')) or reg == 'phrasehead':
        continue
    lines = [p for p in P if p['kind'] == 'staffline' and p['region'] == reg]
    signs_ = [p for p in P if p['kind'] in SIGNK and p['region'] == reg and p['kind'] != 'whiteout'
              or p['kind'] == 'whiteout' and p['region'] == reg and p['meta'].get('si') is not None]
    if not lines or not signs_:
        continue
    sx0, sx1 = lines[0]['bb'][0], lines[0]['bb'][2]
    Lr = min(q['bb'][0] for q in signs_) - sx0
    Rr = sx1 - max(q['bb'][2] for q in signs_)
    tol = 26 if reg.startswith('phrase') else 14
    if abs(Lr - Rr) > tol:
        flag(f"CENTRADO BLOQUE: {reg} signos con aire izq {Lr:.0f}px vs der {Rr:.0f}px (Δ{abs(Lr-Rr):.0f})")

# 9c) ritmo vertical: el pentagrama centrado en la zona entre numeración y título
for reg in [k for k in R if k.startswith('cell')]:
    ys, rect = R[reg]['ys'], R[reg]['rect']
    zone0, zone1 = rect[1] + 30, rect[3] - 66
    off = ((ys[0] + ys[5]) / 2) - ((zone0 + zone1) / 2)
    if abs(off) > 8:
        flag(f"EQUILIBRIO: {reg} staff {off:+.0f}px fuera de centro en su zona")
    if min(ys[0] - zone0, zone1 - ys[5]) < 26:
        flag(f"EQUILIBRIO: {reg} pegado a numeración o título (<26px)")

# 9d) aire final: ni ahogado ni desierto entre fraseo y pie de página
last = max(p['bb'][3] for p in P if p['region'] not in ('footer',) and p['kind'] != 'cellframe')
gap = (m.H - 50) - last
if not (60 <= gap <= 170):
    flag(f"AIRE final: {gap:.0f}px entre el fraseo y el pie (queremos 60-170)")

# 9e) gutter: letras de cuerda alineadas a la derecha a un borde común
for reg in R:
    gs = [p for p in P if p['kind'] == 'gutter' and p['region'] == reg]
    ln = [p for p in P if p['kind'] == 'staffline' and p['region'] == reg]
    if gs and ln:
        offs = [ln[0]['bb'][0] - g['bb'][2] for g in gs]
        if max(offs) - min(offs) > 1.5:
            flag(f"GUTTER: {reg} letras no alineadas a la derecha ({sorted(round(o,1) for o in offs)})")

# 9f) contraste WCAG del texto sobre papel
def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2])
LP = lum(m.PAPER)
for name, col, need in (('INK', m.INK, 7.0), ('GREY', m.GREY, 4.5), ('TAG', m.TAG, 2.6)):
    r = (LP + 0.05) / (lum(col) + 0.05)
    if r < need:
        flag(f"CONTRASTE {name} {col}: {r:.2f} < {need}")




# 10) píxeles: márgenes y gutters limpios, nada pegado a bordes de celda
im = Image.open(PNG).convert('RGB')
px = im.load()
W, H = m.W, m.H
def paperish(c, tol=16):
    return abs(c[0] - m.PAPER[0]) <= tol and abs(c[1] - m.PAPER[1]) <= tol and abs(c[2] - m.PAPER[2]) <= tol

def scan(x0, y0, x1, y1, what, limit=6):
    hits = 0
    for x in range(max(0, x0), min(W, x1)):
        for y in range(max(0, y0), min(H, y1)):
            if not paperish(px[x, y]):
                if hits < limit:
                    flag(f"PIXEL {what}: tinta en ({x},{y})")
                hits += 1
    if hits > limit:
        flag(f"PIXEL {what}: {hits} px con tinta (total)")

scan(2, 2, m.M - 4, H - 2, 'margen izq')
scan(W - m.M + 4, 2, W - 2, H - 2, 'margen der')
scan(2, 2, W - 2, 40, 'margen sup')
scan(2, H - 24, W - 2, H - 2, 'margen inf')
for i in range(2):
    gx0 = m.colx[i] + m.CW + 4
    gx1 = m.colx[i + 1] - 4
    scan(gx0, m.rowy[0] - 4, gx1, m.rowy[3] + m.CH + 4, f'gutter col {i+1}-{i+2}')
for r in range(3):
    gy0 = m.rowy[r] + m.CH + 4
    gy1 = m.rowy[r + 1] - 4
    scan(m.M - 2, gy0, W - m.M + 2, gy1, f'gutter fila {r+1}-{r+2}')
for ci in range(3):
    for ri in range(4):
        cxx, cyy = m.colx[ci], m.rowy[ri]
        scan(cxx + 3, cyy + 6, cxx + 10, cyy + m.CH - 6, f'borde izq celda {ri*3+ci+1:02d}', 3)
        scan(cxx + m.CW - 10, cyy + 6, cxx + m.CW - 3, cyy + m.CH - 6, f'borde der celda {ri*3+ci+1:02d}', 3)

# 10b) convención del sistema: tras cada dígito no queda NINGÚN píxel del color
#     de la cuerda (hueco + tinta del dígito), y la cuerda está intacta salvo
#     bajo whiteouts registrados
def lineish(c, tol=28):
    return (abs(c[0] - m.LINE[0]) <= tol and abs(c[1] - m.LINE[1]) <= tol
            and abs(c[2] - m.LINE[2]) <= tol)
for p in P:
    if p['kind'] != 'digit':
        continue
    y, bb = int(p['meta']['y']), p['bb']
    gaps = [px[x, y] for x in list(range(int(bb[0]) - 4, int(bb[0]) - 1))
            + list(range(int(bb[2]) + 2, int(bb[2]) + 5))]
    if not all(paperish(c) for c in gaps):
        flag(f"HUECO sin margen blanco: {p['region']} '{p['meta'].get('label')}' y={y}")
    for x in (int(bb[0]) - 9, int(bb[2]) + 9):
        c = px[x, y]
        if paperish(c):
            flag(f"CUERDA no retoma tras el hueco: {p['region']} '{p['meta'].get('label')}' y={y} x={x}")
for p in P:
    if p['kind'] != 'staffline':
        continue
    y = int(p['meta']['y'])
    x0, x1 = int(p['bb'][0]) + 3, int(p['bb'][2]) - 3
    allowed = [(int(w['bb'][0]), int(w['bb'][2])) for w in P
               if w['kind'] == 'whiteout' and w['region'] == p['region']
               and w['bb'][1] <= y <= w['bb'][3]]
    missing = [x for x in range(x0, x1)
               if paperish(px[x, y]) and not any(a <= x <= b for a, b in allowed)]
    if len(missing) > 8:
        flag(f"CUERDA rota: {p['region']} y={y} — {len(missing)}px sin tinta fuera de whiteouts")

# 9g) símbolos sobre la cuerda: no tocan la cuerda superior ni la propia
for p in P:
    if p['kind'] == 'sym' and p['meta'].get('si') is not None:
        ys = R.get(p['region'], {}).get('ys')
        if not ys:
            continue
        si = p['meta']['si']
        y = ys[si]
        if si > 0 and p['bb'][1] < ys[si - 1] + 3:
            flag(f"SYM pegado a cuerda superior: {p['region']} '{p['meta'].get('s')}' {p['bb']}")
        if p['bb'][3] > y - 3:
            flag(f"SYM toca su propia cuerda: {p['region']} '{p['meta'].get('s')}' {p['bb']}")

# 9h) descripciones dentro del ancho útil de la celda (margen ≥14px a cada lado)
for p in P:
    if p['kind'] == 'desc':
        r = R.get(p['region'], {}).get('rect')
        if r and (p['bb'][0] - r[0] < 12 or r[2] - p['bb'][2] < 12):
            flag(f"DESC al borde: {p['region']} {p['bb']} vs celda {r}")

# 9i) ritmo textual: título y descripción respiran entre sí y con el borde inferior
for reg in [k for k in R if k.startswith('cell')]:
    lab = [p for p in P if p['kind'] == 'lab' and p['region'] == reg]
    des = [p for p in P if p['kind'] == 'desc' and p['region'] == reg]
    r = R[reg]['rect']
    if lab and des:
        if des[0]['bb'][1] - lab[0]['bb'][3] < 8:
            flag(f"TEXTO apretado: {reg} título→desc {des[0]['bb'][1]-lab[0]['bb'][3]:.0f}px (<8)")
        if r[3] - des[0]['bb'][3] < 12:
            flag(f"TEXTO al borde: {reg} desc a {r[3]-des[0]['bb'][3]:.0f}px del borde (<12)")

# 9j) fraseo: separación entre sistemas como en partitura impresa (≥1 altura de staff)
if 'phraseA' in R and 'phraseB' in R:
    gsys = R['phraseB']['ys'][0] - R['phraseA']['ys'][5]
    sh = R['phraseA']['ys'][5] - R['phraseA']['ys'][0]
    if not (0.8 * sh <= gsys <= 1.6 * sh):
        flag(f"SISTEMAS: separación {gsys:.0f}px fuera de rango ({0.8*sh:.0f}–{1.6*sh:.0f})")

# 9k) identidad de los signos vectoriales: la tinta dibujada debe reproducir la
#     plantilla canónica del signo (design/shapes/<forma>.png, máscara L). Las reglas
#     anteriores colocan; esta reconoce: un garabato bien colocado no pasa.
for p in P:
    if p['kind'] != 'sym' or not p['meta'].get('shape'):
        continue
    fp = os.path.join(os.path.dirname(os.path.abspath(SPEC)), 'shapes', p['meta']['shape'] + '.png')
    if not os.path.exists(fp):
        flag(f"IDENTIDAD sin plantilla: {p['region']} '{p['meta'].get('s')}' falta {os.path.basename(fp)}")
        continue
    x0, y0, x1, y1 = [int(round(v)) for v in p['bb']]
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    ys_ = R.get(p['region'], {}).get('ys', [])
    ink = set()
    for y in range(max(0, y0), min(H, y1 + 1)):
        cuerda = any(abs(y - s_) <= 1 for s_ in ys_)
        for x in range(max(0, x0), min(W, x1 + 1)):
            r_, g_, b_ = px[x, y]
            if 0.2126 * r_ + 0.7152 * g_ + 0.0722 * b_ < (46 if cuerda else 110):
                ink.add((x - x0, y - y0))
    tq = Image.open(fp).convert('L').point(lambda v: 255 if v > 96 else 0) \
        .resize((bw, bh), Image.Resampling.LANCZOS).load()
    refm = {(x, y) for y in range(bh) for x in range(bw) if tq[x, y] > 150}
    ov = len(ink & refm) / max(1, len(ink | refm))
    print(f"identidad {p['meta']['shape']} en {p['region']}: solape {ov:.2f} (mínimo 0.80)")
    if ov < 0.80:
        flag(f"IDENTIDAD: {p['region']} '{p['meta'].get('s')}' no se reconoce contra su plantilla (solape {ov:.2f} < 0.80)")

print(f"== check_geom: {len(DEF)} defecto(s) ==")
for x in DEF:
    print(" -", x)
sys.exit(1 if DEF else 0)
