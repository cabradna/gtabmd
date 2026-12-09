#!/usr/bin/env python3
"""GuitarTabsMD — Specimen de signos (generador de la lámina).
Lámina de referencia del sistema gráfico del render vectorial.
Uso: python3 specimen.py [salida.png]   (default: specimen_out.png junto a este script)
Refinamiento: iterar tocando SOLO el bloque STYLE/LAYOUT de abajo.
Instrumentación: cada trazo registra su caja en PRIMS para check_geom.py.
"""
import sys, os
from PIL import Image, ImageDraw, ImageFont

_DIR = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_DIR, 'specimen_out.png')
if os.path.basename(OUT) == 'specimen_gtab_v01.png':
    raise SystemExit('prohibido sobrescribir specimen_gtab_v01.png')
VERS, FECHA = '0.12', '2026-11-24'

# ---------- STYLE / LAYOUT (tocar aquí para refinar) ----------
W, H       = 1440, 2160
PAPER      = (250, 248, 243)
LINE       = (60, 60, 65)
INK        = (22, 22, 26)
GREY       = (105, 110, 120)
SOFT       = (200, 198, 192)
TAG        = (150, 148, 142)   # numeración de celda (suave pero contraste ≥2.6)
STAFF_STEP = 26          # separación entre cuerdas en celdas
STAFF_LW   = 2           # grosor de línea de cuerda
SLIDE_RISE = 16          # el slide nace por encima de la cuerda
SLIDE_DROP = 10          # y muere por debajo
NUM_PAD    = 5           # whiteout horizontal alrededor del dígito
NUM_PADY   = 3           # whiteout vertical (no debe comer cuerdas vecinas)
M, CW, GAP, CH, GY = 70, 406, 41, 318, 190   # márgenes, celda, separación, origen filas

FD = '/usr/share/fonts/truetype/dejavu/'
FSIZES = {}
def F(name, size, tag):
    FSIZES[tag] = size
    return ImageFont.truetype(FD + name, size)
F_TIT = F('DejaVuSerif-Bold.ttf', 46, 'TIT')
F_SUB = F('DejaVuSerif.ttf',      22, 'SUB')
F_LAB = F('DejaVuSerif-Bold.ttf', 26, 'LAB')
F_DES = F('DejaVuSans.ttf',       15, 'DES')
F_NUM = F('DejaVuSans-Bold.ttf',  24, 'NUM')
F_TEC = F('DejaVuSans-Bold.ttf',  22, 'TEC')
F_SM  = F('DejaVuSans-Bold.ttf',  20, 'SM')
F_TS  = F('DejaVuSerif-Bold.ttf', 44, 'TS')   # cifra de compás en la lámina: escala de inspección
F_TSS = F('DejaVuSerif-Bold.ttf', 30, 'TSS')  # cifra de compás en los sistemas de fraseo
# ------------------------------------------------------------

# ---------- instrumentación (no altera el dibujo) ----------
PRIMS = []      # [{'kind','bb','region','meta'}]
REGIONS = {}    # region -> {'rect': (x0,y0,x1,y1), 'ys': [...]}
CUR = {'region': 'page'}

def _rec(kind, bb, **meta):
    PRIMS.append({'kind': kind, 'bb': (bb[0], bb[1], bb[2], bb[3]),
                  'region': CUR['region'], 'meta': meta})

img = Image.new('RGB', (W, H), PAPER)
d = ImageDraw.Draw(img)

def inkbox(x, y, s, font):
    """Dibuja texto con el CENTRO ÓPTICO (de la tinta) en (x, y); devuelve bbox."""
    b0 = d.textbbox((0, 0), s, font=font)
    dy = y - (b0[1] + b0[3]) / 2
    d.text((x, dy), s, fill=INK, font=font)
    bb = d.textbbox((x, dy), s, font=font)
    return bb

