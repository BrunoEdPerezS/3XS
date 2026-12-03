# 3XS — Simple Stem Separator

3XS es una aplicación local para separar una canción en stems (pistas
individuales) y, en particular, para generar una versión **sin guitarra**
conservando las voces, la batería y el bajo. Está pensada para preparar backing
tracks para covers.

El sistema funciona sin subir audio a internet: el motor de separación, la
interfaz y los archivos resultantes quedan en la computadora del usuario.

Incluye dos formas de uso:

- Una **aplicación de escritorio** con interfaz web local (pywebview + FastAPI).
- Una **interfaz de línea de comandos** (`stemsep.py`) para automatizar tareas.

> Nota: el entorno de Conda y el directorio interno de datos se siguen llamando
> `stemSEP` por compatibilidad histórica. El nombre visible del producto es 3XS.

## Índice

1. [Qué hace](#1-qué-hace)
2. [Cómo funciona](#2-cómo-funciona)
3. [Modelos](#3-modelos)
4. [Requisitos](#4-requisitos)
5. [Instalación](#5-instalación)
6. [Uso de la aplicación de escritorio](#6-uso-de-la-aplicación-de-escritorio)
7. [Uso por línea de comandos](#7-uso-por-línea-de-comandos)
8. [Salidas y nombres de archivo](#8-salidas-y-nombres-de-archivo)
9. [Rendimiento](#9-rendimiento)
10. [Estructura del proyecto](#10-estructura-del-proyecto)
11. [API local](#11-api-local)
12. [Pruebas](#12-pruebas)
13. [Build y distribución](#13-build-y-distribución)
14. [Limitaciones y avisos](#14-limitaciones-y-avisos)
15. [Problemas comunes](#15-problemas-comunes)
16. [Créditos](#16-créditos)
17. [Licencia](#17-licencia)

---

## 1. Qué hace

Dado un archivo de audio (WAV o MP3), 3XS puede:

- Separar la canción en cuatro stems: `vocals`, `drums`, `bass` y `other`.
- Extraer la guitarra por separado.
- Construir una mezcla **`NO GUITAR`** (sin guitarra) que conserva el resto.
- Generar todos los stems en modo `Full`.

Los formatos de salida son WAV. Por defecto se usa `float32`, que no agrega
cuantización a la salida de los modelos. También se puede exportar en PCM de
24 o 16 bits.

## 2. Cómo funciona

El motor principal tiene dos etapas:

```text
audio original
      │
      ├─ Etapa 1: SCNet XL IHF
      │     └─ vocals · drums · bass · other
      │
      └─ Etapa 2: MelBand RoFormer (guitarra)
            └─ guitar · other_sin_guitarra
                  │
                  └─ NO GUITAR = mezcla original - guitar
```

### 2.1 Modos de trabajo

| Modo | Qué ejecuta | Salidas |
|---|---|---|
| **Guitarra** | Solo la etapa 2, sobre la mezcla completa | `_full`, `_guitar`, `_noguitar` |
| **Full** | Etapa 1 + etapa 2 | Todo lo anterior + `_vocals`, `_drums`, `_bass`, `_other` |

En el modo **Guitarra** no se ejecuta la etapa 1 porque la mezcla sin guitarra se
puede obtener directamente como `mix - guitar`. Eso reduce el tiempo de proceso
de forma significativa.

### 2.2 Reconstrucción de la mezcla sin guitarra

El sistema admite tres formas de reconstruir la salida:

| Opción | Fórmula | Uso |
|---|---|---|
| `subtract` (por defecto) | `mix - guitar` | Conserva mejor los transitorios |
| `sum` | `vocals + drums + bass + other_residual` | Usa los stems de la etapa 1 |
| `ensemble` | promedio de la guitarra extraída de `mix` y de `other`, y luego `mix - guitar` | Reduce diferencias entre dos estimaciones |

### 2.3 Cascada de residuo

Después de obtener el `NO GUITAR`, el sistema puede ejecutar el modelo de
guitarra otra vez sobre esa mezcla y restar una parte de lo detectado:

```text
NO GUITAR final = NO GUITAR - ganancia * guitarra_detectada
```

La ganancia por defecto es `0.5`. Una cascada suave reduce restos de guitarra
sin afectar demasiado el resto de los instrumentos. El valor se puede ajustar o
desactivar.

### 2.4 TTA

El TTA (test-time augmentation) promedia varias inferencias con pequeñas
variaciones. Puede mejorar algunos casos, pero en guitarras distorsionadas
tiende a suavizar los ataques y empeorar el bleed. Por eso está desactivado por
defecto.

### 2.5 Perfiles de calidad

| Perfil | Shifts | TTA | Velocidad relativa |
|---|---|---|---|
| `fast` | 1 | No | La más rápida |
| `high` | 2 | No | Equilibrada (recomendada) |
| `max` | 4 | No | La más lenta |

El perfil `max` no activa TTA por sí solo; se puede forzar con `--tta` en CLI o
con la opción correspondiente en la interfaz.

## 3. Modelos

Los pesos no se guardan en el repositorio. Se descargan la primera vez que se
usan y se verifican con SHA256.

| Clave | Arquitectura | Función | Tamaño |
|---|---|---|---|
| `scnet_xl_ihf` | SCNet XL IHF | 4 stems (`vocals`, `drums`, `bass`, `other`) | 204 MB |
| `melband_guitar` | MelBand RoFormer | `guitar` / `other` | 43 MB |
| `htdemucs_ft` | Demucs v4 fine-tuned | Fallback de 4 stems | ~320 MB |
| `htdemucs_6s` | Demucs v4 | Baseline con guitarra y piano | ~320 MB |

El modelo de guitarra devuelve únicamente el stem `guitar`. El residual se
calcula como `bus - guitar`, donde `bus` es la mezcla completa o el stem
`other`, según la configuración.

Repositorio local de modelos:

```text
%LOCALAPPDATA%\stemSEP\models
```

## 4. Requisitos

- Windows 10 u 11.
- Python 3.10 a 3.13.
- GPU NVIDIA recomendada. El proyecto fue probado en una RTX 4060 Laptop con
  8 GB de VRAM y CUDA 12.8.
- Espacio libre: alrededor de 6 GB para el build empaquetado y espacio adicional
  para los WAV de salida.
- No se necesita `ffmpeg` para WAV o MP3. La lectura de MP3 se hace con
  `libsndfile` a través de `soundfile`.

El procesamiento en CPU es posible, pero mucho más lento.

## 5. Instalación

Se recomienda usar un entorno Conda dedicado:

```bash
conda create -n stemSEP python=3.10
conda activate stemSEP
```

### 5.1 Con GPU NVIDIA

Instalar primero PyTorch con CUDA y luego las dependencias del motor:

```bash
pip install -r requirements-gpu.txt
pip install -r requirements.txt
```

`requirements-gpu.txt` fija `torch` y `torchaudio` 2.10.0 con CUDA 12.8. Si la
GPU o el driver requieren otra versión de CUDA, se debe ajustar ese archivo
siguiendo la guía oficial de PyTorch.

### 5.2 Solo CPU

```bash
pip install -r requirements.txt
```

### 5.3 Dependencias de la aplicación de escritorio

```bash
pip install -r requirements-app.txt
```

Incluye FastAPI, Uvicorn, pywebview, python-multipart, httpx y PyInstaller.

Para reproducir exactamente el entorno que produjo el build probado, agregar
`-c requirements.lock` a las instalaciones del motor y la app:

```bash
pip install -r requirements.txt -c requirements.lock
pip install -r requirements-app.txt -c requirements.lock
```

`build.py` ya aplica ese lock por defecto.

### 5.4 Modelos

Se descargan automáticamente en la primera ejecución. También se pueden
descargar manualmente:

```bash
python models.py
python models.py scnet_xl_ihf
python models.py melband_guitar
```

## 6. Uso de la aplicación de escritorio

### 6.1 Iniciar la aplicación

Desde el código:

```bash
conda activate stemSEP
python desktop.py
```

Desde el build empaquetado:

```text
dist\3XS\3XS.exe
```

También se puede distribuir `dist\3XS.zip`: se descomprime en una carpeta y se
ejecuta `3XS.exe`. No se debe separar `3XS.exe` de la carpeta `_internal`.

La aplicación abre una ventana de pywebview que apunta a un servidor local en
`127.0.0.1`. Todo el procesamiento ocurre en la misma máquina.

### 6.2 Pasos en la interfaz

1. Seleccionar el archivo de entrada:
   - Arrastrarlo a la zona de carga, o
   - Usar el botón **Buscar archivo** (diálogo nativo de Windows).
2. Elegir la carpeta de destino:
   - Escribir la ruta, o
   - Usar **Elegir carpeta**.
3. Elegir el modo:
   - **Solo guitarra**: rápido; genera `_full`, `_guitar` y `_noguitar`.
   - **Full separation**: genera también `_vocals`, `_drums`, `_bass` y
     `_other`.
4. Elegir un preset:
   - **Rápido**: para probar.
   - **Calidad**: recomendado.
   - **Máxima**: más lento, para la versión final.
   - **Ensemble**: combina dos estimaciones de guitarra.
5. Ajustar parámetros avanzados si es necesario.
6. Pulsar **Separar**.
7. Al finalizar se pueden reproducir los archivos, abrir la carpeta o descargar
   un ZIP con todos los resultados.

### 6.3 Parámetros avanzados

| Parámetro | Valores | Descripción |
|---|---|---|
| Calidad | `fast`, `high`, `max` | Cantidad de shifts de inferencia |
| Formato WAV | `float`, `pcm24`, `pcm16` | Subtipo de los WAV de salida |
| Guitarra sobre | `mix`, `other` | Bus de entrada para el modelo de guitarra |
| Reconstrucción | `subtract`, `sum`, `ensemble` | Forma de construir `NO GUITAR` |
| Cascadas | 0 a 4 | Pasadas extra del modelo de guitarra |
| Ganancia de cascada | 0 a 1 | Cuánto se resta en cada pasada |
| Banda de cascada | vacío o `80-1500` | Restringe la cascada a una banda |
| Device | `cuda`, `cpu` | Dispositivo de inferencia |
| Sin TTA | sí/no | Desactiva TTA en la guitarra |
| Overlap / batch guitarra | automático | Overrides del YAML del modelo |
| Overlap / batch / shifts stage 1 | automático | Overrides de la etapa 1 (solo modo Full) |

### 6.4 Datos de la aplicación

```text
%LOCALAPPDATA%\stemSEP\
├── models\      pesos descargados
├── logs\        logs de la aplicación
├── uploads\     archivos temporales subidos desde el navegador
├── tmp\         archivos temporales
└── state.json   última carpeta de salida usada
```

El directorio de datos no se elimina al desinstalar la aplicación.

### 6.5 Servidor sin ventana

Para pruebas o integración:

```bash
python desktop.py --headless --port 8765
```

El comando imprime una URL local con el token de sesión.

## 7. Uso por línea de comandos

La CLI sigue disponible para automatización y pruebas.

### 7.1 Uso básico

```bash
conda activate stemSEP

# Por defecto la CLI ejecuta el pipeline completo (etapa 1 + guitarra)
python stemsep.py "cancion.wav"

# Modo guitarra rápido: omite la etapa 1
python stemsep.py cancion.wav --skip-stage1 --stems guitar-only

# Equivalente explícito del modo guitarra
python stemsep.py cancion.wav --skip-stage1 --stems guitar-only \
  --guitar-input mix --compose subtract --no-tta --cascade 1

# Más calidad y más tiempo
python stemsep.py cancion.wav --quality max

# Prueba rápida (sigue ejecutando la etapa 1 si no se usa --skip-stage1)
python stemsep.py cancion.wav --quality fast

# Fallback con Demucs
python stemsep.py cancion.wav --engine demucs --guitar

# Benchmark A/B
python stemsep.py cancion.wav --benchmark --quality max
```

`--skip-stage1` solo es válido con `--compose subtract` y `--guitar-input mix`.
Es la misma condición que usa la aplicación para el modo Guitarra.


### 7.2 Flags principales

| Flag | Default | Descripción |
|---|---|---|
| `input` | — | Archivo `.wav` o `.mp3` |
| `-o, --output` | `./outputs` | Directorio de salida |
| `--engine` | `msst` | `msst` o `demucs` |
| `--quality` | `high` | `fast`, `high`, `max` |
| `--pcm` | `float` | `float`, `pcm24`, `pcm16` |
| `--guitar-input` | `mix` | `mix` u `other` |
| `--compose` | `subtract` | `subtract`, `sum`, `ensemble` |
| `--skip-stage1` | — | Omite SCNet en modo Guitarra |
| `--no-tta` | activo por config | Desactiva TTA |
| `--tta` | — | Fuerza TTA |
| `--cascade` | `1` | Pasadas extra de guitarra |
| `--cascade-gain` | `0.5` | Ganancia de la cascada |
| `--cascade-band` | full band | Banda de la cascada, por ejemplo `80-1500` |
| `--stage1` | `scnet_xl_ihf` | Modelo de 4 stems |
| `--guitar-model` | `melband_guitar` | Modelo de guitarra |
| `--stems` | `all` | `all` o `guitar-only` |
| `--device` | `cuda` | `cuda` o `cpu` |
| `--segment` | auto | Solo Demucs: tamaño de segmento |
| `--benchmark` | — | Ejecuta variantes y genera un reporte |
| `--list-models` | — | Lista el catálogo de modelos |

Los valores por defecto se leen de `config.json` y pueden sobrescribirse con
flags.

### 7.3 Automatización por carpetas

`scripts/separate_backings.py` procesa una biblioteca con esta estructura:

```text
Audio/
└── Instrumento/
    └── Cancion/
        ├── RAW/          WAV o MP3 de entrada
        └── Backings/     resultados
```

Para cada archivo de `RAW` genera en `Backings`:

```text
<Cancion>_full.<ext>
<Cancion>_guitar.wav
<Cancion>_noguitar.wav
```

Uso:

```bash
# Solo muestra el plan, las duraciones y el tiempo estimado
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --plan

# Procesa con confirmación
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --run

# Procesa sin confirmación
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --run --yes

# Reprocesa salidas existentes
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --run --force
```

Durante la ejecución muestra dos barras: una general (`Canciones: 1/9`) y otra
con el progreso, etapa y ETA de la canción actual. El detalle está en
`scripts/README.md`.

## 8. Salidas y nombres de archivo

### 8.1 Aplicación de escritorio

Los archivos se escriben directamente en la carpeta de destino, sin subcarpetas:

```text
<cancion>_full.<ext>       copia del archivo original
<cancion>_guitar.wav
<cancion>_noguitar.wav
<cancion>_vocals.wav       solo en modo Full
<cancion>_drums.wav        solo en modo Full
<cancion>_bass.wav         solo en modo Full
<cancion>_other.wav        solo en modo Full
```

### 8.2 CLI

La CLI crea una carpeta por canción:

```text
outputs/
└── cancion/
    ├── original/
    ├── vocals.wav
    ├── drums.wav
    ├── bass.wav
    ├── other.wav
    ├── guitar.wav
    ├── other_no_guitar.wav
    ├── no_guitar.wav
    └── cancion - NO GUITAR.wav
```

### 8.3 Reglas de nombres

- Se eliminan caracteres inválidos de Windows y nombres reservados.
- Si la ruta completa se acerca a 240 caracteres, el nombre se recorta y se le
  agrega un hash corto.
- Si ya existe un archivo con el mismo nombre, se agrega ` (1)`, ` (2)`, etc.
- Los stems se escriben como WAV. El archivo `_full` conserva la extensión del
  original.

## 9. Rendimiento

Tiempos medidos en una RTX 4060 Laptop (8 GB) con una canción de 6:27:

| Modo | Perfil | Tiempo aproximado |
|---|---|---|
| Guitarra | `high` | 91 s |
| Full | `high` | 411 s |
| Guitarra | `fast` | menos de 90 s |
| Guitarra o Full | `max` | más lento que `high` |

La etapa 1 (SCNet) representa alrededor del 80% del tiempo del modo Full. Por
eso el modo Guitarra, que la omite, es mucho más rápido.

En CPU el proceso puede tardar varias veces más. El sistema intenta usar CUDA
cuando está disponible.

## 10. Estructura del proyecto

```text
stemsep.py        CLI y funciones del motor (Demucs y msst)
app_engine.py     Ejecuta un job y escribe los archivos de salida
models.py         Catálogo, descarga y verificación de modelos
naming.py         Nombres seguros y control de rutas largas
progress.py       Estado de progreso y hook sobre tqdm de msst
jobs.py           Cola de trabajos y estados
server.py         API local con FastAPI y SSE
desktop.py        Ventana pywebview y puente con JavaScript
web/              Interfaz HTML, CSS y JavaScript
assets/           Iconos de la aplicación
scripts/          Automatización batch y documentación de uso
tests/            Pruebas unitarias y de API
config.json       Defaults de la CLI
requirements*.txt Dependencias
stemsep.spec      Configuración de PyInstaller
build.py          Script de build multiplataforma (entorno + deps + PyInstaller + ZIP + instalador)
requirements.lock Versiones fijas para builds reproducibles
installer.iss     Script de Inno Setup
openspec/         Especificaciones y cambios del proyecto
LICENSE           Licencia MIT
```

## 11. API local

El servidor escucha en `127.0.0.1` y exige un token de sesión. El token se puede
enviar con el header `X-Token` o con el parámetro `?token=`.

| Método | Ruta | Función |
|---|---|---|
| GET | `/` | Interfaz web con el token inyectado |
| GET | `/api/health` | Estado del servidor |
| GET | `/api/config` | Defaults, presets y estado de modelos |
| GET | `/api/probe?path=` | Duración, canales y formato del archivo |
| POST | `/api/jobs` | Crea un trabajo |
| GET | `/api/jobs` | Lista los últimos trabajos |
| GET | `/api/jobs/{id}` | Estado de un trabajo |
| GET | `/api/jobs/{id}/events` | Progreso por SSE |
| POST | `/api/jobs/{id}/cancel` | Cancela un trabajo |
| GET | `/api/jobs/{id}/file/{name}` | Descarga o reproduce un archivo |
| GET | `/api/jobs/{id}/zip` | Descarga todos los archivos |
| POST | `/api/open-folder` | Abre una carpeta en el explorador |
| POST | `/api/upload` | Sube un WAV o MP3 |

Solo se ejecuta un trabajo de GPU a la vez. Los demás quedan en cola.

## 12. Pruebas

```bash
conda activate stemSEP
python -m unittest discover -s tests -v
```

Las pruebas cubren configuración, validación de entrada, composición de stems,
nombres de archivo, progreso, opciones de la aplicación y endpoints básicos de
la API.

## 13. Build y distribución

> **Recomendado:** usá el script `build.py`. No hace falta activar Conda,
> instalar dependencias a mano ni ejecutar PyInstaller directamente.

El build usa PyInstaller en modo `onedir`. Un solo comando prepara el entorno,
instala las dependencias fijas y deja el programa listo:

```bash
python build.py
```

### 13.1 Paso a paso

1. **Requisitos previos**
   - Windows 10/11 (recomendado; la interfaz usa Microsoft Edge WebView2).
   - Python 3.10-3.13 disponible en el `PATH` (`python --version`).
   - Opcional: **Inno Setup 6** para generar el instalador.
   - Si tenés GPU NVIDIA: driver actualizado. El script instala PyTorch CUDA
     automáticamente si detecta `nvidia-smi`.
2. **Clonar el repositorio e ingresar a la carpeta**

   ```bash
   git clone https://github.com/BrunoEdPerezS/3XS.git
   cd 3XS
   ```

3. **Pausar OneDrive** si el repo está dentro de una carpeta sincronizada.
   OneDrive puede bloquear archivos de `dist/` y hacer fallar PyInstaller.
4. **Ejecutar el build**

   ```bash
   python build.py
   ```

5. **Verificar los artefactos** generados en `dist/`:

   ```text
   dist/3XS/3XS.exe
   dist/3XS.zip
   dist/installer/3XS-setup-0.1.0.exe   (si Inno Setup está instalado)
   ```

6. **Probar el ejecutable** desde `dist/3XS/3XS.exe`. Mantené la carpeta
   `_internal` junto al ejecutable; el modo `onedir` la necesita.

Si querés un build sin GPU o sin instalador:

```bash
python build.py --cpu --skip-installer
```

`build.py` funciona en Windows, Linux y macOS. Por defecto crea o reutiliza un
entorno virtual en `.venv-build` usando el Python con el que se ejecuta el
script (debe ser 3.10-3.13).

Qué hace `build.py`:

1. Verifica la versión de Python (3.10-3.13).
2. Crea o reutiliza `.venv-build`; con `--use-current-python` usa el Python
   actual sin crear entorno.
3. Instala `requirements-gpu.txt` si hay GPU NVIDIA (`--cpu` o macos lo omiten),
   y luego `requirements.txt` y `requirements-app.txt` con las versiones fijas
   de `requirements.lock`.
4. Ejecuta PyInstaller.
5. Genera `dist/3XS.zip`.
6. En Windows, si encuentra **Inno Setup 6**, genera el instalador.

No hace falta activar ningún entorno a mano.

> 3XS está pensado para Windows (WebView2). En Linux o macOS el build puede
> completar, pero el binario resultante no tendrá la misma interfaz ni el
> instalador.

### 13.2 Opciones

| Flag | Efecto |
|---|---|
| `--skip-installer` | No genera el instalador |
| `--skip-deps` | No reinstala dependencias (entorno ya listo) |
| `--skip-zip` | No genera `dist/3XS.zip` |
| `--cpu` | Instala PyTorch de CPU en vez de CUDA |
| `--gpu` | Fuerza la instalación de PyTorch CUDA |
| `--use-current-python` | Usa el Python actual en vez de `.venv-build` |
| `--venv PATH` | Ruta del entorno virtual |
| `--recreate-venv` | Borra y recrea el entorno virtual |
| `--ignore-lock` | Ignora `requirements.lock` |
| `--no-clean` | No limpia el cache de PyInstaller |
| `--dry-run` | Muestra los comandos sin ejecutarlos |

Ejemplos:

```bash
python build.py --skip-installer         # solo exe + ZIP
python build.py --cpu --skip-installer   # build sin GPU
python build.py --skip-deps --use-current-python
```

### 13.3 Resultados

```text
dist/3XS/3XS.exe                      (Windows)
dist/3XS/3XS                          (Linux/macOS)
dist/3XS.zip
dist/installer/3XS-setup-0.1.0.exe    (Windows + Inno Setup)
```

Notas:

- El ejecutable no está firmado. Windows puede mostrar SmartScreen.
- Si el repo está dentro de OneDrive, pausá la sincronización antes de buildear:
  OneDrive puede bloquear archivos de `dist/` y hacer fallar PyInstaller.
- El modo `onedir` necesita la carpeta `_internal` junto al ejecutable.
- Los modelos y los datos del usuario quedan fuera del binario, en
  `%LOCALAPPDATA%\stemSEP`.
- `requirements.lock` fija las versiones que produjeron el build probado. Si
  actualizás dependencias, regeneralo con
  `pip freeze > requirements.lock` (quitando `torch` y `torchaudio`).
- Si PyInstaller falla por dependencias de torch o numba, la alternativa es
  empaquetar el entorno con `conda-pack` y usar la misma interfaz.
- La descarga de modelos requiere internet solo la primera vez.

## 14. Limitaciones y avisos

- La separación de guitarra no es perfecta. En metal, la guitarra distorsionada
  comparte frecuencias con el bajo y los platillos, por lo que puede quedar
  bleed o perderse algo de otros instrumentos.
- El residuo medido en una canción de prueba fue de -58 dB, pero cada canción
  puede comportarse distinto.
- La calidad final está limitada por la fuente. Si el archivo original es de 16
  bits, la salida no puede recuperar información que no existe.
- Los modelos se descargan en tiempo de ejecución y no se incluyen en el
  repositorio. Cada modelo puede tener su propia licencia; se debe revisar antes
  de usarlo comercialmente.
- El proyecto no sube audio a ningún servicio externo ni recopila telemetría.
- El usuario es responsable de respetar los derechos de autor del material que
  procesa. Los audios de `resources/` están excluidos del repositorio.

## 15. Problemas comunes

| Problema | Solución |
|---|---|
| La ventana no abre | Instalar Microsoft Edge WebView2 Runtime |
| `torch.cuda.is_available()` es `False` | Instalar `requirements-gpu.txt` o revisar el driver NVIDIA |
| Error de memoria en GPU | Usar `--quality fast`, reducir batch/overlap o cerrar otras aplicaciones |
| El proceso tarda demasiado | Usar modo Guitarra y perfil `fast` o `high` |
| Error de ruta demasiado larga | Elegir una carpeta de destino más corta |
| No descarga los modelos | Revisar la conexión y ejecutar `python models.py` |
| SmartScreen bloquea el `.exe` | Es un binario sin firma; usar “Más información → Ejecutar de todas formas” |
| Se generó un MP3 de entrada pero la salida es WAV | Es el comportamiento esperado; la salida de calidad es WAV |

## 16. Créditos

Este proyecto utiliza y orquesta modelos y librerías de terceros:

- **Demucs** (Meta Research) para el camino alternativo de separación.
- **SCNet** para la separación de cuatro stems.
- **MelBand RoFormer** y el modelo de guitarra de `becruily` para la extracción
  de guitarra.
- **Music Source Separation Training (MSST)** de ZFTurbo para la inferencia.
- **Ultimate Vocal Remover (UVR)** y su comunidad por los modelos y utilidades.
- **FastAPI**, **Uvicorn**, **pywebview** y **PyInstaller** para la aplicación.
- **libsndfile** y **soundfile** para lectura y escritura de audio.

## 17. Licencia

Distribuido bajo la licencia **MIT**. Ver [LICENSE](LICENSE).

Copyright (c) 2026 GOROTH.

Cada modelo y librería conserva su licencia original.
