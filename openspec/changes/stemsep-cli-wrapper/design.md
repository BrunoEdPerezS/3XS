## Context

Proyecto Python puro que envuelve Demucs. No hay UI, solo CLI. El proyecto ya existe como esqueleto con `config.json` y estructura de directorios vacía. Se busca agregar un entry point CLI que exponga la funcionalidad de separación de stems sin acoplamiento a la implementación interna de Demucs.

## Goals / Non-Goals

**Goals:**
- CLI que acepte un archivo WAV/MP3 y separe sus stems
- Soporte para 4 stems (htdemucs) y 6 stems (htdemucs_6s)
- Export a WAV o MP3
- Validación de entrada robusta
- Configurable via `config.json` + flags CLI (flags sobreescriben config)
- Feedback claro al usuario (duración, stems generados, errores)

**Non-Goals:**
- Interfaz gráfica o web
- Procesamiento batch
- Cola de tareas o background jobs
- Streamming o procesamiento en tiempo real
- Soporte para otros formatos de entrada además de WAV/MP3
- Entrenamiento o fine-tuning de modelos

## Decisions

| Decisión | Opción elegida | Alternativa | Razón |
|---|---|---|---|
| API de Demucs | Subprocess (`python -m demucs`) | `demucs.api.Separator` | Demucs 4.0.1 no expone módulo `api`. Subprocess es más robusto y desacoplado. |
| CLI parser | `argparse` | `click` / `typer` | Sin dependencias extra, suficiente para flags simples |
| Device default | `cpu` | `cuda` | Portable. Usuario opta por GPU con `--device cuda` |
| Config | `config.json` + CLI flags | Solo CLI | User experience: defaults editables sin tocar flags cada vez |
| Cobertura de tests | `unittest` | `pytest` | Sin dependencias extra, suficiente para este proyecto |

## Risks / Trade-offs

- [Demucs es pesado] → Primera ejecución descarga el modelo (~1-2 GB). Usar `conda activate stemSEP` antes de ejecutar.
- [CUDA OOM con audios largos] → Exponer `--segment` para reducir uso de VRAM.
- [Dependencia GPU] → `--device cpu` siempre funciona, aunque es más lento.
- [solo WAV/MP3 como entrada] → Demucs internamente usa torchaudio que soporta más formatos, pero limitamos explícitamente para mantener el wrapper simple.
