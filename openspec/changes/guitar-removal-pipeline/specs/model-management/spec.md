## ADDED Requirements

### Requirement: Catálogo de modelos declarativo

El sistema MUST declarar cada modelo con nombre lógico, motor, `model_type`,
archivo de configuración, checkpoint, URL y SHA256 en un catálogo versionado.

#### Scenario: Modelo del catálogo
- **WHEN** el usuario pide `--stage1 scnet_xl_ihf`
- **THEN** el sistema resuelve `model_type`, config y checkpoint desde el catálogo
  sin hardcodear rutas en el CLI

### Requirement: Descarga verificada y cacheada

El sistema MUST descargar los pesos faltantes a `models/` la primera vez, MUST
verificar el SHA256 y MUST reutilizar el archivo en ejecuciones posteriores sin
volver a descargarlo.

#### Scenario: Primera ejecución
- **WHEN** el checkpoint no existe en `models/`
- **THEN** el sistema lo descarga, verifica el hash y continúa con la separación

#### Scenario: Hash inválido
- **WHEN** el archivo descargado no coincide con el SHA256 del catálogo
- **THEN** el sistema borra el archivo, falla con un mensaje claro y no ejecuta el
  modelo

#### Scenario: Ejecución posterior
- **WHEN** el checkpoint ya existe y el hash coincide
- **THEN** el sistema no realiza ninguna descarga

### Requirement: Selección de dispositivo

El sistema MUST usar CUDA cuando esté disponible y `--device cuda`, MUST permitir
forzar CPU y MUST informar el dispositivo y la GPU detectada al iniciar.

#### Scenario: GPU disponible
- **WHEN** `torch.cuda.is_available()` es verdadero y el usuario usa
  `--device cuda`
- **THEN** el sistema reporta el nombre de la GPU y ejecuta la inferencia en ella

#### Scenario: CPU forzada
- **WHEN** el usuario pasa `--device cpu`
- **THEN** el sistema ejecuta en CPU aunque haya GPU

### Requirement: Overrides de inferencia seguros

El sistema MUST respetar `batch_size`, `num_overlap` y `chunk_size` del YAML del
modelo, y MUST poder generar una copia local con `batch_size` reducido si la
inferencia falla por memoria.

#### Scenario: OOM en GPU de 8 GB
- **WHEN** la inferencia falla por falta de memoria con el batch del YAML
- **THEN** el sistema reintenta con una copia del config con `batch_size: 1` y
  registra el override
