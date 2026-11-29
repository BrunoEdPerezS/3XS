## ADDED Requirements

### Requirement: Separación de guitarra en dos etapas

Con `--engine msst`, el sistema MUST ejecutar una primera etapa de 4 stems
(`vocals`, `drums`, `bass`, `other`) y una segunda etapa dedicada a guitarra sobre
el bus seleccionado (`other` por defecto, `mix` con `--guitar-input mix`).

#### Scenario: Extracción de guitarra con motor msst
- **WHEN** el usuario ejecuta `python stemsep.py tema.wav --engine msst --extract guitar`
- **THEN** el sistema guarda `vocals`, `drums`, `bass`, `other`, `guitar` y
  `other_no_guitar`, e informa el modelo usado en cada etapa

#### Scenario: Guitarra sobre la mezcla completa
- **WHEN** el usuario agrega `--guitar-input mix`
- **THEN** la segunda etapa recibe la mezcla original en vez del bus `other`

### Requirement: Reconstrucción de la mezcla sin guitarra

El sistema MUST generar `NO GUITAR` conservando las voces y con exactamente el
mismo largo y cantidad de canales que la entrada. El modo de composición MUST ser
configurable:

- `sum`: `vocals+drums+bass+other_residual` (guitarra sobre el bus `other`).
- `subtract`: `mix - guitar` (default; preserva transitorios).
- `ensemble`: promedio de las estimaciones de guitarra sobre `other` y sobre
  `mix`, y luego `mix - guitar`.

#### Scenario: Composición por resta
- **WHEN** se usa `--compose subtract` o el default de `config.json`
- **THEN** `NO GUITAR` es `mix - guitar` y no se suman stems separados

#### Scenario: Composición por ensemble
- **WHEN** el usuario pasa `--compose ensemble`
- **THEN** el sistema corre la guitarra sobre `other` y sobre `mix`, promedia
  ambas estimaciones y resta el promedio del mix

#### Scenario: Largo y canales preservados
- **WHEN** la entrada es estéreo de 44.1 kHz con N muestras
- **THEN** `NO GUITAR` tiene 2 canales, 44.1 kHz y N muestras

#### Scenario: Voces intactas
- **WHEN** se reconstruye `NO GUITAR`
- **THEN** el stem `vocals` no se modifica ni se reprocesa en la suma

### Requirement: Cascada de residuo de guitarra

El sistema MUST permitir pasadas adicionales del modelo de guitarra sobre el
`NO GUITAR` para restar bleed residual, con ganancia configurable y banda
opcional, y MUST aplicar seguridad de picos al resultado final.

#### Scenario: Cascada suave
- **WHEN** el usuario pasa `--cascade 1 --cascade-gain 0.5`
- **THEN** el sistema extrae guitarra del `NO GUITAR`, resta el 50 % de esa
  estimación y deja el pico final en -0.1 dBFS o menos

#### Scenario: Cascada con banda
- **WHEN** el usuario pasa `--cascade-band 80-1500`
- **THEN** la resta de la cascada se limita a la banda indicada

### Requirement: TTA desactivable

El sistema MUST permitir desactivar TTA en la etapa de guitarra, ya que suaviza
los ataques y empeora el bleed en guitarras distorsionadas.

#### Scenario: TTA apagado por defecto
- **WHEN** el usuario corre con el `config.json` por defecto
- **THEN** la etapa de guitarra no usa TTA

#### Scenario: Forzar TTA
- **WHEN** el usuario pasa `--tta`
- **THEN** el sistema usa TTA aunque `config.json` lo desactive

### Requirement: Seguridad de picos en la reconstrucción

El sistema MUST NOT entregar un WAV con clipping. Si el pico de la suma supera
−0.1 dBFS, MUST escalar la señal completa y registrar el factor aplicado.

#### Scenario: Suma que excede el rango
- **WHEN** el pico de `NO GUITAR` es mayor a 0.9886 en escala lineal
- **THEN** el sistema escala la señal para que el pico quede en −0.1 dBFS e
  imprime el factor de escala

### Requirement: Fidelidad de formato y sample rate

El sistema MUST escribir WAV sin resamplear cuando la entrada ya está a la
frecuencia nativa del modelo (44.1 kHz) y MUST usar float32 por defecto.

#### Scenario: Entrada 44.1 kHz
- **WHEN** se procesa un WAV de 44.1 kHz con `--pcm float`
- **THEN** todos los stems se escriben a 44.1 kHz en WAV float32

#### Scenario: MP3 no es el default
- **WHEN** el usuario no pasa `--mp3`
- **THEN** el sistema no genera ningún MP3

### Requirement: Fallback explícito de motor

Si `msst` no está instalado o falla la carga de un modelo, el sistema MUST
informar el error con una acción concreta y MUST permitir continuar con
`--engine demucs`.

#### Scenario: msst no disponible
- **WHEN** el usuario fuerza `--engine msst` sin la dependencia instalada
- **THEN** el sistema sale con código distinto de cero y sugiere
  `pip install "msst[mel_band_roformer]"` o `--engine demucs`
