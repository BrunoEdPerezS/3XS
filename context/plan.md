# Plan stemSEP

## Resumen

Wrapper CLI delgado sobre Demucs para separar stems de audio (WAV/MP3)
usando su API Python (`demucs.api.Separator`).

## Stack

- **Lenguaje:** Python 3.10+
- **Motor:** Demucs (`demucs[mp3]`)
- **CLI:** `argparse` (sin dependencias extra)
- **Tests:** `unittest`

## CLI

```
python stemsep.py <input> [-o OUTPUT] [--guitar] [--mp3] [--device cpu/cuda] [--segment SEG]
```

| Flag | Default | Descripción |
|---|---|---|
| `input` | — | Archivo `.wav` o `.mp3` |
| `-o, --output` | `./output` | Directorio de salida |
| `--guitar` | off | Usa `htdemucs_6s` (6 stems: + piano, guitar) |
| `--mp3` | off | Exporta stems como MP3 |
| `--device` | `cpu` | `cuda` si hay GPU |
| `--segment` | auto | Tamaño de segmento en segundos |

## Modelos

| Flag | Modelo | Stems |
|---|---|---|
| (default) | `htdemucs` | vocals, drums, bass, other |
| `--guitar` | `htdemucs_6s` | vocals, drums, bass, other, piano, guitar |

## Output

```
./output/<filename>/
├── vocals.wav (.mp3)
├── drums.wav
├── bass.wav
├── other.wav
├── piano.wav      (solo --guitar)
└── guitar.wav     (solo --guitar)
```

## Archivos

| Archivo | Propósito |
|---|---|
| `stemsep.py` | Entry point CLI |
| `requirements.txt` | `demucs[mp3]` |
| `config.json` | Defaults (output, model, device, segment) |
| `tests/test_stemsep.py` | Tests de parseo y validación |
| `README.md` | Docs de uso |

## Implementación

1. Setup: `requirements.txt`, `config.json`
2. CLI parser con `argparse` + validación de entrada
3. Cargar defaults de `config.json` (CLI sobreescribe)
4. Inicializar `Separator` con modelo y device
5. `separate_audio_file()` + `save_audio()` por cada stem
6. Feedback y summary al usuario
7. Tests

## OpenSpec

La propuesta está documentada como cambio OpenSpec:

```
openspec/changes/stemsep-cli-wrapper/
├── proposal.md    → qué y por qué
├── design.md      → decisiones técnicas
├── specs/
│   ├── cli-interface/spec.md
│   └── audio-processing/spec.md
└── tasks.md       → checklist de implementación
```
