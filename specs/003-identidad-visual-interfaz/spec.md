# Feature Specification: Identidad visual y maquetación de la interfaz

**Feature Branch**: `N/A (sin rama de feature)`

**Created**: 2026-12-02

**Status**: Draft

**Input**: RF-10 y RF-11 de `docs/00-requerimientos-y-stack.md` y el caso de negocio de la épica 2, “Maquetación del frontend”. Aplicar la identidad visual de Tiza.ia a las pantallas existentes, conservar la arquitectura de información y facilitar su uso en computador y celular. Se excluyen pagos, cifrado, nuevas funciones y cambios en la lógica del servidor.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consultar con una interfaz de marca consistente (Priority: P1)

Como usuario suscriptor, quiero reconocer la identidad de Tiza.ia y distinguir claramente el área de consulta de su conversación, para formular y revisar consultas jurídicas con facilidad.

**Why this priority**: La consulta es la actividad principal de la plataforma y concentra el área de trabajo, el envío y el historial de la conversación.

**Independent Test**: Abrir la pantalla de consulta en computador y celular; verificar la identidad visual, la distribución central de la consulta y el acceso visible al historial, y completar una consulta con la interacción existente.

**Acceptance Scenarios**:

1. **Given** que una persona autenticada abre la pantalla de consulta en computador, **When** la interfaz termina de mostrarse, **Then** encuentra el logotipo en la cabecera, fondos verdes oscuros, títulos en Poppins, texto en DM Sans, botones verdes con texto blanco y la consulta central junto al envío y el panel de historial (FR-001 a FR-005, FR-008).
2. **Given** que la misma pantalla se abre en un celular, **When** la persona consulta o revisa la conversación, **Then** la consulta, el botón de envío y el historial se mantienen legibles, accesibles y en un orden claro, sin requerir desplazamiento horizontal (FR-005, FR-006).
3. **Given** que la conversación contiene una pregunta o respuesta extensa, **When** se muestra en el historial, **Then** el texto permanece legible y no oculta ni desplaza fuera de vista los controles necesarios para continuar (FR-006, FR-008).

---

### User Story 2 - Reconocer el acceso y el perfil de Tiza.ia (Priority: P2)

Como usuario o administrador, quiero reconocer la misma identidad visual al iniciar sesión, acceder a la plataforma y consultar mi perfil, para orientarme sin confundir las pantallas de cuenta con las de consulta.

**Why this priority**: Una presentación coherente facilita el acceso y la navegación entre las pantallas existentes, sin alterar la autenticación ni los permisos.

**Independent Test**: Recorrer las pantallas propias de Tiza.ia relacionadas con el acceso y el perfil; confirmar que conservan las mismas señales de marca, que sus controles se distinguen y que las acciones existentes continúan disponibles.

**Acceptance Scenarios**:

1. **Given** que una persona llega a la pantalla de acceso de Tiza.ia, **When** elige iniciar sesión, **Then** identifica claramente la marca y la acción para continuar, y se mantiene el flujo de autenticación existente (FR-001 a FR-004, FR-007, FR-010).
2. **Given** que una persona autenticada abre su perfil, **When** revisa o guarda la información disponible, **Then** encuentra una presentación coherente con la consulta y una navegación clara para regresar a ella (FR-001 a FR-004, FR-007, FR-010).
3. **Given** que la cuenta es de suscriptor o administrador, **When** navega por las pantallas de Tiza.ia, **Then** la presentación visual es coherente y no concede ni retira permisos por efecto del diseño (FR-007, FR-010).

---

### User Story 3 - Comprender los estados de espera y los errores (Priority: P2)

Como usuario, quiero distinguir los mensajes de espera, confirmación y error, para saber si mi consulta sigue procesándose y qué puedo hacer si no se completa.

**Why this priority**: La retroalimentación clara evita confusiones durante una operación demorada o fallida y complementa las pantallas principales sin cambiar su comportamiento.

**Independent Test**: Recorrer los estados existentes de espera y error en consulta, acceso y perfil; verificar que cada estado se distingue visualmente, se entiende y conserva las acciones disponibles.

**Acceptance Scenarios**:

1. **Given** que una consulta está pendiente, **When** se muestra el aviso de espera inicial o el aviso de espera prolongada existente, **Then** ambos se distinguen del contenido normal, se leen con claridad y no ocultan el campo ni el botón de envío (FR-009, FR-010).
2. **Given** que falla una consulta, el acceso o el guardado del perfil, **When** aparece el mensaje de error existente, **Then** el mensaje es visible, indica el siguiente paso disponible y mantiene el texto de consulta para un posible reintento (FR-009, FR-010).
3. **Given** que una operación termina correctamente, **When** se presenta su confirmación, **Then** esta se distingue del estado de espera y del error sin cambiar el resultado funcional de la operación (FR-009, FR-010).

