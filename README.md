# tabmd — GuitarTabsMD v0.1 (prototipo)

Prototipo del render de **GuitarTabsMD**, un DSL propio de tablaturas de
guitarra que vive en bloques ` ```gtab ` de Markdown. Decisiones de v0.1
cerradas por la autora. Dos piezas: el motor (`prototype/`, Python stdlib
puro, sin dependencias) y el specimen de signos (`design/`, requiere Pillow).

## Estructura

- `prototype/tabmd.py` — parser + validador tolerante + render ASCII en un
  archivo. Funciones puras (`parse`, `validate`, `render`) + `main` que lee
  un archivo o stdin.
- `prototype/render_svg.py` — capa vectorial sobre el mismo `Document`:
  sistemas SVG (stdlib puro, sin dependencias).
- `prototype/example.gtab` — caso de prueba canónico.
- `prototype/test_tabmd.py` — los 6 tests mínimos del motor.
- `prototype/test_render_svg.py` — tests de la capa SVG.
- `design/` — specimen de signos: lámina con el detalle de cada signo y el
  fraseo (fase actual del proyecto; requiere Pillow). El prototipo no la usa
  todavía.
  - `design/specimen.py` — generador de la lámina.
  - `design/check_geom.py` — verificador: reglas de colocación más identidad de
    cada signo contra su plantilla; sale con código 1 si hay defectos.
  - `design/shapes/` — plantillas canónicas de los signos vectoriales.
  - `design/ITERACIONES.md` — historial de refinamiento (v02 → v12).
  - `design/specimen_final.png` — lámina vigente; `specimen_vNN.png`, el histórico.

## Lámina de signos (design/)

    cd design
    python3 specimen.py salida.png                  # solo genera
    python3 check_geom.py specimen.py salida.png    # genera y verifica

El render es determinista: la misma versión da siempre el mismo archivo.

## Correr

    python3 prototype/tabmd.py prototype/example.gtab
    cat prototype/example.gtab | python3 prototype/tabmd.py

El render va a **stdout**; los warnings (con línea, compás y desfase
exacto) a **stderr**. La validación nunca rechaza: estilo bar check de
LilyPond, avisa y el render sigue.

## Render SVG

    cd prototype
    python3 render_svg.py -o salida.svg example.gtab

Primera capa vectorial sobre el mismo parser: sistemas de hasta cuatro
compases, cuerdas sólidas, barras, dígitos con máscara, técnicas h/p/s/b,
acordes en columna, silencio de negra y métrica con estilo de partitura.
Stdlib puro; el SVG se abre en cualquier navegador. Pendiente para el
producto: fuente embebida, barra de repetición con puntos y playback.

## Tests

    python3 prototype/test_tabmd.py       # asserts planos
    python3 -m pytest prototype/ -q       # si tienes pytest

## El DSL en 30 segundos

    % tuning: standard        # metadata; solo «standard» (otro → warning)
    [Intro]                   # sección (se registra, no valida)
    4/4  :8 5h7/3 3/3 5/3 5s3/3 :4 3/3 |   # un compás por línea
    4/4  (5/3 5/4) :8 (3/3 3/4) 3/3 |  x3  # acordes en columna; x3 repite

- `traste/cuerda` (`5/3`); cuerda 1 = e aguda … 6 = E grave. `x/3` = dead note
  (mano apagada sobre la cuerda): cuenta como evento y se dibuja «x».
- Técnica infix `5h7/3` (`h` hammer, `p` pull, `s` slide, `b` bend):
  dos eventos rítmicos de la misma cuerda.
- `(5/3 5/4)` acorde: notas simultáneas, una sola duración.
- `:8` / `:4` duración sticky (corcheas / negras); default negra.
- `-` silencio (dura la figura vigente). `x3` al final repite el compás.
- Aire del render: +1 guion por corchea, +2 por negra tras cada glifo
  (el ancho del número no come aire); e arriba, E abajo.
