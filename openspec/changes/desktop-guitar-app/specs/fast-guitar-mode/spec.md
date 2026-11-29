## ADDED Requirements

### Requirement: Modo Guitarra sin stage 1

El sistema MUST omitir la etapa 1 (SCNet) cuando el modo es `guitar`,
`compose=subtract` y `guitar_input=mix`, porque `NO GUITAR = mix - guitar` y el
resultado es identico al pipeline completo.

#### Scenario: Job en modo guitarra
- **WHEN** se encola un job con `mode=guitar` y los defaults
- **THEN** el sistema no carga SCNet y completa full/guitar/noguitar en ~90-110 s
  para un tema de 6:27

#### Scenario: Opciones incompatibles
- **WHEN** se pide `mode=guitar` con `compose=sum`, `guitar_input=other` o
  `compose=ensemble`
- **THEN** el sistema ejecuta stage 1 o rechaza el job con un mensaje accionable

### Requirement: Salidas garantizadas

Todo job MUST escribir en el destino elegido: `<base>_full` (copia del original
con su extensión), `<base>_guitar.wav` y `<base>_noguitar.wav`. En modo `full`
MUST agregar `<base>_vocals.wav`, `_drums.wav`, `_bass.wav` y `_other.wav`.

#### Scenario: Modo guitarra
- **WHEN** termina un job `guitar`
- **THEN** existen `_full`, `_guitar` y `_noguitar` y no hay stems extra

#### Scenario: Modo full
- **WHEN** termina un job `full`
- **THEN** existen `_full`, `_guitar`, `_noguitar`, `_vocals`, `_drums`,
  `_bass` y `_other`

### Requirement: Nombres seguros y rutas largas

El sistema MUST sanitizar el nombre base (caracteres inválidos de Windows,
reservados, espacios/puntos finales), MUST truncarlo con un hash cuando el path
se acerque a 240 caracteres y MUST evitar sobrescribir agregando ` (n)`.

#### Scenario: Nombre inválido
- **WHEN** el archivo se llama `AC/DC: Live?.wav`
- **THEN** las salidas usan una base segura como `AC_DC_ Live_`

#### Scenario: Nombre muy largo
- **WHEN** la ruta destino + nombre supera 240 caracteres
- **THEN** el sistema recorta la base y agrega un sufijo hash corto

#### Scenario: Colisión
- **WHEN** ya existe `Tema_noguitar.wav` en el destino
- **THEN** el nuevo archivo se llama `Tema_noguitar (1).wav`

### Requirement: Overrides de inferencia

El sistema MUST permitir sobrescribir por job `shifts`, TTA, `guitar_input`,
`compose`, cascada/ganancia/banda, `pcm` y, en modo full, `batch_size` y
`num_overlap` de stage 1, sin editar los YAML del catálogo.

#### Scenario: Override de overlap
- **WHEN** el job envía `stage1_overlap=2`
- **THEN** el sistema usa una copia del config de SCNet con
  `inference.num_overlap=2` y registra el override en el log
