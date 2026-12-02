# Feature Specification: Núcleo de consultas jurídicas con IA

**Feature Branch**: `N/A (sin rama de feature)`

**Created**: 2026-12-02

**Status**: Draft

**Input**: RF-01, RF-02 y RF-03 de `docs/00-requerimientos-y-stack.md`, acotados a la consulta jurídica generativa y su contexto conversacional.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consultar y dar seguimiento a un caso jurídico (Priority: P1)

Como rector o directivo docente, quiero enviar una consulta jurídica relacionada con el ámbito educativo y continuar la conversación con preguntas sobre el mismo caso, para recibir orientación de una inteligencia artificial generativa sin perder el contexto de la conversación activa.

**Why this priority**: Es el flujo central de la funcionalidad y permite obtener valor desde la primera consulta.

**Independent Test**: Enviar una consulta no vacía, recibir y ver una respuesta y luego enviar una pregunta de seguimiento; comprobar que el seguimiento conserva el contexto de ese caso.

**Acceptance Scenarios**:

1. **Given** una conversación activa y una consulta no vacía, **When** el usuario la envía, **Then** el sistema muestra que está procesándola y la remite al servicio externo de inteligencia artificial generativa.
2. **Given** que el servicio externo devuelve una respuesta, **When** termina el procesamiento, **Then** el sistema muestra la consulta y su respuesta dentro de la conversación activa.
3. **Given** una consulta y su respuesta previas en la conversación activa, **When** el usuario envía una pregunta de seguimiento, **Then** el servicio recibe el contexto previo de esa conversación y la respuesta se muestra en ella.
4. **Given** una conversación distinta, **When** el usuario inicia una consulta en ella, **Then** su contexto no incluye mensajes de otras conversaciones.
5. **Given** que el campo de consulta está vacío o solo contiene espacios, **When** el usuario intenta enviarlo, **Then** el sistema muestra un mensaje claro para escribir una consulta y no la remite al servicio externo.
6. **Given** que el servicio tarda más de 10 segundos en responder, **When** la consulta continúa pendiente, **Then** el sistema informa que el procesamiento sigue en curso y mantiene visible el estado de espera.
7. **Given** que el servicio externo falla o no entrega una respuesta utilizable, **When** el sistema detecta el error, **Then** muestra un mensaje claro de que no pudo obtenerse la respuesta y permite volver a intentarlo sin perder el texto de la consulta.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema DEBE permitir que un rector o directivo docente escriba y envíe una consulta jurídica relacionada con el ámbito educativo. (RF-01)
- **FR-002**: El sistema DEBE rechazar consultas vacías o compuestas únicamente por espacios, informar al usuario cómo corregirlas y no enviarlas al servicio externo.
- **FR-003**: El sistema DEBE remitir cada consulta válida a un servicio externo de inteligencia artificial generativa y mostrar en pantalla la respuesta recibida. (RF-02)
- **FR-004**: El sistema DEBE indicar que una consulta está en procesamiento; si sigue pendiente después de 10 segundos, DEBE comunicar que continúa procesándose.
- **FR-005**: Si el servicio falla o no proporciona una respuesta utilizable, el sistema DEBE mostrar un mensaje comprensible y permitir reintentar conservando el texto de la consulta.
- **FR-006**: El sistema DEBE mantener el contexto de los mensajes dentro de su conversación activa y excluir del contexto los mensajes de cualquier otra conversación. (RF-03)
- **FR-007**: El sistema DEBE mostrar consultas y respuestas en el orden en que ocurren dentro de su conversación.

### Key Entities *(include if feature involves data)*

- **Conversación activa**: Intercambio temporal de consultas, respuestas y preguntas de seguimiento sobre un caso; mantiene un contexto independiente mientras está activa, sin constituir historial persistente asociado a una cuenta.
- **Mensaje**: Consulta del usuario o respuesta del servicio generativo que forma parte de una conversación y de su secuencia contextual.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El 100% de las consultas vacías o compuestas solo por espacios se detiene antes de contactar al servicio externo y recibe un mensaje correctivo.
- **SC-002**: El estado de procesamiento se presenta dentro de 1 segundo desde el envío de una consulta válida.
- **SC-003**: El 100% de las respuestas recibidas correctamente se muestra en la conversación correspondiente dentro de 2 segundos desde su recepción.
- **SC-004**: En pruebas de conversaciones separadas, el 100% de las consultas de seguimiento conserva el contexto de su conversación y excluye mensajes de otras conversaciones.
- **SC-005**: Ante una demora superior a 10 segundos o un fallo del servicio, el usuario recibe el mensaje correspondiente; tras un fallo, puede reintentar sin volver a escribir la consulta.

## Assumptions

- El servicio externo está disponible como dependencia de esta funcionalidad; sus tiempos de generación pueden variar y no se garantizan.
- El contexto se conserva solo mientras la conversación está activa; no se guarda un historial asociado a usuarios ni se garantiza su recuperación al salir o recargar.
- Esta funcionalidad no requiere inicio de sesión ni gestión de usuarios.
- Las consultas de este alcance no deben incluir datos personales ni contenido jurídico sensible identificable. La protección/cifrado de esa información queda fuera de esta funcionalidad y debe resolverse antes de admitirla.
- Se excluyen el historial persistente por usuario, el diseño visual de marca, los pagos y la implementación de cifrado.
- La especificación define el comportamiento esperado sin elegir proveedores, tecnologías ni frameworks.
