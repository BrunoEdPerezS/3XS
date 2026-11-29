## ADDED Requirements

### Requirement: API local de jobs

El servidor MUST escuchar solo en `127.0.0.1`, exigir un token de sesión y
exponer `POST /api/jobs`, `GET /api/jobs/{id}`, `GET /api/jobs/{id}/events`,
`GET /api/jobs/{id}/file/{name}`, `POST /api/jobs/{id}/cancel`,
`POST /api/open-folder`, `GET /api/config` y `GET /api/health`.

#### Scenario: Crear job
- **WHEN** el cliente hace `POST /api/jobs` con input, destino, modo y opciones
- **THEN** recibe `202` con `job_id` y estado `queued`

#### Scenario: Token inválido
- **WHEN** una request no incluye el token de sesión
- **THEN** el servidor responde `401`

### Requirement: Cola de un solo job GPU

El servidor MUST ejecutar un job a la vez y MUST informar la posición de los
jobs en espera sin arrancar inferencias en paralelo.

#### Scenario: Segundo job
- **WHEN** llega un job mientras otro corre
- **THEN** queda `queued` con `queue_position` mayor a cero y se ejecuta después

### Requirement: Progreso por SSE

El servidor MUST emitir eventos con `stage`, `pct`, `eta_s`, `elapsed_s` y
`message` mientras corre el job, y MUST cerrar el stream al terminar, fallar o
cancelarse.

#### Scenario: Progreso de etapa
- **WHEN** el cliente se conecta a `/events`
- **THEN** recibe eventos con el porcentaje global y la etapa actual hasta el
  estado final

### Requirement: Cancelación cooperativa

El servidor MUST permitir cancelar y MUST detener el job entre etapas o
cascadas, informando `cancelled` y conservando lo ya escrito.

#### Scenario: Cancelar en cascada
- **WHEN** el usuario cancela durante la cascada
- **THEN** el job termina como `cancelled` y no se inicia otra pasada

### Requirement: Entrega de archivos

El servidor MUST servir los WAV resultantes con soporte de Range para
reproducción y MUST permitir descargar todo como ZIP.

#### Scenario: Player de audio
- **WHEN** el cliente pide `/file/Tema_noguitar.wav`
- **THEN** recibe el WAV con `Accept-Ranges` para hacer seek
