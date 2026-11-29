## Why

El CLI actual funciona pero no es usable para armar covers sin recordar flags, y
el modo guitarra gasta el 79% del tiempo en una etapa 1 (SCNet) que no participa
del resultado `NO GUITAR`. Hace falta una app de escritorio simple, responsiva,
que permita arrastrar/elegir un archivo, elegir destino, procesar en modo
Guitarra (rápido) o Full, y tunear parámetros, empaquetada como ejecutable.

## What Changes

- App de escritorio Windows con **pywebview** + backend **FastAPI** + UI web
  responsive, empaquetada con **PyInstaller onedir** e instalador **Inno Setup**.
- Modo **Guitarra**: saltea stage 1; salidas `<base>_full`, `<base>_guitar`,
  `<base>_noguitar` (~90-110 s, audio idéntico al pipeline elegido).
- Modo **Full**: corre stage 1 + guitarra; salidas además `_vocals`, `_drums`,
  `_bass`, `_other` (~7 min, con tuning de stage1).
- Selección de entrada por drag & drop o explorador nativo; destino por texto o
  explorador; nombres con sufijos, sanitizados y truncados para rutas largas.
- Presets (Rápido / Calidad / Máxima / Ensemble) y panel avanzado con
  shifts, TTA, `guitar-input`, `compose`, cascada/ganancia/banda, `pcm` y
  parámetros de stage1.
- Progreso real por etapa y ETA vía SSE, log, cancelación entre etapas.
- Cola de un job GPU con estado y posición.
- Empaquetado: modelos descargados a `%LOCALAPPDATA%\stemSEP\models` con barra,
  salidas del usuario fuera del binario, WebView2.

## Capabilities

### New Capabilities

- `desktop-ui`: interfaz de escritorio (selección de archivo/destino, modos,
  presets, avanzado, progreso, players y descargas).
- `job-api`: API local de jobs, SSE, archivos, cancelación y cola GPU.
- `fast-guitar-mode`: ejecución sin stage 1, nombres/sanitización de salidas y
  overrides de inferencia.
- `desktop-packaging`: build PyInstaller onedir, instalador Inno Setup, rutas de
  datos de usuario y descarga de modelos.

### Modified Capabilities

- `guitar-removal`: el pipeline existente pasa a usarse desde la app y suma el
  modo sin stage 1 con salidas planas por sufijo.

## Impact

- Nuevos: `naming.py`, `progress.py`, `jobs.py`, `app_engine.py`, `server.py`,
  `desktop.py`, `web/`, `stemsep.spec`, `installer.iss`, `build.ps1`.
- Cambios en `stemsep.py` (skip stage 1, overrides, progreso, salidas planas).
- `config.json`/`requirements-app.txt`; tests nuevos.
- No se reescribe el motor a Rust: la GPU manda y Rust no acelera la inferencia.
