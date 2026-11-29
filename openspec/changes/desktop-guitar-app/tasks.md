## 1. Setup y PoC

- [ ] 1.1 Agregar `requirements-app.txt` (fastapi, uvicorn, pywebview, pyinstaller) e instalar
- [ ] 1.2 PoC: script mínimo que cargue msst en CUDA y separe 10 s
- [ ] 1.3 PoC: empaquetar ese script con PyInstaller onedir y ejecutarlo
- [ ] 1.4 Verificar MP3 de entrada con libsndfile (sin ffmpeg)

## 2. Motor: modo guitarra y full

- [ ] 2.1 Agregar `skip_stage1` a `separate_msst` para `mode=guitar` (mix + subtract)
- [ ] 2.2 Asegurar salidas `_full` (copia), `_guitar`, `_noguitar` y stems en Full
- [ ] 2.3 Generalizar overrides de config: `num_overlap`, `batch_size`, `shifts` de stage1
- [ ] 2.4 Agregar `stage1_shifts` separado de la calidad de guitarra
- [ ] 2.5 Cancelación cooperativa entre etapas y cascadas

## 3. Nombres y rutas

- [ ] 3.1 Crear `naming.py` con sanitize de caracteres inválidos/reservados
- [ ] 3.2 Truncado con hash para paths > 240 caracteres
- [ ] 3.3 Auto-incremento ante colisiones
- [ ] 3.4 Soporte de prefijo `\\?\` para escritura/lectura
- [ ] 3.5 Tests unitarios de naming

## 4. Progreso

- [ ] 4.1 Crear `progress.py` con estado global (stage, pct, eta, elapsed)
- [ ] 4.2 Hook sobre `tqdm` de `msst.utils.model_utils` (passes + chunks)
- [ ] 4.3 Integrar el estado en el motor y en la cascada
- [ ] 4.4 Tests del cálculo de porcentaje/ETA

## 5. API y jobs

- [ ] 5.1 Crear `paths.py` (app data, models, outputs, state) para dev y frozen
- [ ] 5.2 Crear `jobs.py` con cola de 1 worker, estados y cancelación
- [ ] 5.3 Crear `app_engine.py` (job -> motor -> archivos planos)
- [ ] 5.4 Crear `server.py` (FastAPI): config, jobs, SSE, file Range, zip, open-folder, token
- [ ] 5.5 Upload fallback para navegador y diálogos nativos para pywebview
- [ ] 5.6 Tests de API (health/config/job fake)

## 6. UI

- [ ] 6.1 `web/index.html` con layout, dropzone, destino, toggle y presets
- [ ] 6.2 `web/styles.css` responsive, dark, sin CDN
- [ ] 6.3 `web/app.js`: drag&drop/upload, diálogos, avanzado, estimación de tiempo
- [ ] 6.4 SSE de progreso, log, cancelar, players y descargas
- [ ] 6.5 Manejo de errores y reintento sin perder selección

## 7. Shell de escritorio

- [ ] 7.1 `desktop.py` con pywebview, puerto libre y token
- [ ] 7.2 API JS para buscar archivo/carpeta y abrir carpeta
- [ ] 7.3 Cierre limpio del servidor al cerrar la ventana
- [ ] 7.4 Estimar tiempo y mostrar presets en `/api/config`

## 8. Empaquetado

- [ ] 8.1 `stemsep.spec` (onedir, datas web, collect msst/torch/librosa/numba)
- [ ] 8.2 Manifiesto `longPathAware` e icono
- [ ] 8.3 `build.ps1` (PyInstaller + zip)
- [ ] 8.4 `installer.iss` (per-user, WebView2, accesos directos, desinstalador)
- [ ] 8.5 Fallback `conda-pack` documentado
- [ ] 8.6 Build real y prueba de arranque en limpio

## 9. Validación, docs y repo

- [ ] 9.1 Smoke de 10 s en modo Guitarra y modo Full vía API
- [ ] 9.2 Tema completo en modo Guitarra y comparación de residuo (-58 dB)
- [ ] 9.3 Actualizar README con app, build e instalación
- [ ] 9.4 Correr `python -m unittest` y `openspec validate --strict`
- [ ] 9.5 Commit del spec y de la implementación; push
