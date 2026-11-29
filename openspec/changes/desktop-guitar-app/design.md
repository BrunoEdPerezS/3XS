## Context

El motor (`stemsep.py` + `models.py`) ya produce `NO GUITAR` con calidad medida
(-58 dB de residuo full-track en Sybreed). Falta UX. Restricciones: Windows,
GPU RTX 4060 8 GB, Python 3.10, torch 2.10 cu128, msst 0.1.0. La etapa 1
(SCNet) domina el tiempo y no participa del `NO GUITAR` cuando
`guitar_input=mix` y `compose=subtract`.

## Goals / Non-Goals

**Goals:**
- App de escritorio que siempre entregue `full`, `noguitar` y `guitar`.
- Modo Guitarra rápido (~90-110 s) sin perder calidad.
- Modo Full con todos los stems + guitarra.
- Elegir entrada (drag & drop o explorador) y destino (texto o explorador).
- Parámetros ajustables con presets y avanzado.
- Progreso, ETA, cancelación entre etapas, cola de un job.
- Empaquetado onedir + instalador Inno Setup.

**Non-Goals:**
- Reescribir la inferencia en Rust/ONNX.
- Multiusuario, servidor remoto o acceso desde otra máquina.
- Edición de audio o mezcla en la app.
- Formatos fuera de WAV/MP3.
- Entrenamiento de modelos.

## Decisions

| Decisión | Elegida | Alternativa | Razón |
|---|---|---|---|
| Motor | Python + msst/Demucs | Rust + ONNX | GPU-bound; reescribir no acelera y pierde el ecosistema |
| Modo rápido | `skip_stage1` cuando `mode=guitar`, `compose=subtract`, `input=mix` | Siempre stage 1 | Ahorra 79% del tiempo sin cambiar el audio |
| UI | HTML/CSS/JS sin framework | React/Vite | Menos peso, offline, rápido de empaquetar |
| Shell | pywebview (Edge WebView2) | Tauri/Electron | Elegido por el usuario; nativo y liviano |
| Backend | FastAPI + uvicorn local 127.0.0.1 | Flask | SSE y tipado simple |
| Comunicación de progreso | Hook sobre `tqdm` de `msst.utils.model_utils` + SSE | Parsear stderr | Da % y ETA reales por chunk |
| Cola | 1 worker GPU, resto en espera | Paralelo | 8 GB y modelos serializados; evita OOM |
| Nombres | `<base>_<sufijo>` plano en el destino | Subcarpeta por tema | Pedido del usuario; menos profundidad de path |
| Rutas largas | sanitize + truncado con hash + manifiesto `longPathAware` | Solo confiar en MAX_PATH | Windows falla >260 sin prefijo |
| Datos | `%LOCALAPPDATA%\stemSEP` | Junto al .exe | Carpeta del programa puede ser read-only |
| Packaging | PyInstaller onedir + Inno Setup | onefile | Arranque y DLLs de torch |
| Fallback packaging | `conda-pack` + launcher | - | PyInstaller + torch/numba es frágil |

## Risks / Trade-offs

- [PyInstaller falla con torch/numba] → PoC de packaging como Fase 1; fallback
  conda-pack con la misma UI.
- [Binario 4-6 GB y arranque lento] → onedir, splash y modelos fuera.
- [Drag & drop web no expone path en WebView2] → el drop sube el archivo por
  localhost; el botón “Buscar” usa diálogo nativo sin copia.
- [Cancelación no aborta un pase] → se cancela entre etapas/cascadas.
- [Rutas largas] → truncado con hash y prefijo `\\?\` en el backend.
- [Primer arranque sin modelos] → descarga con progreso en la UI y reintento.

## Migration Plan

1. Agregar `skip_stage1`, overrides y nombres planos manteniendo el CLI.
2. Construir API/jobs, UI y shell.
3. Validar modo Guitarra y Full con un clip y un tema completo.
4. Empaquetar onedir, instalar y probar en limpio.
5. Rollback: el CLI y los tests existentes siguen funcionando.

## Open Questions

- Ninguna bloqueante. El default de salida es la última carpeta usada, con
  fallback a `Documents`.