---

### Edge Cases

- En un ancho reducido, el área de consulta y el historial se disponen en una secuencia fácil de seguir; ningún control esencial queda inaccesible ni aparece desplazamiento horizontal.
- Una consulta, una respuesta o un mensaje de error extensos no deben romper la distribución ni reducir la legibilidad.
- Los botones deshabilitados, el foco de navegación y otros estados interactivos conservan contraste suficiente para poder identificarse.
- Si el archivo del logotipo no se puede mostrar, el nombre de Tiza.ia continúa identificable mediante una alternativa textual.
- La pantalla de identidad del proveedor externo puede tener una apariencia distinta; la interfaz propia de Tiza.ia mantiene su identidad antes de salir y al regresar.
- Si el historial de la conversación activa todavía no contiene mensajes, el panel conserva una presentación ordenada y no parece una falla.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: La interfaz propia de Tiza.ia MUST usar una identidad visual consistente, inspirada en un pizarrón escolar, con superficies en tonalidades verdes oscuras.
- **FR-002**: La cabecera de las pantallas propias de Tiza.ia MUST mostrar el logotipo oficial disponible en `assets/tiza_logo.jpeg` y permitir identificar la marca.
- **FR-003**: Los títulos MUST presentarse con tipografía Poppins y los textos de lectura e interacción con tipografía DM Sans.
- **FR-004**: Los botones principales MUST usar tonalidades verdes con texto blanco; sus estados interactivos deben conservar legibilidad y contraste.
- **FR-005**: La pantalla de consulta MUST conservar la consulta en el área central, el botón de envío asociado y un panel visible de historial de la conversación.
- **FR-006**: La distribución MUST adaptarse a computador y celular, mantener una jerarquía clara y permitir usar los controles y leer el contenido sin desplazamiento horizontal.
- **FR-007**: Las pantallas existentes de inicio de sesión, acceso y perfil MUST compartir la identidad visual y mantener claras las acciones y la navegación entre ellas.
- **FR-008**: El historial de la conversación MUST conservar el orden y distinguir visualmente las intervenciones existentes, sin perder legibilidad en mensajes extensos.
- **FR-009**: Los mensajes existentes de espera, confirmación y error MUST ser visualmente distinguibles, legibles y coherentes con la identidad visual; los errores deben dejar claro el siguiente paso disponible.
- **FR-010**: La actualización visual MUST conservar los flujos, permisos y comportamiento existentes. No debe incorporar pagos, cifrado, nuevas funciones ni cambios en la lógica del servidor.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El 100 % de las pantallas propias incluidas —acceso, consulta, perfil e historial— y de los estados de espera y error usa los elementos visuales definidos en FR-001 a FR-004.
- **SC-002**: En anchos de pantalla de 360 px y 1280 px, una persona puede localizar y usar la consulta, el envío, el historial y la navegación del perfil sin desplazamiento horizontal ni ampliación manual.
- **SC-003**: El texto normal alcanza una relación de contraste mínima de 4.5:1 y el texto grande o elementos gráficos esenciales una relación mínima de 3:1 respecto a su fondo.
- **SC-004**: En una prueba moderada con cinco personas del público objetivo, al menos cuatro identifican el botón de envío y el historial en menos de 30 segundos, sin ayuda.
- **SC-005**: En todos los casos de error de interfaz probados, el mensaje se puede leer y el texto de consulta ingresado permanece disponible para reintentar.

## Assumptions

- El logotipo referido por el usuario está disponible en `assets/tiza_logo.jpeg` y es el recurso visual aprobado para esta funcionalidad.
- No se proporcionaron códigos de color exactos; se elegirán tonalidades verdes que representen el concepto de pizarrón y cumplan los mínimos de contraste de SC-003.
- La identidad se aplica a las pantallas controladas por Tiza.ia. La pantalla de autenticación alojada por el proveedor externo conserva la apariencia que este permita; no se modificará su funcionamiento.
- El panel de historial corresponde a los mensajes de la conversación activa que ya presenta la interfaz. Esta funcionalidad no agrega navegación, búsqueda ni recuperación de conversaciones anteriores.
- En celular, la consulta y el historial se presentan en una secuencia vertical clara, manteniendo visibles las acciones principales.
- La épica deja pendientes sus metas de usabilidad; SC-004 es una meta inicial propuesta para validar la navegación y podrá revisarse antes de la aceptación final.
- Los roles existentes de suscriptor y administrador comparten la presentación visual; sus permisos y contenidos autorizados no cambian.
