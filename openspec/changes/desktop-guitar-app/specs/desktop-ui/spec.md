## ADDED Requirements

### Requirement: Selección de entrada

La UI MUST aceptar un WAV/MP3 por drag & drop dentro de una zona visible y por
un botón “Buscar” que abre el explorador nativo de Windows, mostrando nombre,
duración y formato antes de procesar.

#### Scenario: Drag & drop
- **WHEN** el usuario suelta un WAV sobre la zona
- **THEN** la UI lo sube al servidor local y muestra el archivo seleccionado

#### Scenario: Explorador nativo
- **WHEN** el usuario pulsa “Buscar”
- **THEN** se abre el diálogo de Windows y el path elegido queda en el campo

### Requirement: Selección de destino

La UI MUST permitir escribir una ruta o elegir una carpeta con el explorador, y
MUST recordar la última usada.

#### Scenario: Ruta manual
- **WHEN** el usuario escribe `D:\Covers\Tema`
- **THEN** el sistema valida/crea la carpeta y guarda las salidas ahí

### Requirement: Modos, presets y parámetros

La UI MUST ofrecer toggle Guitarra/Full, presets Rápido/Calidad/Máxima/Ensemble
y un panel avanzado con los parámetros del motor. MUST mostrar el tiempo
estimado antes de iniciar.

#### Scenario: Preset Máxima
- **WHEN** el usuario elige “Máxima”
- **THEN** el job usa shifts=4, sin TTA y una cascada 0.5, y la estimación se
  actualiza

#### Scenario: Avanzado
- **WHEN** el usuario expande “Avanzado”
- **THEN** puede editar cascada, ganancia, banda, `pcm`, `guitar-input`,
  `compose` y, en Full, overlap/batch de stage 1

### Requirement: Progreso y resultados

La UI MUST mostrar etapa, porcentaje, ETA, tiempo transcurrido y log; al
terminar MUST listar los archivos con players de audio, descarga individual,
descarga ZIP y “Abrir carpeta”.

#### Scenario: Fin del job
- **WHEN** el job termina
- **THEN** se habilitan los players de full/noguitar/guitar y el botón de abrir
  la carpeta de salida

#### Scenario: Error
- **WHEN** el job falla
- **THEN** la UI muestra el mensaje y permite reintentar sin perder la selección

### Requirement: Diseño responsivo

La UI MUST ser usable en ventanas angostas (>= 760 px) y MUST funcionar sin
conexión a internet, con tema oscuro y sin dependencias CDN.

#### Scenario: Ventana angosta
- **WHEN** la ventana se reduce a 800 px
- **THEN** los paneles se apilan y los controles siguen accesibles
