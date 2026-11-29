## Why

stemSEP es un wrapper delgado sobre Demucs para separar stems de audio (vocals, drums, bass, other, piano, guitar) desde archivos WAV o MP3 vía CLI. Resuelve la necesidad de tener una interfaz simple, portable y sin fricción para extraer stems musicales sin recordar flags complejos de Demucs ni escribir scripts ad-hoc.

## What Changes

- Crear `stemsep.py`: CLI wrapper que usa `demucs.api.Separator` directamente
- Soporte para modelos `htdemucs` (4 stems) y `htdemucs_6s` (6 stems, con guitarra y piano)
- Export a WAV (default) o MP3 según flag
- Validación de entrada (formato, existencia)
- Directorio de salida configurable
- Configurable via `config.json` para defaults (modelo, device, output dir)

## Capabilities

### New Capabilities
- `cli-interface`: Interfaz de línea de comandos para separación de stems
- `audio-processing`: Lógica de separación de audio usando Demucs API

### Modified Capabilities

<!-- Ninguna, es proyecto nuevo -->

## Impact

- Agrega `demucs[mp3]` como dependencia Python
- Agrega `stemsep.py` como entry point CLI
- Usa `config.json` existente para defaults
- Crea `output/` para resultados
