## Why

`htdemucs_6s` es el eslabón débil para separar guitarra (Demucs lo describe como
"so-so" y el SDR del stem `other` cae a 2.63), y el entorno corre en CPU con una
GPU disponible sin usar. Para hacer covers de metal hace falta una pista sin
guitarra conservando voces, con la mejor calidad posible y reproducible en local.

## What Changes

- Nuevo motor de separación `msst` (Music-Source-Separation-Training) además del
  motor `demucs` existente, con `--engine {demucs,msst}`.
- Pipeline de guitarra en dos etapas: 4 stems con **SCNet XL IHF** y luego modelo
  dedicado de guitarra **MelBand RoFormer** sobre el bus `other` (o `mix`).
- Reconstrucción configurable (`sum`, `subtract`, `ensemble`) con default
  `mix - guitar`, largo exacto, control de picos y una cascada opcional para
  bajar el bleed residual.
- Catálogo de modelos con descarga automática, verificación SHA256 y cache local en
  `models/`.
- Salida WAV en **float32** por defecto (`--pcm float|pcm24|pcm16`), sin MP3 en el
  camino de calidad.
- Perfiles de calidad `--quality {fast,high,max}` que mapean a shifts/TTA/overlap.
- Comando de benchmark A/B (`--benchmark`) para comparar variantes sobre un tema y
  emitir un reporte con métricas objetivas y tiempos.
- **BREAKING**: `--extract guitar` ya no usa `htdemucs_6s` por defecto; usa el
  pipeline de dos etapas. El comportamiento anterior queda en `--engine demucs`.

## Capabilities

### New Capabilities

- `guitar-removal`: separación dedicada de guitarra en dos etapas y reconstrucción
  de la mezcla sin guitarra conservando voces.
- `model-management`: catálogo de modelos, descarga con checksum, resolución de
  motor y cache local.
- `cli-interface`: flags de motor, calidad, formato de salida, benchmark y nombres
  de archivos generados.

### Modified Capabilities

<!-- No hay specs principales sincronizadas en openspec/specs/; todas las
     capacidades de este cambio se declaran como nuevas. -->

## Impact

- `stemsep.py`: refactor del camino de separación y de la composición de stems.
- Nuevo `models.py`: catálogo, descarga y verificación de pesos.
- `config.json`, `requirements.txt`, nuevo `requirements-gpu.txt`.
- Directorio `models/` (cache, fuera de git) y `outputs/` (resultados, fuera de git).
- Dependencias nuevas: `msst[mel_band_roformer]`, `torch`/`torchaudio` CUDA 12.8.
- Uso de GPU: RTX 4060 8 GB (CUDA 12.8 verificado).
