## 1. Entorno y dependencias

- [ ] 1.1 Instalar `torch==2.10.0+cu128` y `torchaudio==2.10.0+cu128` en el env `stemSEP` y verificar `torch.cuda.is_available()`
- [ ] 1.2 Instalar `msst[mel_band_roformer]` y correr smoke test de `msst.Separator`
- [ ] 1.3 Verificar que el camino Demucs sigue funcionando tras instalar `msst`
- [ ] 1.4 Actualizar `requirements.txt` (torch/torchaudio, lameenc, julius) y agregar `requirements-gpu.txt`

## 2. Catálogo y descarga de modelos

- [ ] 2.1 Crear `models.py` con el catálogo de SCNet XL IHF y MelBand guitar (nombre, `model_type`, config, ckpt, URL, SHA256)
- [ ] 2.2 Implementar descarga atómica a `models/` con verificación SHA256 y mensajes de error
- [ ] 2.3 Implementar cache: no re-descargar si el hash coincide
- [ ] 2.4 Implementar copia local del YAML con `batch_size: 1` para reintento por OOM

## 3. Pipeline de separación

- [ ] 3.1 Implementar `separate_msst()` con `msst.Separator` para la etapa 1 (SCNet XL IHF)
- [ ] 3.2 Implementar la etapa 2 de guitarra sobre `other` o `mix` (`--guitar-input`)
- [ ] 3.3 Implementar `compose_no_guitar()` en float32 con largo/canales exactos y escalado por picos a −0.1 dBFS
- [ ] 3.4 Implementar perfiles `--quality fast|high|max` (shifts/TTA) y su pasaje a `msst`
- [ ] 3.5 Mantener `--engine demucs` y agregar fallback con error accionable si `msst` no está
- [ ] 3.6 Escribir WAV con `--pcm float|pcm24|pcm16` (default float) y sin resample a 44.1 kHz

## 4. CLI y salidas

- [ ] 4.1 Agregar flags `--engine`, `--quality`, `--pcm`, `--guitar-input`, `--stage1`, `--guitar-model`, `--benchmark`
- [ ] 4.2 Generar directorio por tema con `original/`, stems, `other_no_guitar.wav` y `... - NO GUITAR.wav`
- [ ] 4.3 Mantener compatibilidad con `no_guitar.wav` y con `--extract guitar`
- [ ] 4.4 Informar etapa, modelo, duración, tiempos y rutas finales; errores con exit code ≠ 0
- [ ] 4.5 Actualizar `config.json` con defaults de motor, modelos, calidad y PCM

## 5. Benchmark A/B

- [ ] 5.1 Implementar `--benchmark` con variantes A (`htdemucs_6s`), B (SCNet + guitarra en `other`), C (SCNet + guitarra en `mix`), D (`htdemucs_ft` + guitarra en `other`)
- [ ] 5.2 Calcular métricas: consistencia `mix − Σstems`, picos/RMS, energía residual 100–2k Hz, tiempo y VRAM
- [ ] 5.3 Escribir variantes en `outputs/_bench_sybreed/` y `report.md`
- [ ] 5.4 Correr el benchmark sobre `resources/Sybreed - Bioactive.wav` y elegir el default de `--guitar-input`

## 6. Tests

- [ ] 6.1 Tests de `compose_no_guitar()`: suma, largo/canales, escalado de picos
- [ ] 6.2 Tests de catálogo/resolución de modelos y verificación de hash (mock de descarga)
- [ ] 6.3 Tests de parseo de flags nuevos y de defaults de `config.json`
- [ ] 6.4 Test de integración con clip corto de Sybreed (skip si no hay GPU/modelos)
- [ ] 6.5 Correr `python -m unittest` completo en verde

## 7. Docs y repo

- [ ] 7.1 Actualizar `README.md` con modelos, perfiles de calidad, VRAM/tiempo/disco y nota legal de pesos
- [ ] 7.2 Agregar `.gitignore` para `models/`, `outputs/`, `__pycache__/`, `.venv/`
- [ ] 7.3 Inicializar git, commitear spec + implementación y verificar el árbol limpio
- [ ] 7.4 Ejecutar `openspec validate guitar-removal-pipeline --strict` y archivar/actualizar el estado de tasks
