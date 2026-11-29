# Automatización de 3XS

`scripts/separate_backings.py` recorre una carpeta con esta estructura:

```text
Audio/
└── Instrumento/
    └── Cancion/
        ├── RAW/          WAV o MP3 de entrada
        └── Backings/     resultados
```

Para cada archivo de `RAW`, ejecuta el motor de 3XS y escribe en `Backings`:

```text
<Cancion>_full.<ext>       copia del original
<Cancion>_guitar.wav
<Cancion>_noguitar.wav
```

También acepta `Backing` en singular y crea `Backings` si no existe.

## Uso

```bash
# Ver qué se va a procesar y el tiempo estimado
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --plan

# Procesar, pidiendo confirmación
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --run

# Procesar sin confirmación
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --run --yes

# Reprocesar archivos que ya existen
python scripts/separate_backings.py --audio-root "D:\ruta\Audio" --run --force
```

Desde la carpeta de plantillas, el script lee `config.json` y no es necesario
pasar `--audio-root` ni `--repo`.

## Opciones

| Opción | Default | Descripción |
|---|---|---|
| `--audio-root` | config | Carpeta raíz de la biblioteca |
| `--repo` | config o carpeta padre | Ruta del repositorio 3XS |
| `--preset` | `calidad` | `rapido`, `calidad`, `maxima`, `ensemble` |
| `--pcm` | `float` | `float`, `pcm24`, `pcm16` |
| `--device` | `cuda` | `cuda` o `cpu` |
| `--plan` | sí | Solo muestra el plan y los tiempos |
| `--run` | — | Ejecuta la separación |
| `--yes` | — | No pide confirmación |
| `--force` | — | Reprocesa aunque existan salidas |
| `--no-progress` | — | Desactiva las barras |

## Progreso

Durante `--run` se muestran dos barras:

- Una general: `Canciones: 1/9`.
- Una por canción: porcentaje, etapa actual y ETA.

El log de cada ejecución queda en `logs/run_FECHA_HORA.log`.

## Seguridad

- `--plan` no escribe nada.
- Sin `--force` no se sobrescriben salidas existentes.
- Si encuentra una salida incompleta, la marca y pide `--force`.
- No modifica los archivos de `RAW`.
- Solo escribe en `Backings` y `logs`.

## Requisitos

El script usa el motor del repositorio 3XS y el entorno Conda `stemSEP`.

Los `.cmd` de la carpeta de plantillas ya apuntan al Python de ese entorno.
Si el entorno cambia, actualizar la variable `PYTHON` en esos `.cmd` y
`repo_path` en `config.json`.
