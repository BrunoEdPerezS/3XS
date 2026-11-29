## ADDED Requirements

### Requirement: Selección de motor y calidad

El CLI MUST aceptar `--engine {demucs,msst}`, `--quality {fast,high,max}` y
`--device {cpu,cuda}`, y MUST mapear cada perfil de calidad a parámetros de
inferencia concretos.

#### Scenario: Perfil max
- **WHEN** el usuario pasa `--quality max`
- **THEN** el sistema usa 4 shifts y TTA en la etapa de guitarra e informa el
  perfil aplicado

#### Scenario: Motor demucs
- **WHEN** el usuario pasa `--engine demucs`
- **THEN** el sistema usa el camino Demucs existente sin cargar `msst`

### Requirement: Opciones de reconstrucción y cascada

El CLI MUST aceptar `--compose {sum,subtract,ensemble}`, `--guitar-input
{other,mix}`, `--no-tta`, `--tta`, `--cascade N`, `--cascade-gain G` y
`--cascade-band LO-HI`, con defaults tomados de `config.json`.

#### Scenario: Defaults del config
- **WHEN** el usuario no pasa ninguna de estas opciones
- **THEN** el sistema usa `compose=subtract`, `guitar-input=mix`, `no-tta`,
  `cascade=1` y `cascade-gain=0.5`

#### Scenario: Banda inválida
- **WHEN** el usuario pasa `--cascade-band` sin formato `LO-HI`
- **THEN** el sistema imprime un error y sale con código distinto de cero

### Requirement: Formato de salida WAV

El CLI MUST aceptar `--pcm {float,pcm24,pcm16}` con default `float` y MUST escribir
todos los stems en WAV.

#### Scenario: Default float
- **WHEN** el usuario no especifica `--pcm`
- **THEN** los archivos se escriben como WAV 32-bit float

#### Scenario: PCM 24
- **WHEN** el usuario pasa `--pcm pcm24`
- **THEN** los archivos se escriben como WAV PCM 24-bit

### Requirement: Nombres y contenido de salida

El sistema MUST crear un directorio por tema con `original/`, los stems
individuales y `NO GUITAR`, y MUST conservar compatibilidad con el nombre
`no_guitar.wav` usado por versiones anteriores.

#### Scenario: Salida estándar
- **WHEN** el tema se llama `Sybreed - Bioactive.wav`
- **THEN** existe `outputs/Sybreed - Bioactive/Sybreed - Bioactive - NO GUITAR.wav`
  junto con `guitar.wav`, `other_no_guitar.wav` y los 4 stems

#### Scenario: Conservar stems individuales
- **WHEN** el usuario pasa `--stems all`
- **THEN** el sistema conserva además `vocals`, `drums`, `bass` y `other`

### Requirement: Benchmark A/B

El CLI MUST ofrecer `--benchmark` para ejecutar variantes sobre un mismo tema y
MUST generar un reporte con tiempos, picos, consistencia de reconstrucción y uso de
memoria.

#### Scenario: Benchmark sobre Sybreed
- **WHEN** el usuario ejecuta `--benchmark` con la entrada de Sybreed
- **THEN** el sistema escribe las variantes en `outputs/_bench_sybreed/` y un
  `report.md` con las métricas de cada variante

### Requirement: Feedback de progreso

El sistema MUST informar etapa, modelo, duración del audio, tiempo por etapa y
rutas finales, y MUST salir con código distinto de cero ante errores de entrada o
de modelo.

#### Scenario: Error de formato
- **WHEN** la entrada tiene una extensión no soportada
- **THEN** el sistema imprime el error y sale con código distinto de cero
