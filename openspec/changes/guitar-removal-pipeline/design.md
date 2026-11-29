## Context

`stemsep.py` hoy envuelve Demucs 4.0.1 (`htdemucs` / `htdemucs_6s`) y usa
`apply_model` con `shifts=1` y `overlap=0.25` sobre CPU. El caso de uso real es
quitar la guitarra de un tema de metal para tocar un cover, conservando voces.

Investigación realizada para este cambio (2026):

- `htdemucs_6s` es el eslabón débil para guitarra; MVSEP reporta SDR de `other`
  2.63 y Demucs describe guitarra/piano como "so-so".
- El estado del arte actual son los RoFormer y SCNet. `SCNet XL IHF` tiene el
  mejor `other` público (SDR 7.88 en MUSDB, 6.48 en Multisong) y pesa 204 MB.
- El único modelo público dedicado a guitarra es
  `becruily/mel-band-roformer-guitar` (MelBand RoFormer, 43 MB, stems
  `Guitar`/`Other`). Los modelos 6-stem de MVSEP no son públicos.
- `msst` 0.1.0 expone `Separator` en proceso, soporta Python 3.10–3.13,
  torch `<2.12`, y salida WAV `FLOAT`/`PCM_24`/`PCM_16`.
- Hardware: RTX 4060 Laptop 8 GB. Se instaló `torch 2.10.0+cu128` y
  `torch.cuda.is_available()` es `True`.

Audio de referencia: `resources/Sybreed - Bioactive.wav`, 6:27, 44.1 kHz,
estéreo, 16-bit PCM (el techo de calidad lo fija la fuente).

## Goals / Non-Goals

**Goals:**
- Producir `NO GUITAR` conservando voces con la mejor calidad pública posible.
- Pipeline de dos etapas reutilizable y reproducible en local.
- Salida WAV sin cuantización adicional por defecto (float32).
- Descarga de modelos cacheada y verificada por SHA256.
- Benchmark A/B objetivo para elegir variante por datos.
- Mantener el camino Demucs existente como fallback y para comparación.

**Non-Goals:**
- Entrenar o fine-tunear modelos.
- Igualar los modelos privados de MVSEP.
- Restauración/upsampling de la fuente (es 16-bit; no se inventa información).
- Interfaz gráfica, batch masivo, streaming.
- Publicar o vendorizar pesos de terceros en el repo.

## Decisions

| Decisión | Opción elegida | Alternativa | Razón |
|---|---|---|---|
| API de inferencia | `msst.Separator` en proceso | `msst inference` por carpeta; `demucs.api` | Carga pesos una vez, devuelve arrays en memoria y evita archivos temporales para la etapa 2 |
| Etapa 1 (4 stems) | SCNet XL IHF | BS-RoFormer 4-stem, `htdemucs_ft` | Mejor `other` público y 204 MB (cabe holgado en 8 GB); BS-RoFormer pesa 503 MB y es más lento |
| Etapa 2 (guitarra) | MelBand RoFormer `becruily` | `htdemucs_6s` guitar; ensemble | Único modelo público dedicado; `htdemucs_6s` es justamente el problema |
| Bus de entrada a etapa 2 | `other` por defecto, `mix` opcional | Solo `other` | Reduce bleed de voces/batería; el benchmark decide si `mix` rinde mejor |
| Reconstrucción | `mix - guitar` (`subtract`) por defecto | Suma de stems, mascareo espectral | Medido: la suma quita más medios/agudos y deja más bleed; la resta preserva transitorios |
| TTA en guitarra | Apagado por defecto | TTA siempre en `max` | El TTA suaviza ataques y empeora el bleed en metal (-34 dB vs -47 dB en el tramo difícil) |
| Cascada de residuo | 1 pasada, gain 0.5 | 0, 2+ pasadas, band-limited | Baja 5-6 dB el residuo sin cambiar las bandas; la agresiva band-limited empeora |
| Seguridad de picos | Escalar solo si peak > −0.1 dBFS | Limiter/clip | Evita clipping sin alterar la mezcla cuando no hace falta |
| Formato de salida | WAV `FLOAT` (32-bit) por defecto | PCM_24, MP3 | Máxima calidad; PCM_24 disponible por compatibilidad; MP3 fuera del camino de calidad |
| Perfiles | `fast`=1 shift, `high`=2, `max`=4 + TTA en guitarra | Un solo preset | Balance tiempo/calidad explícito |
| Overlap / batch | Del YAML del modelo; copia local con `batch_size=1` si hay OOM | Forzar valores fijos | Respeta la config oficial y evita OOM en 8 GB |
| Descarga de modelos | Catálogo `models/catalog.json` + SHA256 + cache en `models/` | `huggingface_hub` snapshot | Control de integridad y funciona sin depender de APIs de HF |
| Default de motor | `msst`, con fallback a `demucs` si no está instalado | `demucs` | El objetivo del cambio es la mejora de guitarra; el fallback mantiene el CLI usable |

## Risks / Trade-offs

- [`msst` arrastra `librosa`/`numba` y puede alterar `numpy`] → Instalar después de
  torch CUDA y correr un smoke test de Demucs y de `msst` antes de commitear.
- [OOM en 8 GB por `batch_size: 4` del config SCNet] → Copia local del YAML con
  `batch_size: 1` y `--quality fast` como primer intento; reintento automático.
- [El modelo de guitarra puede haber sido entrenado sobre mezcla completa] → El
  benchmark compara `other` vs `mix` y fija el default con datos.
- [La guitarra distorsionada se solapa con bajo y platillos] → Bleed esperable;
  documentarlo y ofrecer `max` con TTA; no prometer separación perfecta.
- [Licencia de los pesos no declarada] → Descarga en runtime, nunca se commitean;
  el usuario acepta el origen.
- [Fuente 16-bit] → Salida float32 no agrega cuantización, pero no mejora la
  fuente; documentar el techo real.
- [Tiempos largos con `--quality max`] → Mostrar ETA/tiempos por etapa y permitir
  `fast`/`high`.

## Migration Plan

1. Instalar GPU (torch cu128) y `msst` en `stemSEP`.
2. Implementar `models.py` y el pipeline nuevo manteniendo el camino Demucs.
3. Correr tests y benchmark sobre Sybreed.
4. Cambiar el default a `msst` recién con el benchmark aprobado; rollback =
   `--engine demucs`.

## Open Questions

- Resuelto: `guitar-input=mix`, `compose=subtract`, `no_tta=true` y `cascade=1`
  (gain 0.5) son el default, elegidos por escucha y respaldados por el
  diagnóstico de bleed descrito en `docs/bench-sybreed.md`.

## Hallazgo post-escucha (corrección de bleed)

El primer default (suma de stems con guitarra sobre `other`) tenía bleed
localizado audible en picos. Diagnóstico sobre WAVs existentes:

- No había artefactos periódicos de chunk (ratio 0.98-1.02 en los límites).
- El pumping global era bajo (1-3 dB); el problema era la máscara en ataques y
  el daño colateral de sumar stems.
- Con 11 variantes en 3 tramos de 20 s, `mix - guitar` sin TTA + una cascada
  suave bajó el residuo full-track de -41.3 dB (suma) a -58.0 dB, y en el peor
  tramo de -34.4 dB a -51.5 dB.
- La cascada agresiva band-limited (80-1500 Hz, gain 0.8) empeoró el residuo;
  se descartó.

