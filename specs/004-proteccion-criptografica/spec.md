# Feature Specification: Protección criptográfica de la información

**Feature Branch**: `N/A (sin rama de feature)`

**Created**: 2026-12-03

**Status**: Draft

**Input**: Proteger consultas, respuestas de conversaciones, datos del perfil institucional y otros datos sensibles que Tiza.ia almacene; permitir su recuperación autorizada sin exponerlos a otros usuarios; proteger las comunicaciones al publicar; evitar filtraciones en registros y errores; y tratar con seguridad los datos que ya existen.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consultar información protegida de forma autorizada (Priority: P1)

Como usuario autenticado, quiero consultar mis conversaciones y los datos de mi perfil institucional desde Tiza.ia, para continuar usando la plataforma sin que otra persona pueda leer esa información directamente desde el almacenamiento o desde mi cuenta.

**Why this priority**: Las consultas jurídicas, sus respuestas y los datos institucionales pueden contener información confidencial. Su protección y recuperación correcta son el propósito central de esta funcionalidad.

**Independent Test**: Guardar contenido sensible de prueba y comprobar que no se entiende al inspeccionar directamente su representación almacenada, que el usuario propietario lo recupera íntegro desde la aplicación y que otro usuario o una persona no autenticada no obtiene su contenido.

**Acceptance Scenarios**:

1. **Given** que una conversación contiene una consulta y una respuesta almacenadas, **When** una persona autorizada inspecciona el registro fuera del flujo de recuperación de Tiza.ia, **Then** no puede leer el contenido original, y el propietario autenticado sí puede verlo desde la aplicación (RF-14, RF-15).
2. **Given** que una persona autenticada es propietaria de una conversación o de los datos institucionales, **When** los consulta desde Tiza.ia, **Then** recibe el contenido íntegro y legible que tiene permiso para ver (RF-15, RNF-04).
3. **Given** que una persona no autenticada o un usuario distinto intenta acceder a esa conversación o perfil, **When** solicita el contenido, **Then** el sistema deniega el acceso y no revela texto protegido ni una vista parcial de este (RF-15, RNF-04).

---

### User Story 2 - Proteger la información que ya estaba almacenada (Priority: P1)

Como responsable de la plataforma, quiero que la información sensible existente quede protegida al habilitar esta funcionalidad, para no dejar expuestos los datos creados antes del cambio.

**Why this priority**: Proteger solo la información nueva dejaría vulnerables las conversaciones y los datos institucionales que ya existen, incluida la información de desarrollo que debe tratarse explícitamente.

**Independent Test**: Preparar registros anteriores en su formato vigente y comprobar que, al completar la transición, todos los datos sensibles quedan protegidos y siguen siendo recuperables por sus propietarios; verificar también que una transición incompleta no entrega datos en texto legible.

**Acceptance Scenarios**:

1. **Given** que existen conversaciones o perfiles sensibles creados antes de activar la protección, **When** se completa la transición, **Then** sus datos quedan protegidos y el propietario autorizado conserva acceso a su contenido (RF-14, RF-15).
2. **Given** que un registro anterior no puede protegerse por falta de una clave válida o por datos dañados, **When** se intenta utilizarlo, **Then** el sistema no lo sirve en texto legible ni lo declara protegido; presenta un error controlado y permite identificar que requiere atención operativa sin exponer su contenido.

---

### User Story 3 - Mantener protegidos los datos durante el uso publicado (Priority: P2)

Como usuario de Tiza.ia, quiero que mis datos sensibles viajen por una conexión segura y no aparezcan en registros ni mensajes de error, para reducir su exposición durante el uso normal o cuando ocurre una falla.

**Why this priority**: La protección del almacenamiento debe complementarse con comunicaciones seguras y con respuestas operativas que no reproduzcan datos confidenciales.

**Independent Test**: En un entorno publicado de prueba, verificar el comportamiento ante conexiones seguras y no seguras; provocar errores con texto identificable y comprobar que ni los mensajes mostrados ni los registros contienen ese texto, claves o respuestas sensibles.

**Acceptance Scenarios**:

1. **Given** que la plataforma está publicada y una solicitud contiene información sensible, **When** la persona accede por una conexión no segura, **Then** la solicitud es redirigida o rechazada antes de transmitir o mostrar información sensible (RNF-04).
2. **Given** que una operación con datos sensibles produce un error, **When** el sistema informa el fallo y registra el evento, **Then** comunica un mensaje seguro y no incluye consultas, respuestas, datos institucionales ni claves.

### Edge Cases

