# stemSEP

Wrapper CLI para separar stems de audio usando Demucs.

Soporta **WAV** (recomendado) y **MP3**. Extrae vocals, drums, bass, other,
y opcionalmente piano y guitarra.

## Requisitos

- Python 3.10+
- `ffmpeg` en el PATH (solo para archivos **MP3** de entrada)

  ```bash
  conda install -c conda-forge ffmpeg
  ```

  > WAV funciona sin ffmpeg. Si trabajás con WAV, no necesitas instalarlo.

## Instalación

```bash
conda activate stemSEP
pip install -r requirements.txt
```

## Uso

```bash
conda activate stemSEP

# 4 stems: vocals, drums, bass, other
python stemsep.py The Ocean - Firmament.wav

# 6 stems: + piano, guitar
python stemsep.py cancion.wav --guitar

# Directorio personalizado
python stemsep.py cancion.wav -o ./mis-stems

# Exportar como MP3
python stemsep.py cancion.wav --mp3

# Usar GPU
python stemsep.py cancion.wav --device cuda

# Reducir VRAM
python stemsep.py cancion.wav --segment 10

# Solo guitarra + todo lo demás (requiere --guitar)
python stemsep.py cancion.wav --guitar --extract guitar

# Ídem pero conservando los 6 stems individuales
python stemsep.py cancion.wav --guitar --extract guitar --all
```

## Flags

| Flag | Default | Descripción |
|---|---|---|
| `input` | — | Archivo `.wav` o `.mp3` |
| `-o, --output` | `./outputs` | Directorio de salida |
| `--guitar` | off | Modelo `htdemucs_6s` (6 stems) |
| `--extract STEM` | off | Extrae solo STEM + no_STEM (ej: `--extract guitar`) |
| `--all` | off | Con `--extract`: guarda también los stems individuales |
| `--mp3` | off | Exporta stems como MP3 |
| `--device` | `cpu` | `cpu` o `cuda` |
| `--segment` | auto | Segmento en segundos |

## Output

```
outputs/
└── cancion/
    ├── original/
    │   └── cancion.wav       ← copia del archivo original
    ├── vocals.wav
    ├── drums.wav
    ├── bass.wav
    ├── other.wav
    ├── piano.wav             (--guitar)
    └── guitar.wav            (--guitar)
```

## Tests

```bash
conda activate stemSEP
python -m unittest tests/test_stemsep.py -v
```
