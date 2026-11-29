## ADDED Requirements

### Requirement: Build onedir

El proyecto MUST incluir un spec de PyInstaller en modo `onedir` que empaquete
la UI web, `msst`, `torch`, `soundfile`, `librosa` y `numba`, con `console=False`
y logs a archivo.

#### Scenario: Build
- **WHEN** se ejecuta `build.ps1`
- **THEN** se genera `dist/stemSEP/stemSEP.exe` que abre la ventana pywebview

### Requirement: Instalador Inno Setup

El proyecto MUST incluir un script `installer.iss` que instale per-user, cree
accesos directos, verifique WebView2 y agregue desinstalador sin borrar las
salidas del usuario.

#### Scenario: Instalación
- **WHEN** el usuario ejecuta el instalador en una máquina limpia
- **THEN** la app queda en `%LOCALAPPDATA%\Programs\stemSEP` y abre

### Requirement: Datos de usuario fuera del binario

La app empaquetada MUST leer/escribir modelos, config, logs y salidas en
`%LOCALAPPDATA%\stemSEP`, nunca dentro de `Program Files`.

#### Scenario: Primer arranque
- **WHEN** la app abre sin modelos
- **THEN** los descarga a `%LOCALAPPDATA%\stemSEP\models` mostrando progreso

### Requirement: Fallback de empaquetado

Si PyInstaller falla por torch/numba, el proyecto MUST ofrecer un fallback con
`conda-pack` + launcher que use la misma UI y backend.

#### Scenario: Fallo de PyInstaller
- **WHEN** el build de PyInstaller no inicia por DLLs faltantes
- **THEN** `build.ps1` puede generar el paquete conda equivalente

### Requirement: Manifiesto long path

El ejecutable MUST declarar `longPathAware` y el backend MUST usar el prefijo
`\\?\` para rutas absolutas largas.

#### Scenario: Destino profundo
- **WHEN** el destino supera 260 caracteres
- **THEN** la escritura funciona por el prefijo extendido