def staff(x0, x1, y0, step=STAFF_STEP, lw=STAFF_LW, letters=True):
    ys = [y0 + i * step for i in range(6)]
    REGIONS.setdefault(CUR['region'], {})['ys'] = ys
    for y in ys:
        d.line([(x0, y), (x1, y)], fill=LINE, width=lw)
        _rec('staffline', [x0, y - lw // 2, x1, y + lw // 2], y=y)
    if letters:
        for i, s in enumerate(['e', 'B', 'G', 'D', 'A', 'E']):
            b0 = d.textbbox((0, 0), s, font=F_SM)
            x = x0 - 16 - b0[2]              # alineadas a la derecha, a 16px de la 1.ª cuerda
            yy = ys[i] - (b0[1] + b0[3]) / 2
            d.text((x, yy), s, fill=GREY, font=F_SM)
            _rec('gutter', d.textbbox((x, yy), s, font=F_SM), i=i)
    return ys

def ghost(ys, si, x, label, font=F_NUM):
    """Nota fantasma: paréntesis discretos en gris, dígito protagonista en tinta."""
    y = ys[si]
    lp, ln, rp = d.textlength('(', font=font), d.textlength(label, font=font), d.textlength(')', font=font)
    b0 = d.textbbox((0, 0), f"({label})", font=font)
    ty = y - (b0[1] + b0[3]) / 2
    bb = d.textbbox((x, ty), f"({label})", font=font)
    rect = [bb[0] - NUM_PAD, bb[1] - NUM_PADY, bb[2] + NUM_PAD, bb[3] + NUM_PADY]
    d.rectangle(rect, fill=PAPER)
    d.text((x, ty), '(', fill=GREY, font=font)
    d.text((x + lp, ty), label, fill=INK, font=font)
    d.text((x + lp + ln, ty), ')', fill=GREY, font=font)
    _rec('whiteout', rect, y=y, si=si)
    _rec('digit', bb, si=si, y=y, label=f"({label})")
    return bb

def num(ys, si, x, label, font=F_NUM):
    """Dígito centrado ópticamente sobre su cuerda, con hueco blanco simétrico."""
    y = ys[si]
    b0 = d.textbbox((0, 0), label, font=font)
    bb = d.textbbox((x, y - (b0[1] + b0[3]) / 2), label, font=font)
    rect = [bb[0] - NUM_PAD, bb[1] - NUM_PADY, bb[2] + NUM_PAD, bb[3] + NUM_PADY]
    d.rectangle(rect, fill=PAPER)
    d.text((x, y - (b0[1] + b0[3]) / 2), label, fill=INK, font=font)
    _rec('whiteout', rect, y=y, si=si)
    _rec('digit', bb, si=si, y=y, label=label)
    return bb

def chord(ys, sis, x, label, font=F_NUM):
    """Acorde en columna: TODOS los whiteouts primero, luego TODOS los dígitos."""
    boxes = []
    for si in sis:
        y = ys[si]
        b0 = d.textbbox((0, 0), label, font=font)
        bb = d.textbbox((x, y - (b0[1] + b0[3]) / 2), label, font=font)
        boxes.append((si, y, bb))
    for si, y, bb in boxes:
        rect = [bb[0] - NUM_PAD, bb[1] - NUM_PADY, bb[2] + NUM_PAD, bb[3] + NUM_PADY]
        d.rectangle(rect, fill=PAPER)
        _rec('whiteout', rect, y=y, si=si)
    for si, y, bb in boxes:
        b0 = d.textbbox((0, 0), label, font=font)
        d.text((x, y - (b0[1] + b0[3]) / 2), label, fill=INK, font=font)
        _rec('digit', bb, si=si, y=y, label=label)
    return boxes

def sym(x, y, s, font, fill=GREY, part=None, anchor='la'):
    bb = d.textbbox((x, y), s, font=font, anchor=anchor)
    d.text((x, y), s, fill=fill, font=font, anchor=anchor)
    _rec('sym', bb, s=s, part=part)

def sym_above(ys, si, x, s, font, fill=GREY):
    """Símbolo técnico flotando justo encima de su cuerda (sin tocar la de arriba)."""
    y = ys[si]
    b0 = d.textbbox((0, 0), s, font=font)
    top = y - 8 - (b0[3] - b0[1])
    d.text((x, top - b0[1]), s, fill=fill, font=font)
    bb = d.textbbox((x, top - b0[1]), s, font=font)
    _rec('sym', bb, s=s, si=si)
    return bb

def ts(ys, x, a, b, font=F_TS, center=False, gap=8):
    """Métrica serif apilada con estilo propio de partitura: numerador y denominador
    se traban alrededor de la línea media con un gap fijo (como el grabado real, donde
    las cifras del compás casi se tocan), con whiteout que corta las cuerdas a su paso.
    Con center=True, x es el centro de la columna y el par se centra por tinta."""
    ymid = ys[2]
    parts = []
    for s, part in ((a, 'num'), (b, 'den')):
        b0 = d.textbbox((0, 0), s, font=font)
        parts.append((s, part, b0))
    if center:
        w = max(p[2][2] - p[2][0] for p in parts)
        x = x - w / 2 - min(p[2][0] for p in parts)
    h_num = parts[0][2][3] - parts[0][2][1]
    h_den = parts[1][2][3] - parts[1][2][1]
    tops = {'num': ymid - gap / 2 - h_num, 'den': ymid + gap / 2}
    for s, part, b0 in parts:
        ty = tops[part] - b0[1]
        bb = d.textbbox((x, ty), s, font=font)
        d.rectangle([bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3], fill=PAPER)
        d.text((x, ty), s, fill=INK, font=font)
        _rec('whiteout', [bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3], y=(bb[1] + bb[3]) / 2, si=None, ts=True)
        _rec('sym', bb, s=s, part=part)

# Silencio de negra: contorno propio (40 vértices) de la forma canónica, medido sobre
# el glifo U+1D13D de Noto Music (solape de silueta 0.89; plantilla en shapes/). Dos
# espacios de alto. No depende de ninguna fuente instalada: el signo viaja con el generador.
REST = [(3.9,0.0),(7.4,0.0),(15.2,10.0),(17.5,12.6),(17.5,14.4),(10.3,25.0),(10.3,28.6),(13.2,34.0),
        (14.4,35.4),(17.5,38.0),(17.5,40.1),(15.7,41.9),(13.3,40.0),(8.5,40.0),(7.4,41.9),(6.3,44.0),
        (9.4,51.6),(10.2,52.6),(9.6,53.8),(8.2,53.4),(1.2,45.8),(0.2,43.0),(0.2,37.2),(1.0,36.2),
        (3.2,35.0),(9.4,35.0),(10.5,35.0),(11.2,34.0),(10.3,33.0),(9.3,31.8),(7.4,30.4),(5.0,27.2),
        (2.6,23.8),(1.0,21.2),(3.0,19.6),(5.6,16.8),(7.6,13.6),(8.6,10.0),(8.6,8.4),(6.2,4.6)]

def rest(ys, x):
    """Silencio genérico (figura de negra): contorno vectorial propio, dos espacios de
    alto, centrado en el pentagrama. Sin hueco blanco: como en partitura, el silencio
    se dibuja sobre las líneas continuas (no se asienta sobre una cuerda, a diferencia
    de un dígito) y así no corta ninguna."""
    ym = (ys[2] + ys[3]) / 2
    k = 2 * STAFF_STEP / 54               # 1 celda del mapa ≈ 1 px real
    w, h, ss = 24, 60, 8                  # lienzo con holgura, sobremuestreo ×8
    im = Image.new('L', (w * ss, h * ss), 0)
    pts = [((c + 0.5 - 9.0) * k * ss + w * ss / 2, (f + 0.5 - 27.0) * k * ss + h * ss / 2) for c, f in REST]
    ImageDraw.Draw(im).polygon(pts, fill=255)
    im = im.resize((w, h), Image.Resampling.LANCZOS)
    ox, oy = int(round(x - w / 2)), int(round(ym - h / 2))
    img.paste(INK, (ox, oy, ox + w, oy + h), im)
    bbm = im.point(lambda v: 255 if v > 96 else 0).getbbox()
    bb = [ox + bbm[0], oy + bbm[1], ox + bbm[2] - 1, oy + bbm[3] - 1]
    _rec('sym', bb, s='rest', part='quarter', shape='quarter_rest')
    return bb

def slur(ys, si, bb1, bb2):
    """Arco punta a punta a ras de las notas; panza proporcional al vano,
    con techo: nunca roza la cuerda inmediatamente superior."""
    y = ys[si]
    span = bb2[0] - bb1[2]
    room = (ys[si - 1] - y - 10) if si > 0 else 40   # hueco libre hasta la cuerda de arriba
    h = max(12, min(24, span // 5 + 8, room))
    box = [bb1[2] + 1, y - h - 4, bb2[0] - 1, y - 4]
    d.arc(box, start=150, end=390, fill=GREY, width=3)
    _rec('arc', box, si=si, y=y)

def slide(ys, si, bb1, bb2):
    """Línea de slide que ocupa el vano entre las dos notas, sin tocar la tinta."""
    y = ys[si]
    x1, x2 = bb1[2] + 3, bb2[0] - 3
    d.line([(x1, y - SLIDE_RISE), (x2, y + SLIDE_DROP)], fill=GREY, width=3)
    _rec('slide', [x1, y - SLIDE_RISE, x2, y + SLIDE_DROP], si=si, y=y)

def bend_arrow(ys, si, bb1, bb2):
    """Flecha de bend de la nota 1 a la nota 2 (arco ascendente + punta)."""
    y = ys[si]
    x, x_to = bb1[2] + 2, bb2[0]
    box = [x - 4, y - 48, x_to + 8, y - 6]
    d.arc(box, start=200, end=340, fill=GREY, width=3)
    tri = [(x_to + 8, y - 28), (x_to - 4, y - 22), (x_to, y - 38)]
    d.polygon(tri, fill=GREY)
    _rec('arc', box, si=si, y=y, bend=True)
    _rec('arrow', [min(p[0] for p in tri), min(p[1] for p in tri),
                   max(p[0] for p in tri), max(p[1] for p in tri)], si=si, y=y, bend=True)

def bar(x, ys, w=3):
    d.line([(x, ys[0]), (x, ys[5])], fill=LINE, width=w)
    _rec('bar', [x - w // 2, ys[0], x + w // 2, ys[5]], w=w)

def rep_dots(x, ys, r=3):
    for yy in ((ys[1] + ys[2]) / 2, (ys[3] + ys[4]) / 2):
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=LINE)
        _rec('dot', [x - r, yy - r, x + r, yy + r])

# ---------- cabecera ----------
CUR['region'] = 'header'
REGIONS['header'] = {'rect': (0, 0, W, 160)}
sym(70, 48, "GuitarTabsMD — Specimen de signos", F_TIT, INK)
sym(70, 110, "v" + VERS + " · lámina de referencia del sistema gráfico · render vectorial estilo partitura", F_SUB, GREY)
d.line([(70, 154), (W - 70, 154)], fill=SOFT, width=2)
_rec('rule', [70, 153, W - 70, 155])

colx = [M, M + CW + GAP, M + 2 * (CW + GAP)]
rowy = [GY + i * (CH + 24) for i in range(4)]

def cell(ci, ri, n, title, desc):
    cx, cy = colx[ci], rowy[ri]
    reg = f'cell{n:02d}'
    CUR['region'] = reg
    REGIONS[reg] = {'rect': (cx, cy, cx + CW, cy + CH)}
    d.rectangle([cx, cy, cx + CW, cy + CH], outline=SOFT, width=2)
    _rec('cellframe', [cx, cy, cx + CW, cy + CH])
    d.text((cx + 16, cy + 12), f"{n:02d}", fill=TAG, font=F_DES)
    _rec('numtag', d.textbbox((cx + 16, cy + 12), f"{n:02d}", font=F_DES))
    ys = staff(cx + 92, cx + CW - 26, cy + 76)
    d.text((cx + 16, cy + CH - 66), title, fill=INK, font=F_LAB)
    _rec('lab', d.textbbox((cx + 16, cy + CH - 66), title, font=F_LAB))
    d.text((cx + 16, cy + CH - 30), desc, fill=GREY, font=F_DES)
    _rec('desc', d.textbbox((cx + 16, cy + CH - 30), desc, font=F_DES))
    return cx, ys

cx, ys = cell(0,0, 1, "Dígitos de traste", "sobre la línea; whiteout; 0 = al aire")
num(ys,2,cx+133,"5"); num(ys,2,cx+223,"12"); num(ys,2,cx+323,"0")
cx, ys = cell(1,0, 2, "Letras de técnica", "h · p · s · b — infix comunitario")
for i,t in enumerate(['h','p','s','b']): num(ys,2,cx+114+i*74,t,F_TEC)
cx, ys = cell(2,0, 3, "Ligadura (slur)", "hammer / pull: conecta las dos notas")
b1 = num(ys,2,cx+162,"5"); b2 = num(ys,2,cx+292,"7"); slur(ys,2,b1,b2)
cx, ys = cell(0,1, 4, "Slide", "línea inclinada entre los números")
b1 = num(ys,2,cx+157,"5"); b2 = num(ys,2,cx+297,"3"); slide(ys,2,b1,b2)
cx, ys = cell(1,1, 5, "Silencio (genérico)", "figura de negra · dura la figura vigente")
rest(ys, cx+236)
cx, ys = cell(2,1, 6, "Acorde (columna)", "notas simultáneas alineadas verticalmente")
chord(ys,[2,3,4],cx+157,"5")
chord(ys,[2,3],cx+297,"3")
cx, ys = cell(0,2, 7, "Nota fantasma", "paréntesis — convención UG")
ghost(ys,2,cx+216,"5")
cx, ys = cell(1,2, 8, "No se re-ataca", "marca ~ tras el número (let-ring / tie)")
num(ys,2,cx+199,"7"); sym_above(ys,2,cx+259,"~",F_TEC)
cx, ys = cell(2,2, 9, "Barras de compás", "simple · final doble · repetición (propuesta)")
bar(cx+142,ys,3)
bar(cx+222,ys,3); bar(cx+232,ys,6)
rep_dots(cx+302,ys); bar(cx+320,ys,3); bar(cx+328,ys,3)
cx, ys = cell(0,3, 10, "Métrica (serif)", "4/4 · 3/4 · 6/8 — apilada, estilo partitura")
for i,(a,b) in enumerate([('4','4'),('3','4'),('6','8')]):
    ts(ys, cx+144+i*92, a, b, center=True)
cx, ys = cell(1,3, 11, "Repetición / sección", "xN tras el compás · [Etiqueta] rotula")
sym(cx+147, ys[0]-24, "x3", F_SM, INK, anchor='ld'); sym(cx+257, ys[0]-24, "[Solo]", F_SM, INK, anchor='ld')
cx, ys = cell(2,3, 12, "Candidatos v2", "vibrato · dead x · palm mute · armónicos")
num(ys,2,cx+137,"5"); sym_above(ys,2,cx+194,"~~",F_TEC)
num(ys,2,cx+267,"x",F_TEC); sym_above(ys,2,cx+304,"PM",F_SM)

# ---------- fraseo en DOS sistemas (wrapping real) ----------
fy = rowy[3]+CH+36
CUR['region'] = 'phrasehead'
REGIONS['phrasehead'] = {'rect': (M - 4, fy - 6, W - M + 4, fy + 44)}
sym(M, fy, "Fraseo de muestra — todo el sistema en contexto (dos sistemas)", F_LAB, INK)
sx0 = M+80
yA, yB = fy+64, fy+64+266
CUR['region'] = 'phraseA'
REGIONS['phraseA'] = {'rect': (M - 4, yA - 56, W - 80, yA + 5 * 26 + 20)}
ysA = staff(sx0, W-90, yA, step=26)

CUR['region'] = 'phraseB'
fx = sx0+70
bx3 = fx+475
sxB1 = 630                       # sistema final corto: cola = mismo aire que el izq (~30px)
REGIONS['phraseB'] = {'rect': (M - 4, yB - 56, sxB1 + 10, yB + 5 * 26 + 20)}
ysB = staff(sx0, sxB1, yB, step=26)

CUR['region'] = 'phraseA'
fx = sx0+70
ts(ysA, fx-32, '4', '4', F_TSS)
b1 = num(ysA,2,fx+10,"5",F_SM); b2 = num(ysA,2,fx+80,"7",F_SM); slur(ysA,2,b1,b2)
ghost(ysA,2,fx+170,"5",F_SM)
b1 = num(ysA,2,fx+270,"5",F_SM); b2 = num(ysA,2,fx+370,"3",F_SM); slide(ysA,2,b1,b2)
b1 = num(ysA,2,fx+470,"7",F_SM); b2 = num(ysA,2,fx+570,"9",F_SM); bend_arrow(ysA,2,b1,b2)
bar(fx+660, ysA, 3)
cx2 = fx+710
chord(ysA,[2,3],cx2,"5",F_SM)
b1 = num(ysA,2,cx2+95,"7",F_SM); b2 = num(ysA,2,cx2+170,"5",F_SM); slur(ysA,2,b1,b2)
num(ysA,2,cx2+265,"3",F_SM)
bar(cx2+345, ysA, 3)
sym(cx2+357, ysA[0]-24, "x2", F_SM, INK, anchor='ld')

CUR['region'] = 'phraseB'
fx = sx0+70
ts(ysB, fx-32, '4', '4', F_TSS)
num(ysB,2,fx+40,"7",F_SM); sym_above(ysB,2,fx+78,"~",F_TEC)
chord(ysB,[1,2,3],fx+190,"5",F_SM)
bar(fx+325, ysB, 3)
bar(fx+369, ysB, 3); bar(fx+379, ysB, 6)

CUR['region'] = 'footer'
REGIONS['footer'] = {'rect': (M - 4, H - 60, W - M + 4, H)}
sym(M, H-50, "GuitarTabsMD · specimen v" + VERS + " · " + FECHA + " · signos aprobados por la autora + candidatos v2", F_DES, GREY)
img.save(OUT)
print("OK:", OUT, img.size, "| prims:", len(PRIMS))
