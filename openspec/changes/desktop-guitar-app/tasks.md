## 1. Setup y PoC

- [x] 1.1 Agregar `requirements-app.txt` (fastapi, uvicorn, pywebview, pyinstaller) e instalar
- [x] 1.2 PoC: script mínimo que cargue msst en CUDA y separe 10 s (validado con clip real)
- [x] 1.3 PoC: empaquetar ese script con PyInstaller onedir y ejecutarlo (build real de 4.46 GB)
- [x] 1.4 Verificar MP3 de entrada con libsndfile (sin ffmpeg): libsndfile 1.2.2 OK

## 2. Motor: modo guitarra y full

- [x] 2.1 Agregar `skip_stage1` a `separate_msst` para `mode=guitar` (mix + subtract)
- [x] 2.2 Asegurar salidas `_full` (copia), `_guitar`, `_noguitar` y stems en Full
- [x] 2.3 Generalizar overrides de config: `num_overlap`, `batch_size`, `shifts` de stage1
- [x] 2.4 Agregar `stage1_shifts` separado de la calidad de guitarra
- [x] 2.5 Cancelación cooperativa entre etapas y cascadas

## 3. Nombres y rutas

- [x] 3.1 Crear `naming.py` con sanitize de caracteres inválidos/reservados
- [x] 3.2 Truncado con hash para paths > 240 caracteres
- [x] 3.3 Auto-incremento ante colisiones
- [x] 3.4 Soporte de prefijo `\\?\` para escritura/lectura (helper `paths.long_path`)
- [x] 3.5 Tests unitarios de naming (6 tests)

## 4. Progreso

- [x] 4.1 Crear `progress.py` con estado global (stage, pct, eta, elapsed)
- [x] 4.2 Hook sobre `tqdm` de `msst.utils.model_utils` (passes + chunks)
- [x] 4.3 Integrar el estado en el motor y en la cascada
- [x] 4.4 Tests del cálculo de porcentaje/ETA

## 5. API y jobs

- [x] 5.1 Crear `paths.py` (app data, models, outputs, state) para dev y frozen
- [x] 5.2 Crear `jobs.py` con cola de 1 worker, estados y cancelación
- [x] 5.3 Crear `app_engine.py` (job -> motor -> archivos planos)
- [x] 5.4 Crear `server.py` (FastAPI): config, jobs, SSE, file Range, zip, open-folder, token
- [x] 5.5 Upload fallback para navegador y diálogos nativos para pywebview
- [x] 5.6 Tests de API (health/config/probe/job invalido/traversal)

## 6. UI

- [x] 6.1 `web/index.html` con layout, dropzone, destino, toggle y presets
- [x] 6.2 `web/styles.css` responsive, dark, sin CDN
- [x] 6.3 `web/app.js`: drag&drop/upload, diálogos, avanzado, estimación de tiempo
- [x] 6.4 SSE de progreso, log, cancelar, players y descargas
- [x] 6.5 Manejo de errores y reintento sin perder selección

## 7. Shell de escritorio

- [x] 7.1 `desktop.py` con pywebview, puerto libre y token
- [x] 7.2 API JS para buscar archivo/carpeta y abrir carpeta
- [x] 7.3 Cierre limpio del servidor al cerrar la ventana
- [x] 7.4 Estimar tiempo y mostrar presets en `/api/config`

## 8. Empaquetado

- [x] 8.1 `stemsep.spec` (onedir, datas web, hidden imports msst/torch/webview/uvicorn)
- [x] 8.2 Manifiesto `longPathAware` e icono (manifest incluido; icono pendiente opcional)
- [x] 8.3 `build.ps1` (PyInstaller + zip)
- [x] 8.4 `installer.iss` (per-user, WebView2, accesos directos, desinstalador). No se pudo compilar: Inno Setup 6 no está instalado en esta máquina
- [x] 8.5 Fallback `conda-pack` documentado en README
- [x] 8.6 Build real (4.46 GB) y prueba de arranque en limpio: headless + job real + GUI.

## 9. Validación, docs y repo

- [x] 9.1 Smoke de 10 s en modo Guitarra y modo Full vía API
- [x] 9.2 Tema completo en modo Guitarra: 91.3 s, residuo -58.0 dB (idéntico al CLI)
- [x] 9.3 Actualizar README con app, build e instalación
- [x] 9.4 Correr `python -m unittest` (41 tests) y `openspec validate --strict`
- [x] 9.5 Commit del spec y de la implementación; push