- La clave necesaria para recuperar información no está disponible o no es válida: el sistema no debe devolver texto almacenado como alternativa.
- Un registro existente no puede procesarse durante la transición: debe permanecer inaccesible en texto legible y generar una señal operativa sin incluir el contenido.
- Un usuario autenticado conoce el identificador de una conversación ajena: conocerlo no concede acceso a su contenido.
- Una solicitud no autenticada intenta abrir una página, historial o respuesta protegida: no debe recibir datos parciales ni fragmentos de contenido.
- Una excepción ocurre después de recibir una consulta sensible: los mensajes y registros del fallo no deben reproducir la solicitud, la respuesta ni una clave.
- Se intenta usar la plataforma publicada mediante una conexión no segura: no se debe transmitir información sensible por ese canal.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Tiza.ia MUST identificar como información sensible el texto de las consultas y respuestas de las conversaciones, los datos institucionales guardados en el perfil y cualquier documento o imagen sensible que ya almacene.
- **FR-002**: Tiza.ia MUST proteger la información sensible antes de guardarla, de modo que la inspección directa del almacenamiento no permita leer su contenido original.
- **FR-003**: Tiza.ia MUST permitir que la aplicación recupere información protegida solo después de comprobar la autenticación y la autorización del usuario para ese recurso.
- **FR-004**: Tiza.ia MUST asegurar que un usuario únicamente pueda recuperar sus propios datos sensibles; las solicitudes de otra persona o de una persona no autenticada MUST ser denegadas sin revelar contenido protegido.
- **FR-005**: Las claves que protegen los datos MUST mantenerse fuera del código fuente y del repositorio, y su acceso MUST limitarse a los componentes y responsables operativos expresamente autorizados.
- **FR-006**: En los entornos publicados, Tiza.ia MUST transmitir información sensible únicamente mediante una conexión segura; el acceso por un canal no seguro MUST ser redirigido o rechazado antes de exponer dicha información.
- **FR-007**: Los registros operativos y mensajes de error MUST omitir el contenido de consultas, respuestas, datos institucionales, documentos e imágenes, así como las claves usadas para protegerlos.
- **FR-008**: La información sensible que ya exista antes de habilitar la protección MUST quedar protegida antes de ser servida desde la aplicación; si un registro no puede procesarse, MUST permanecer bloqueado frente a la entrega de texto legible y generar un aviso operativo sin datos sensibles.
- **FR-009**: La funcionalidad MUST contar con pruebas que demuestren que la inspección no autorizada del almacenamiento no obtiene el contenido legible, que el propietario sí puede recuperarlo y que otros usuarios no pueden hacerlo.
- **FR-010**: Si la aplicación no puede recuperar un dato protegido, MUST comunicar un error controlado sin mostrar el dato, la clave ni una respuesta interna sensible.

### Out of Scope

- Crear algoritmos criptográficos propios, implementar cifrado de extremo a extremo completo, construir infraestructura criptográfica empresarial o obtener certificaciones formales.
- Almacenar datos de tarjetas o pagos.
- Incorporar nuevas funciones de documentos adjuntos; la protección de documentos o imágenes aplica únicamente si esos datos ya están almacenados por Tiza.ia.
- Definir tecnologías, bibliotecas o proveedores criptográficos concretos.

### Key Entities *(include if feature involves data)*

- **Contenido sensible**: Consultas, respuestas, datos institucionales y, cuando existan, documentos o imágenes que deban permanecer confidenciales.
- **Clave de protección**: Secreto de uso restringido necesario para que la aplicación proteja y recupere el contenido autorizado.
- **Autorización de acceso**: Relación entre una persona autenticada y el contenido que tiene permitido consultar, conforme a la propiedad del recurso.
- **Registro sensible existente**: Contenido guardado antes de habilitar la protección y que debe quedar protegido antes de volver a servirse.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El 100 % de los campos sensibles de prueba resulta ilegible al inspeccionar directamente su representación almacenada; el propietario autorizado recupera el 100 % del contenido original desde la aplicación.
- **SC-002**: El 100 % de los intentos probados de acceso no autenticado o entre usuarios es denegado sin devolver contenido sensible ni fragmentos de este.
- **SC-003**: El 100 % de las solicitudes de prueba con información sensible en el entorno publicado usa una conexión segura; ninguna solicitud por un canal no seguro entrega información sensible.
- **SC-004**: En el 100 % de los errores probados, los mensajes mostrados y registros omiten cadenas centinela de consulta, respuesta, perfil y claves incluidas en los datos de prueba.
- **SC-005**: El 100 % de los registros sensibles existentes queda protegido y recuperable por su propietario después de la transición, o bloqueado y señalado para atención sin entregar su contenido legible.

## Assumptions

- Aunque la solicitud menciona RF-12 y RF-13, en `docs/00-requerimientos-y-stack.md` esos identificadores corresponden a suscripciones y pagos; los requisitos de confidencialidad y cifrado están identificados allí como RF-14 y RF-15. Esta especificación sigue el contenido aplicable de RF-14, RF-15, RNF-04 y la épica 3.
- La primera versión cubre consultas, respuestas y datos institucionales que Tiza.ia ya persiste; documentos e imágenes se incluyen solo si ya existe almacenamiento de esos elementos.
- La recuperación normal desde la aplicación corresponde al usuario autenticado propietario del recurso. Un rol administrativo, por sí solo, no concede acceso al contenido legible de conversaciones o perfiles ajenos.
- La información sensible válida ya existente se protege como parte de la transición, antes de permitir que la aplicación vuelva a servirla. Si no puede procesarse, se bloquea y se señala de forma segura en lugar de dejarla disponible en texto legible.
- La protección de comunicaciones seguras aplica a los entornos publicados; el trabajo no prescribe certificados, proveedores ni tecnologías concretas.
- La rotación de claves, el cifrado de extremo a extremo completo y los procedimientos empresariales de recuperación ante incidentes no forman parte de esta versión.
