# stemSEP

CLI para separar stems de audio y, sobre todo, **sacar la guitarra de un tema**
conservando las voces. Pensado para armar covers: te queda una mezcla
`NO GUITAR` en WAV de alta calidad para tocar encima.

## Pipeline

Dos etapas sobre GPU:

1. **SCNet XL IHF** separa `vocals`, `drums`, `bass`, `other`.
2. **MelBand RoFormer** dedicado a guitarra separa `guitar` del bus `other`
   (o del mix, con `--guitar-input mix`).
3. Se reconstruye `NO GUITAR = vocals + drums + bass + (other - guitar)` con
   control de picos a -0.1 dBFS.

El camino viejo de Demucs (`htdemucs`, `htdemucs_ft`, `htdemucs_6s`) sigue
disponible con `--engine demucs`.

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
python stemsep.py "Sybreed - Bioactive.wav"

# Mejor calidad (mas lento)
python stemsep.py cancion.wav --quality max

# Version rapida para probar
python stemsep.py cancion.wav --quality fast --stems guitar-only

# Guitarra extraida del mix completo en vez del bus "other"
python stemsep.py cancion.wav --guitar-input mix

# Comparar variantes y generar reporte
python stemsep.py cancion.wav --benchmark --quality max

# Fallback al motor Demucs historico
python stemsep.py cancion.wav --engine demucs --guitar

# CPU
python stemsep.py cancion.wav --device cpu
```

## Flags

| Flag | Default | Descripcion |
|---|---|---|
| `input` | - | Archivo `.wav` o `.mp3` |
| `-o, --output` | `./outputs` | Directorio de salida |
| `--engine` | `msst` | `msst` (pipeline nuevo) o `demucs` |
| `--quality` | `high` | `fast`, `high` o `max` |
| `--pcm` | `float` | WAV `float` (32-bit), `pcm24` o `pcm16` |
| `--guitar-input` | `other` | Bus donde buscar la guitarra: `other` o `mix` |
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

| Perfil | Shifts | TTA guitarra | Tiempo aprox |
|---|---|---|---|
| `fast` | 1 | no | ~4 min |
| `high` | 2 | no | ~10 min |
| `max` | 4 | si | ~19 min |

`max` es ~16 pasadas por bloque en SCNet (`num_overlap: 4` del YAML). Si el
tiempo importa, `high` es el mejor balance.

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
    ├── other_no_guitar.wav
    ├── no_guitar.wav
    └── cancion - NO GUITAR.wav
```

WAV float32 por defecto: no agrega cuantizacion a la salida de los modelos.
La fuente de 16-bit sigue siendo el techo real de calidad.

## Benchmark

`--benchmark` corre A (`htdemucs_6s`), B (SCNet + guitarra en `other`), C
(SCNet + guitarra en `mix`) y D (`htdemucs_ft` + guitarra en `other`), y escribe
`outputs/_bench_<tema>/report.md` con tiempos, picos, consistencia de
reconstruccion y una segunda pasada de guitarra para medir residuo.

Resultado medido sobre Sybreed - Bioactive en `docs/bench-sybreed.md`: gano B
(guitarra sobre `other`), con ~40 dB menos de guitarra residual que
`htdemucs_6s`.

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
