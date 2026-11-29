# 3XS (Simple Stem Separator)

CLI y app de escritorio para separar stems de audio y, sobre todo, **sacar la
guitarra de un tema** conservando las voces. Pensado para armar covers: te queda
una mezcla `NO GUITAR` en WAV de alta calidad para tocar encima.

## Pipeline

Dos etapas sobre GPU:

1. **SCNet XL IHF** separa `vocals`, `drums`, `bass`, `other`.
2. **MelBand RoFormer** dedicado a guitarra extrae `guitar` del mix completo.
3. Se reconstruye `NO GUITAR = mix - guitar` y se corre **una cascada suave**
   (0.5) para bajar el bleed residual, con control de picos a -0.1 dBFS.

El TTA queda apagado por defecto porque suaviza los ataques y empeora el bleed
en metal. El camino viejo de Demucs (`htdemucs`, `htdemucs_ft`, `htdemucs_6s`)
sigue disponible con `--engine demucs`.

## Requisitos

- Python 3.10 - 3.13
- GPU NVIDIA recomendada (verificado en RTX 4060 Laptop 8 GB, CUDA 12.8)
- `ffmpeg` solo si vas a leer MP3

## Instalacion

```bash
conda activate stemSEP

# GPU (instalar primero torch CUDA)
pip install -r requirements-gpu.txt
pip install -r requirements.txt

# solo CPU
pip install -r requirements.txt
```

Los modelos se descargan solos la primera vez a `models/` y se verifican por
SHA256:

```bash
python models.py                 # ambos modelos
python models.py scnet_xl_ihf    # solo uno
```

## Uso

```bash
conda activate stemSEP

# Lo principal: mezcla sin guitarra, conservando voces
# (mix - guitarra, sin TTA, 1 cascada; es el default de config.json)
python stemsep.py "Sybreed - Bioactive.wav"

# La misma configuracion explicita
python stemsep.py cancion.wav \
  --guitar-input mix --compose subtract --no-tta --cascade 1 --cascade-gain 0.5

# Mejor calidad (mas lento)
python stemsep.py cancion.wav --quality max

# Version rapida para probar
python stemsep.py cancion.wav --quality fast --stems guitar-only

# Probar la reconstruccion vieja por suma de stems
python stemsep.py cancion.wav --guitar-input other --compose sum

# Ensemble de las dos estimaciones de guitarra (other + mix)
python stemsep.py cancion.wav --compose ensemble

# Comparar variantes y generar reporte
python stemsep.py cancion.wav --benchmark --quality max

# Fallback al motor Demucs historico
python stemsep.py cancion.wav --engine demucs --guitar

# CPU
python stemsep.py cancion.wav --device cpu
```

## App de escritorio 3XS (pywebview)

La app se llama **3XS** (*Simple Stem Separator*), con tema crema/negro y logo
transparente. Envuelve el motor en una UI web local (FastAPI + pywebview):

```bash
conda activate stemSEP
pip install -r requirements-app.txt
python desktop.py
```

- **Modo Guitarra**: saltea stage 1 y genera `_full`, `_guitar` y `_noguitar`
  (~91 s medidos para 6:27, residuo -58.0 dB, idéntico al CLI).
- **Modo Full**: corre SCNet y agrega `_vocals`, `_drums`, `_bass`, `_other`.
- Elegís el archivo por drag & drop (se sube por localhost) o con “Buscar”
  (diálogo nativo de Windows).
- Elegís destino escribiendo la ruta o con “Elegir carpeta”. Se recuerda la
  última usada.
- Nombres: `<base>_full.<ext>`, `<base>_guitar.wav`, `<base>_noguitar.wav`,
  sanitizados y truncados para rutas largas, sin sobrescribir.
- Presets Rápido / Calidad / Máxima / Ensemble + panel avanzado.
- Progreso por etapa con ETA, cancelar entre etapas, players y ZIP.

Datos de la app: `%LOCALAPPDATA%\stemSEP` (modelos, config, logs, uploads).
Servidor headless para pruebas: `python desktop.py --headless --port 8765`.

### Build e instalador

```powershell
conda activate stemSEP
pip install -r requirements-app.txt
powershell -ExecutionPolicy Bypass -File build.ps1
```

Genera `dist\3XS\3XS.exe` y `dist\3XS.zip`. Si está instalado
**Inno Setup 6**, también `dist\installer\3XS-setup-0.1.0.exe`.
El binario pesa 4-6 GB (torch/CUDA). Si PyInstaller falla por DLLs de
torch/numba, el fallback es `conda-pack` con la misma UI.

## Flags

