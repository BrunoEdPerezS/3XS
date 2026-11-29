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

## Correccion de bleed (post-escucha)

Al escuchar B aparecieron picos de bleed con efecto tipo ADSR. Diagnostico:

- No eran costuras de chunk: el cambio de energia en los limites (2.75 s SCNet,
  5.5 s guitarra) era 0.98-1.02x el promedio.
- El pumping global era bajo (1-3 dB); el problema era bleed localizado.
- La suma de stems quitaba mas medios/agudos que `mix - guitar` (-5.6/-6.7 dB
  vs -3.3/-4.6 dB) y dejaba mas residuo.

Se probaron 11 variantes en 3 tramos de 20 s (55-75, 165-185, 335-355),
niveladas al RMS del mix. Finalistas y residuo de guitarra en el tramo dificil:

| Variante | 55-75 | 165-185 | 335-355 |
|---|---|---|---|
| B suma de stems | -64.6 | -60.4 | -34.4 |
| C `mix - guitar` | -61.1 | -69.4 | -44.3 |
| noTTA (shifts=2) | -61.1 | -65.7 | -47.2 |
| noTTA + cascada 0.5 | -67.1 | -71.4 | **-52.8** |
| s4 noTTA + cascada | -66.8 | -71.9 | -54.3 |
| ensemble + cascada | -73.0 | -77.3 | -49.7 |

La cascada agresiva band-limited (80-1500 Hz, gain 0.8) empeoro el residuo:
descartada.

**Elegido por oido: `noTTA_casc`** = guitarra sobre `mix`, shifts=2 sin TTA, una
cascada de ganancia 0.5, `compose=subtract`.

Resultado en el tema completo (float32, 6:27, 411 s en RTX 4060):

| Version | Residuo full | 55-75 | 165-185 | 335-355 |
|---|---|---|---|---|
| Demucs `htdemucs_6s` | -37.9 dB | -37.5 | -54.4 | -36.1 |
| Suma de stems | -41.3 dB | -64.6 | -60.4 | -34.4 |
| **Default actual** | **-58.0 dB** | -63.5 | -72.5 | -51.5 |

Archivos del diagnostico: `outputs/_fix_bleed/` (ignorado por git).

