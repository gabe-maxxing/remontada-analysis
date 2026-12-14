# Kaoly (.kao) · Remontada Analysis

[![Desarrollado en Kaoly](../../assets/kaoly.svg)](../../KAOLY.md)

[English](../../README.md) · [Español](README.md) · [Català](../ca/README.md) · [简体中文](../zh-CN/README.md) · [Français](../fr/README.md) · [Nederlands](../nl/README.md)

> Soy Gabriel. He creado este proyecto con **Kaoly**, mi propio lenguaje de programación. **¿Quieres probar .kao?** [Cuéntame qué crearías](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). Con una frase basta.

*Cada pase, una nota.* Escucha los 97 pases que completó Messi en Wembley, sigue la jugada que dejó a Villa solo ante el portero en el 4–0 o descubre qué ocurre cuando un sistema de seguimiento pierde de vista a un jugador.

[Escuchar Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [Descargar la versión 0.8.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0) · [Guía de Kaoly](../../KAOLY.md) · [Biblioteca de Python](../../LIBRARY.md)

## Lenguaje y tecnologías

| Lenguaje de programación | [**Kaoly (`.kao`)**](../../KAOLY.md) |
| --- | --- |
| Entorno de ejecución | Python 3 |
| Seguimiento de jugadores | YOLO11n · ByteTrack |
| Sonido y música | NumPy · MIDI |
| Gráficos y vídeo | Pillow · SVG · FFmpeg |

## Messi 10 · sigue a un jugador

**[Descarga Messi 10](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip)**, descomprime el archivo y abre `follow.html`. Sigue el ID `1.10` o cualquier otro en una simulación con jugadores anónimos. La flecha blanca indica quién podría controlar el balón.

Tras instalar la herramienta de línea de comandos, [abre un archivo .messi](../../docs/MESSI.md) desde la raíz del repositorio.

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
```

[Calibra las dos equipaciones](../../docs/SHIRTREF.md) con el vídeo original. [Las cuatro paletas de contraste](../../docs/KITVIEW.md) solo cambian la visualización. Pausa el vídeo para [marcar el balón a mano](../../docs/SEEDBALL.md), [revisar el posible control](../../docs/TOUCH.md) o examinar las [trayectorias comprimidas](../../docs/ROUTES.md).

[Las pruebas de seguimiento](../../benchmark/ID-GAPS.md) explican cómo HOTA combina detección y seguimiento y cómo IDF1 mide si cada jugador conserva el ID correcto. [Guía de Claude Code](../../CLAUDE.md)

## Cinco experimentos en Kaoly

[Descarga el laboratorio sin conexión](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip), descomprime el archivo y abre `lab.html`.

Con [Messi Vision y Football Multiverse](../../benchmark/VISION.md) puedes comparar opciones de pase, mover a un defensa y ver cómo cambia el orden de preferencia. Explora un ejercicio simulado a ras de césped en **3D Digital Twin**. Usa [Kaoly Football Queries y Camp Nou Orchestra](../../docs/FOOTBALL.md) para filtrar pases y convertir la final de Wembley de 2011 en 1059 notas.

[Guía del laboratorio](../../docs/LAB.md) · [Envía solo los archivos que necesitas](../../docs/PACKETS.md)

[Cinco tiros en Wembley](../../docs/SHOTS.md) · [Seguimiento en directo](../../docs/LIVE.md) · [Selección más rápida](../../docs/PREPARED.md)

## Seguimiento de futbolistas · cómo ordenar los identificadores

En tres segundos de vídeo de la Bundesliga, el sistema asignó **37 identificadores temporales**. Si pierde de vista a alguien, puede asignarle otro ID cuando reaparece. ¿Qué trayectorias corresponden a la misma persona?

**[Explora los 37 ID en línea](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)**

Pulsa **Start review** para comparar las trayectorias, empezando por la propuesta con la puntuación más baja. Con **Below cutoff** verás solo las propuestas por debajo del umbral. ¿Las dos trayectorias corresponden a la misma persona? Elige **Same** (sí), **Different** (no) o **Unsure** (tengo dudas). Las etiquetas no fusionan los ID.

[Descarga el ejemplo interactivo](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html) y abre `ids.html` en tu equipo. Guarda las etiquetas con **Download JSON** antes de cerrar la pestaña. Para retomar la revisión del mismo informe, pulsa **Load JSON**.

### Por qué nueve fotogramas pueden tener pesos distintos

Los ID `1.24` y `1.47` aparecen en nueve fotogramas cada uno. Su valor medio de información (`information_value`) es **0,230** y **0,135**, respectivamente. Una posición repetida aporta poco. Cada observación se pondera según el movimiento entre fotogramas, la visibilidad y la proximidad de otras trayectorias.

El modelo combina esos datos con la cobertura, los intervalos sin detecciones y el movimiento para estimar la constancia con que cada ID sigue a la misma persona. Los valores de `identity_weight` son **0,765** y **0,077**. Otro modelo compara el final de una trayectoria con el inicio de la siguiente y asigna al enlace un `selection_score` de **0,942**. Las puntuaciones no están calibradas. La identidad del jugador sigue sin verificarse.

Así se obtiene la clasificación en **Kaoly** (`.kao`).

```kao
from remontada.selection import select_ids
import json
from pathlib import Path
let report = json.loads(Path('examples/tracks.json').read_text())
let result = select_ids(report)
for track in result['tracks']:
    if track['id'] in ('1.24', '1.47'):
        show(track['id'], track['information_value'], track['identity_weight'])
for link in result['links']:
    if link['selected']:
        show(link['source'], link['target'], link['selection_score'])
```

Para probarlo en una copia local del repositorio, usa Python 3.10 o posterior en un entorno virtual. El compilador de Kaoly es privado. El paquete incluye el código fuente original y el código Python generado, por lo que puedes ejecutar estos comandos sin el compilador.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada select examples/tracks.json --out my-selection.json
remontada review examples/tracks.json --out my-review.html
```

Compara el resultado con [la clasificación de ejemplo](../../examples/ranking.json). La **evaluación con SportsMOT** es un experimento independiente. A partir de las anotaciones, se eliminan algunos recuadros que delimitan a los jugadores y se desplazan otros antes de pasar la secuencia a ByteTrack. Se usan 15 clips de fútbol para el entrenamiento y otros 15 para la validación. Así se estudia cómo responde la clasificación a errores controlados. En el ejemplo de los 37 ID no se ha verificado a qué jugador corresponde cada uno.

### v0.6 · Cuando los jugadores se cruzan

Si hay datos de las camisetas, `--hybrid` compara la apariencia y el movimiento. Marca las coincidencias dudosas para su revisión y usa solo el movimiento cuando faltan datos visuales. [Comparar datos completos y parciales de las camisetas](../../benchmark/HYBRID.md)

### v0.5 · Más enlaces recuperados en SportsMOT

En la misma simulación controlada de validación con SportsMOT, el modelo opcional `--recall` recuperó **717 de las 740** continuaciones posibles (**96,89 % de sensibilidad**). De los 731 enlaces seleccionados, 14 fueron erróneos (**98,08 % de precisión**). El modelo recuperó 205 de las 227 continuaciones que la versión 0.4 había pasado por alto y omitió una que esa versión sí había detectado.

En una simulación aparte con jugadores que se cruzan, la sensibilidad subió al 44,67 % y la precisión cayó al 56,36 %. Revisa los enlaces propuestos antes de unir trayectorias.

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

[Comparar los dos modelos en esta simulación](../../benchmark/RECALL.md)

### v0.4 · 96,98 % de precisión y 69,32 % de sensibilidad en SportsMOT

Con solo datos de movimiento, la versión 0.4 seleccionó **529 enlaces** en los mismos 15 clips de validación de la prepublicación. Hubo **513 aciertos** y **16 errores**. Se recuperaron 513 de las 740 continuaciones posibles. En conjunto, se superaron los dos objetivos (95 % de precisión y al menos un 25 % de sensibilidad). En uno de los vídeos de origen, la precisión quedó por debajo del 95 %.

En otra prueba con 120 clips sintéticos de jugadores que se cruzan, el selector con todas las señales opcionales alcanzó un **60,91 % de precisión y un 29,08 % de exhaustividad**. Tras observar estos fallos, desarrollamos una comprobación opcional del movimiento y la equipación. Los [resultados con nuevas simulaciones](../../benchmark/VERIFICATION.md) solo describen ese generador. Falta medir la precisión visual en partidos reales.

[Selector en Kaoly](../../src/remontada/selection.kao) · [Todas las evaluaciones y sus métodos](../../benchmark/SUITE.md)

#### Resultados anteriores

**v0.2** · Al conservar el **80 % de las observaciones**, la proporción que correspondía a una persona distinta de la más frecuente en cada ID bajó del **6,82 % al 4,25 %** frente a la clasificación por duración. De los 775 enlaces propuestos, 653 fueron correctos y 122 erróneos.

**v0.3** · El umbral elegido con los clips de entrenamiento marcó para revisión **376 de los 775** enlaces de los clips de validación. Entre ellos había **92 de los 122 enlaces erróneos** y 284 correctos. Quedaron sin marcar 30 enlaces erróneos.

[Código de la clasificación](../../src/remontada/identity.kao) · [Prepublicación en inglés](../../paper/identity.pdf) · [Reproducir la evaluación](../../benchmark/README.md) · [SportsMOT, de Cui y colaboradores](https://github.com/MCG-NJU/SportsMOT) (CC BY-NC 4.0)

## Para Leo · 97 pases, 97 notas

En Wembley, en 2011, once compañeros recibieron pases de Messi. Cada uno tiene un timbre propio en la partitura. La segunda lámina recorre las dos asistencias de zurda que dio Messi a David Villa en el Clásico del 5–0.

<img width="20%" alt="Messi levanta su camiseta con el 10 el 23 de abril de 2017." src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="38%" src="../../examples/para-leo/para-leo.png" alt="Para Leo, un disco con 97 marcas de colores que representan los pases completados por Messi."></a>
<a href="../../examples/para-leo/antes-del-gol.svg"><img width="38%" src="../../examples/para-leo/antes-del-gol.png" alt="Dos pases de Messi a Villa en el Clásico de 2010."></a>

[Dedicatoria en español](../../examples/para-leo/) · [Estudio de la final de Wembley](../../WEMBLEY.md) · [MP4, MP3, MIDI y láminas](../../downloads/README.md) · [Código fuente en Kaoly](../../src/remontada/)

### Para Leo · Las últimas 46 notas

Preparé este corte vertical de 20,5 segundos con Kaoly, Pillow y FFmpeg. Dejé lista la siguiente instrucción para el acabado final en Compound para Mac. Ese paso sigue pendiente.

**[Ver el vídeo y copiar el prompt](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/)** · [Descargar el MP4 de partida](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [Preparación y créditos](../../examples/compound/) · [Archivo de instrucciones](../../examples/compound/prompt.txt) · [Paquete de edición para Compound](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip)

<details>
<summary>Copiar la instrucción para Compound</summary>

```text
Finish para-leo-vertical.mp4 as a 9:16 tribute to Leo Messi in the style of a printed record sleeve. Warm the paper slightly, add a faint print texture to the blank margins and keep the navy disc crisp. Preserve all 615 frames in order, the pass colours, names, credits and original stereo mix in sync. Hold the existing “Gràcies, Leo.” ending. Add no footage, captions, logos, voice or music. Export 20.5 seconds at 1080 × 1920, 30 fps, H.264 with stereo AAC.
```

</details>

Editing workflow inspired by [Compound](https://compound.mov/).

### Dibuja un pase en Python

Una vez instalada la biblioteca, dibuja una escena y expórtala en dos formatos, SVG y PNG.

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

En la [guía de la biblioteca](../../LIBRARY.md) encontrarás ejemplos de uso de Pillow y FFmpeg, además de ejemplos musicales.

## Explora los partidos

| Barcelona 5–0 Real Madrid · cuarto gol | Seguimiento en vídeo · clip independiente de la Bundesliga |
| --- | --- |
| ![Último pase de Messi a Villa, en dorado](../../examples/goal-4.png) | ![Posiciones estimadas de los pies y pequeños tramos de las trayectorias sobre el campo](../../examples/pitch.png) |
| [1–0](../../examples/goal-1.png) · [2–0](../../examples/goal-2.png) · [3–0](../../examples/goal-3.png) · [4–0](../../examples/goal-4.png) · [5–0](../../examples/goal-5.png) | [Observaciones](../../examples/tracks.json) · [Puntos de calibración](../../sample.json) |

[Arquitectura y tecnologías](../../ARCHITECTUUR.md) · [Guía de análisis de fútbol](../../SKILL.md) · [Seguimiento en vídeo](../../trace.kao) · [Análisis de partidos](../../barca.kao)

### Empieza por el mapa del campo

Ejecuta estos comandos desde la raíz del repositorio. Para el mapa y la pizarra táctica solo necesitas Pillow, además de la biblioteca estándar de Python. Se han probado en Linux con Python 3.12 y la fuente DejaVu Sans Bold, disponible en el paquete `fonts-dejavu-core` de Debian y Ubuntu.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

Abre `pitch.png`. Para examinar otro de los 75 fotogramas de la muestra, prueba con `FRAME=39 python generated/map.py`.

### Pizarra táctica del Barça

Lee las [condiciones de StatsBomb](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) antes de descargar los datos. El programa de descarga comprueba cuatro sumas de verificación SHA-256 y se detiene si alguna no coincide.

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

Abre `Barca.html` en el navegador de tu equipo. Elige el Clásico de 2010 o la final de la Champions League de 2011. Desplaza el control deslizante para seguir el balón y selecciona a un jugador en el momento del remate. Las posiciones proceden de los eventos registrados durante el partido. El seguimiento en vídeo funciona por separado.

### Analiza tu propio vídeo

Instala FFmpeg con libx264 y las versiones de [PyTorch y torchvision](https://pytorch.org/get-started/locally/) adecuadas para tu equipo. Para la prueba con CPU se usaron torch 2.15.0 y torchvision 0.29.2. Utiliza un vídeo con una frecuencia de fotogramas constante. La primera vez, el programa puede descargar los pesos de YOLO11n. Para evitar la descarga, indica en `MODEL` la ruta de un archivo local de confianza.

```sh
python -m pip install -r requirements.txt
CLIP=/path/to/attack.mp4 FRAMES=150 python generated/trace.py
```

Guarda los resultados anteriores antes de volver a ejecutar el programa. Este escribe un vídeo sin sonido, `review.mp4`, y el archivo `tracks.json` en el directorio de trabajo. Cada ID solo es válido dentro de un mismo plano y también puede corresponder a un árbitro. Las detecciones del balón son provisionales. Para determinar los equipos, los nombres de los jugadores y la posesión, así como para sincronizar los datos con el reloj del partido, hacen falta otras fuentes.

Añade `--enrich` a `generated/trace.py` para compensar el movimiento de la cámara, extraer descriptores de color de las camisetas, agruparlas de forma provisional y estimar los solapamientos. El [módulo de aprendizaje](../../src/remontada/feedback.kao) usa las respuestas **Same** y **Different** para dar prioridad a los casos dudosos en la revisión. La selección se mantiene intacta.

Para **proyectar las posiciones sobre el campo**, indica al menos cuatro pares de puntos por fotograma de calibración. Repártelos por todo el campo y evita que estén alineados. A cada posición en píxeles de la imagen ajustada a 960 px de ancho le corresponde una posición en metros medida desde la esquina superior izquierda de un campo de 105 × 68 m. El archivo `sample.json` incluido solo sirve para el clip de Roboflow. En `CUTS`, indica el primer fotograma de cada nuevo plano, contando a partir de cero. Vuelve a calibrar tras cada corte y comprueba si la proyección se desvía o si cambian los ID.

```sh
CLIP=/path/to/attack.mp4 PITCH=pitch.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### Trabaja con Kaoly

Kaoly 1.2.0 generó los archivos de `generated/`. Para hacer cambios, edita los archivos fuente `.kao` correspondientes en la raíz del proyecto. Si tienes acceso al compilador, usa `kaoly run <name>.kao` con las mismas variables de entorno. Al compilar, elige una ruta de salida nueva porque el compilador solo crea archivos nuevos.

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## Verificación y créditos

- Las [comprobaciones](../../check.kao) abarcan cinco mapas, nueve goles, la proyección sobre el campo y las observaciones registradas. Ejecuta Python sin optimizaciones para mantener activas las instrucciones `assert`.
- La [muestra de Roboflow Sports](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh) utiliza los primeros 75 fotogramas de `2e57b9_0.mp4` a 25 fotogramas por segundo. Con `PITCH=sample.json FRAMES=75`, el sistema registró 1339 observaciones de personas visibles. Una misma persona puede aparecer en muchos fotogramas. La precisión debe evaluarse por separado.
- Los datos de los partidos 69299 y 18236 proceden de [StatsBomb Open Data](https://github.com/hudl/open-data). Limita los análisis a fines no comerciales, conserva el [logotipo](https://github.com/hudl/open-data/tree/master/img) y respeta las condiciones de uso de los datos. Guarda los archivos JSON descargados y la pizarra HTML con los datos incorporados solo en tu equipo.
- El repositorio excluye las grabaciones de los partidos, los pesos del detector YOLO y el compilador de Kaoly. Antes de reutilizar el material, revisa la [licencia de Ultralytics](https://www.ultralytics.com/license) y tus derechos sobre las imágenes.

<img src="../../assets/statsbomb.png" width="210" alt="StatsBomb">
