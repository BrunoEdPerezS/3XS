## 1. Entorno y dependencias

- [x] 1.1 Instalar `torch==2.10.0+cu128` y `torchaudio==2.10.0+cu128` en el env `stemSEP` y verificar `torch.cuda.is_available()`
- [x] 1.2 Instalar `msst[mel_band_roformer]` y correr smoke test de `msst.Separator`
- [x] 1.3 Verificar que el camino Demucs sigue funcionando tras instalar `msst`
- [x] 1.4 Actualizar `requirements.txt` (torch/torchaudio, lameenc, julius) y agregar `requirements-gpu.txt`

## 2. Catálogo y descarga de modelos

- [x] 2.1 Crear `models.py` con el catálogo de SCNet XL IHF y MelBand guitar (nombre, `model_type`, config, ckpt, URL, SHA256)
- [x] 2.2 Implementar descarga atómica a `models/` con verificación SHA256 y mensajes de error
- [x] 2.3 Implementar cache: no re-descargar si el hash coincide
- [x] 2.4 Implementar copia local del YAML con `batch_size: 1` para reintento por OOM

## 3. Pipeline de separación

- [x] 3.1 Implementar `separate_msst()` con `msst.Separator` para la etapa 1 (SCNet XL IHF)
- [x] 3.2 Implementar la etapa 2 de guitarra sobre `other` o `mix` (`--guitar-input`)
- [x] 3.3 Implementar `compose_no_guitar()` en float32 con largo/canales exactos y escalado por picos a −0.1 dBFS
- [x] 3.4 Implementar perfiles `--quality fast|high|max` (shifts/TTA) y su pasaje a `msst`
- [x] 3.5 Mantener `--engine demucs` y agregar fallback con error accionable si `msst` no está
- [x] 3.6 Escribir WAV con `--pcm float|pcm24|pcm16` (default float) y sin resample a 44.1 kHz

## 4. CLI y salidas

- [x] 4.1 Agregar flags `--engine`, `--quality`, `--pcm`, `--guitar-input`, `--stage1`, `--guitar-model`, `--benchmark`
- [x] 4.2 Generar directorio por tema con `original/`, stems, `other_no_guitar.wav` y `... - NO GUITAR.wav`
- [x] 4.3 Mantener compatibilidad con `no_guitar.wav` y con `--extract guitar`
- [x] 4.4 Informar etapa, modelo, duración, tiempos y rutas finales; errores con exit code ≠ 0
- [x] 4.5 Actualizar `config.json` con defaults de motor, modelos, calidad y PCM

## 5. Benchmark A/B

- [x] 5.1 Implementar `--benchmark` con variantes A (`htdemucs_6s`), B (SCNet + guitarra en `other`), C (SCNet + guitarra en `mix`), D (`htdemucs_ft` + guitarra en `other`)
- [x] 5.2 Calcular métricas: consistencia `mix − Σstems`, picos/RMS, energía residual 100–2k Hz, tiempo y VRAM
- [x] 5.3 Escribir variantes en `outputs/_bench_sybreed_bioactive/` y `report.md`
- [x] 5.4 Correr el benchmark sobre `resources/Sybreed - Bioactive.wav` y elegir el default de `--guitar-input` (A/B/C completas en `max`; D interrumpida por tiempo. Ganó B: residuo -79 dB vs -38.6 dB de A. Luego la sección 8 corrigió el bleed y reemplazó ese default)

## 6. Tests

- [x] 6.1 Tests de `compose_no_guitar()`: suma, largo/canales, escalado de picos
- [x] 6.2 Tests de catálogo/resolución de modelos y verificación de hash (mock de descarga)
- [x] 6.3 Tests de parseo de flags nuevos y de defaults de `config.json`
- [x] 6.4 Test de integración con clip corto de Sybreed (skip si no hay GPU/modelos) — validado manualmente con clips de 10 s y 30 s
- [x] 6.5 Correr `python -m unittest` completo en verde

## 7. Docs y repo

- [x] 7.1 Actualizar `README.md` con modelos, perfiles de calidad, VRAM/tiempo/disco y nota legal de pesos
- [x] 7.2 Agregar `.gitignore` para `models/`, `outputs/`, `__pycache__/`, `.venv/`
- [x] 7.3 Inicializar git, commitear spec + implementación y verificar el árbol limpio
- [x] 7.4 Ejecutar `openspec validate guitar-removal-pipeline --strict` y archivar/actualizar el estado de tasks

## 8. Correccion de bleed (post-escucha)

- [x] 8.1 Diagnosticar: descartar costuras de chunk y pumping global; identificar suma de stems y mascara en ataques como causas
- [x] 8.2 Generar pack A/B de 11 variantes en 3 tramos (55-75, 165-185, 335-355) niveladas al RMS del mix
- [x] 8.3 Implementar `--compose {sum,subtract,ensemble}`, `--no-tta`/`--tta`, `--cascade`, `--cascade-gain`, `--cascade-band`
- [x] 8.4 Elegir por oido `noTTA_casc`: guitarra sobre mix, shifts=2 sin TTA, 1 cascada gain 0.5
- [x] 8.5 Correr el tema completo y regenerar `outputs/Sybreed - Bioactive/` (residuo full -58.0 dB)
- [x] 8.6 Actualizar `config.json`, `README.md` y `docs/bench-sybreed.md` con el default elegido
