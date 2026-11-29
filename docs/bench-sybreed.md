# Benchmark guitarra - Sybreed - Bioactive.wav

## Condiciones

- Duracion: 6.45 min (387.2 s)
- Formato: 44.1 kHz, 2 canales, fuente PCM 16-bit
- Device: `cuda` - NVIDIA GeForce RTX 4060 Laptop GPU (8 GB)
- Calidad: `max` (4 shifts + TTA en guitarra)
- Salida: WAV float32

## Tiempos (calidad max)

| Variante | Motor | Que hace | Tiempo |
|---|---|---|---|
| A | `htdemucs_6s` | 6 stems de una pasada | 57 s |
| B | `SCNet XL IHF` + `MelBand guitar` | etapa 1 (401 s) + guitarra sobre `other` (334 s) | 735 s |
| C | `SCNet XL IHF` + `MelBand guitar` | guitarra sobre `mix`, reutiliza etapa 1 | 335 s |
| D | `htdemucs_ft` + `MelBand guitar` | interrumpida antes de terminar | - |

Por que tarda: el YAML de SCNet usa `num_overlap: 4` y `max` agrega 4 shifts,
o sea ~16 pasadas por bloque de 11 s. Con `--quality high` baja a ~2 shifts y el
tiempo se reduce a la mitad aproximadamente.

## Metricas objetivas

| Variante | Guitar RMS | NO GUITAR RMS | NO GUITAR peak | Banda 100-2k guitar | Banda 100-2k NO GUITAR | 2da pasada guitarra | Residuo relativo |
|---|---|---|---|---|---|---|---|
| A `htdemucs_6s` | -17.6 dB | -14.8 dB | -0.1 dB | -1.5 dB | -4.2 dB | -38.6 dB | -23.9 dB |
| B `SCNet/guitar-other` | -16.8 dB | -14.4 dB | -0.1 dB | -1.8 dB | -4.2 dB | **-79.0 dB** | **-64.5 dB** |
| C `SCNet/guitar-mix` | -17.4 dB | -14.1 dB | -0.1 dB | -2.2 dB | -4.1 dB | -74.1 dB | -60.0 dB |

`2da pasada` = RMS de la guitarra que el modelo vuelve a encontrar al correrlo
sobre el `NO GUITAR` (excerpt 60-90 s). Mas negativo = quedo menos guitarra.
`Residuo relativo` = esa RMS menos la RMS del excerpt.

## Decision

**B (guitarra sobre el bus `other`) es el default.**

- Deja ~40 dB menos de guitarra residual que `htdemucs_6s` (A).
- Es levemente mejor que C en captura de guitarra y residuo.
- El `NO GUITAR` de B conserva voces, y la reconstruccion consistente con la
  mezcla original (error -39.3 dB en la etapa base).

El resultado final de B ya esta copiado a:

```
outputs/Sybreed - Bioactive/
├── Sybreed - Bioactive - NO GUITAR.wav   (float32, 6:27)
├── no_guitar.wav                          (identico)
├── guitar.wav
├── no_guitar_demucs6s.wav                 (version vieja, para comparar)
└── original/Sybreed - Bioactive.wav
```

## Como reproducir mas rapido

```bash
# misma decision, ~10 min en vez de ~19
python stemsep.py "resources/Sybreed - Bioactive.wav" --quality high
```

`--quality max` queda para la version final. La diferencia entre B y C se puede
escuchar en `outputs/_bench_sybreed_bioactive/`.