| Flag | Default | Descripcion |
|---|---|---|
| `input` | - | Archivo `.wav` o `.mp3` |
| `-o, --output` | `./outputs` | Directorio de salida |
| `--engine` | `msst` | `msst` (pipeline nuevo) o `demucs` |
| `--quality` | `high` | `fast`, `high` o `max` |
| `--pcm` | `float` | WAV `float` (32-bit), `pcm24` o `pcm16` |
| `--guitar-input` | `mix` | Bus donde buscar la guitarra: `mix` u `other` |
| `--compose` | `subtract` | `subtract` (`mix - guitar`), `sum` (suma de stems) o `ensemble` (promedio B/C) |
| `--no-tta` | on | Desactiva TTA en la guitarra. Default `true` en `config.json` |
| `--tta` | - | Fuerza TTA aunque `config.json` lo desactive |
| `--cascade` | `1` | Pasadas extra de guitarra sobre el `NO GUITAR` |
| `--cascade-gain` | `0.5` | Ganancia de cada cascada (0-1) |
| `--cascade-band` | full | Banda de la cascada, ej. `80-1500` |
| `--stage1` | `scnet_xl_ihf` | Modelo de 4 stems |
| `--guitar-model` | `melband_guitar` | Modelo de guitarra |
| `--stems` | `all` | `all` guarda todos los stems; `guitar-only` solo guitarra + NO GUITAR |
| `--device` | `cuda` | `cuda` o `cpu` |
| `--models-dir` | `./models` | Cache de pesos |
| `--benchmark` | off | Corre A/B y escribe `report.md` |
| `--list-models` | - | Lista modelos del catalogo |
| `--segment` | auto | Solo Demucs: tamano de segmento |

## Modelos

| Clave | Arquitectura | Rol | Peso |
|---|---|---|---|
| `scnet_xl_ihf` | SCNet XL IHF | 4 stems, mejor `other` publico | 204 MB |
| `melband_guitar` | MelBand RoFormer | guitarra vs resto | 43 MB |
| `htdemucs_6s` | Demucs v4 | baseline con guitarra debil | ~320 MB |
| `htdemucs_ft` | Demucs v4 fine-tuned | fallback de 4 stems | ~320 MB |

## Calidad y tiempos (RTX 4060, tema de 6:27)

| Perfil | Shifts | TTA guitarra | Tiempo aprox (con cascada) |
|---|---|---|---|
| `fast` | 1 | no | ~5 min |
| `high` | 2 | no | ~7 min |
| `max` | 4 | no (salvo `--tta`) | ~15-19 min |

Medido en Sybreed - Bioactive (6:27): `high` + `--cascade 1` tardo 411 s. `max`
es ~16 pasadas por bloque en SCNet (`num_overlap: 4` del YAML). Si el tiempo
importa, `high` es el mejor balance y es el default.

## Output

```
outputs/
└── cancion/
    ├── original/
    │   └── cancion.wav
    ├── vocals.wav
    ├── drums.wav
    ├── bass.wav
    ├── other.wav
    ├── guitar.wav
    ├── no_guitar.wav
    └── cancion - NO GUITAR.wav
```

Con `--compose sum` se agrega tambien `other_no_guitar.wav` (el bus `other` sin
guitarra). Con `--compose subtract`/`ensemble` el `NO GUITAR` es
`mix - guitar`, que preserva mejor los transitorios.

WAV float32 por defecto: no agrega cuantizacion a la salida de los modelos.
La fuente de 16-bit sigue siendo el techo real de calidad.

## Benchmark

`--benchmark` corre A (`htdemucs_6s`), B (SCNet + guitarra en `other`), C
(SCNet + guitarra en `mix`) y D (`htdemucs_ft` + guitarra en `other`), y escribe
`outputs/_bench_<tema>/report.md` con tiempos, picos, consistencia de
reconstruccion y una segunda pasada de guitarra para medir residuo.

Resultado medido sobre Sybreed - Bioactive en `docs/bench-sybreed.md`. El primer
benchmark eligio B (guitarra sobre `other`), pero al escuchar aparecio bleed
puntual. El diagnostico de bleed (`outputs/_fix_bleed/`) mostro que convenia
`mix - guitar` sin TTA + una cascada 0.5:

| Version | Residuo de guitarra (tema completo) |
|---|---|
| Demucs `htdemucs_6s` | -37.9 dB |
| Suma de stems (primer benchmark) | -41.3 dB |
| **Default actual** (`mix - guitar`, no TTA, 1 cascada) | **-58.0 dB** |

En el peor tramo (335-355 s) el bleed bajo de -34.4 dB a -51.5 dB.

## Notas

- En metal la guitarra distorsionada se solapa con bajo y platillos: algo de
  bleed es esperable. El pipeline nuevo reduce mucho el residuo medido pero no
  hace magia.
- Los pesos se descargan en runtime y no se versionan. Revisa sus licencias si
  pensas usarlos comercialmente.
- `--mp3` esta deprecado y se ignora: la salida de calidad es WAV.

## Tests

```bash
conda activate stemSEP
python -m unittest tests/test_stemsep.py -v
```
