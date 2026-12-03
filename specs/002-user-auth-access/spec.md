# Feature Specification: Gestión de usuarios y autenticación

**Feature Branch**: `N/A (sin rama de feature)`

**Created**: 2026-12-02

**Status**: Draft

**Input**: Caso de negocio de la épica 1 y RF-06 a RF-09 de `docs/00-requerimientos-y-stack.md`. La funcionalidad delega la identidad en un único proveedor externo, protege las consultas jurídicas existentes y aplica roles de usuario suscriptor y administrador.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Iniciar y cerrar sesión para consultar (Priority: P1)

Como rector o directivo docente, quiero iniciar sesión con el proveedor externo de identidad y cerrar mi sesión al terminar, para acceder de forma confiable a las consultas jurídicas con IA.

**Why this priority**: La autenticación es la puerta de entrada a las consultas y la base de las demás reglas de acceso.

**Independent Test**: Intentar entrar sin sesión, autenticarse con una identidad válida, abrir las consultas y cerrar sesión; comprobar que únicamente la sesión autenticada permite usar la funcionalidad.

**Acceptance Scenarios**:

1. **Given** una persona nueva sin cuenta, **When** completa el registro y sus datos básicos con el proveedor externo, **Then** obtiene una cuenta de usuario suscriptor sin entregar credenciales ni datos de pago a Tiza.ia.
2. **Given** una persona sin sesión, **When** intenta abrir o enviar una consulta jurídica, **Then** se le niega el acceso y no se procesa ni revela la consulta.
3. **Given** una persona que completa la autenticación con una identidad válida, **When** vuelve a Tiza.ia, **Then** puede acceder a las consultas permitidas por su rol sin volver a introducir sus credenciales en Tiza.ia.
4. **Given** que el proveedor rechaza la identidad, la prueba de identidad no es válida o la persona cancela el acceso, **When** intenta volver a Tiza.ia, **Then** permanece sin autenticar y no puede acceder a las consultas.
5. **Given** una sesión autenticada, **When** la persona cierra sesión, **Then** termina su sesión de Tiza.ia y el siguiente intento de acceder a una función protegida vuelve a requerir autenticación.

---

### User Story 2 - Usar las funciones permitidas por el rol (Priority: P1)

Como usuario suscriptor o administrador, quiero que mis permisos correspondan a mi rol y que se deniegue toda acción no autorizada, para que solo pueda realizar las funciones que me corresponden.

**Why this priority**: La autenticación por sí sola no determina qué puede hacer cada persona; la autorización limita las acciones después del inicio de sesión.

**Independent Test**: Probar las mismas acciones con una cuenta suscriptora, una administradora y una cuenta sin rol autorizado; comprobar los permisos y las denegaciones para cada perfil.

**Acceptance Scenarios**:

1. **Given** una persona con rol de usuario suscriptor activo, **When** utiliza las consultas jurídicas, **Then** puede iniciar y continuar sus propias conversaciones, pero no gestionar cuentas ni roles.
2. **Given** una persona con rol de administrador activo, **When** utiliza Tiza.ia, **Then** puede gestionar cuentas y asignaciones de roles, además de utilizar las consultas para sus propias conversaciones.
3. **Given** una persona autenticada sin rol autorizado o con la cuenta desactivada, **When** intenta realizar una acción protegida, **Then** se le deniega la acción sin alterar datos ni revelar información protegida.
4. **Given** un usuario suscriptor, **When** intenta asignarse permisos administrativos o realizar una acción reservada a administradores, **Then** el sistema deniega la acción.
5. **Given** que un administrador cambia o revoca un rol, **When** la cuenta realiza su siguiente acción protegida, **Then** se aplica el permiso actualizado y no se conservan privilegios revocados.

---

### User Story 3 - Mantener privadas las conversaciones propias (Priority: P1)

Como usuario autenticado, quiero que las conversaciones estén vinculadas a mi identidad y que solo yo pueda verlas o continuarlas, para mantener separados los casos de cada persona.

**Why this priority**: Las consultas pueden contener información confidencial; la separación entre usuarios es esencial incluso cuando ambos pertenecen a la misma institución.

**Independent Test**: Crear conversaciones con dos cuentas distintas y comprobar que cada una puede acceder a las propias, pero no puede ver ni continuar las de la otra, incluso si conoce su identificador.

**Acceptance Scenarios**:

1. **Given** una cuenta autenticada con conversaciones propias, **When** solicita ver o continuar una de ellas, **Then** recibe únicamente el contexto perteneciente a esa cuenta.
2. **Given** una conversación perteneciente a otra cuenta, **When** un usuario suscriptor o administrador intenta verla o continuarla, **Then** se deniega el acceso sin revelar su contenido ni confirmar datos privados de la otra cuenta.
3. **Given** dos cuentas de la misma institución, **When** cada una consulta sus conversaciones, **Then** ninguna obtiene las conversaciones de la otra por compartir institución.
4. **Given** que una persona cierra sesión, **When** vuelve a solicitar una conversación protegida, **Then** el sistema exige autenticación y no devuelve el contenido.

### Edge Cases

- El proveedor de identidad no responde o informa de un error: no se crea una sesión autenticada y se muestra una indicación comprensible para volver a intentar.
- La prueba de identidad está vencida, no corresponde a Tiza.ia o no puede validarse: se deniega el acceso.
- Una cuenta existente no tiene rol asignado o fue desactivada: no puede acceder a consultas ni funciones administrativas.
- Una persona pierde su rol administrativo mientras mantiene una sesión abierta: la siguiente acción administrativa se deniega.
- Un identificador de conversación es inexistente, inválido, vencido o pertenece a otra persona: no se devuelve su contenido.
- El cierre de sesión se completa mientras quedan páginas abiertas: las solicitudes posteriores a recursos protegidos se deniegan.
- El registro recibe una identidad que ya está vinculada a una cuenta: no crea una segunda cuenta accidentalmente.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema DEBE permitir que una persona cree una cuenta mediante el proveedor externo de identidad y complete los datos básicos de nombre e institución educativa necesarios para usar Tiza.ia. No debe solicitar ni guardar una contraseña propia.
- **FR-002**: El sistema DEBE permitir iniciar sesión mediante el proveedor externo de identidad y establecer una sesión de Tiza.ia solo después de comprobar que la identidad presentada es auténtica, vigente y destinada a este servicio.
- **FR-003**: El sistema DEBE denegar el inicio de sesión cuando el proveedor rechace la identidad, la validación falle, la prueba de identidad haya vencido o la persona cancele el proceso.
- **FR-004**: El sistema DEBE permitir cerrar sesión, finalizar la sesión de acceso a Tiza.ia e impedir que una solicitud posterior use la sesión ya cerrada.
- **FR-005**: El sistema DEBE exigir una sesión autenticada y una cuenta activa para acceder a las consultas jurídicas con IA, tanto al abrirlas como al enviar o continuar una consulta.
- **FR-006**: El sistema DEBE distinguir como mínimo los roles **usuario suscriptor** y **administrador**, con permisos diferentes y verificables.
- **FR-007**: El usuario suscriptor DEBE poder utilizar las consultas jurídicas existentes y acceder únicamente a sus propias conversaciones; NO DEBE poder gestionar cuentas ni roles.
- **FR-008**: El administrador DEBE poder gestionar la activación de cuentas y asignar o revocar roles; también puede usar las consultas, pero solo acceder a sus propias conversaciones.
- **FR-009**: El sistema DEBE impedir que una persona se asigne privilegios administrativos a sí misma. La ausencia de rol autorizado, la cuenta desactivada o la falta de permiso DEBE producir una denegación sin ejecutar la acción protegida.
- **FR-010**: El sistema DEBE comprobar la identidad, el estado de la cuenta y el permiso requerido en cada acción protegida; no debe confiar en permisos declarados únicamente por el cliente.
- **FR-011**: El sistema DEBE vincular cada conversación nueva a la identidad autenticada que la inicia y limitar toda operación disponible de listado, lectura o continuación a conversaciones de esa misma identidad.
- **FR-012**: El sistema DEBE denegar el acceso a una conversación ajena aunque quien la solicite esté autenticado, sea administrador o pertenezca a la misma institución; la denegación no debe revelar el contenido ni información privada sobre su propietario.
- **FR-013**: El sistema NO DEBE almacenar contraseñas propias ni solicitar o almacenar números de tarjeta o datos bancarios durante el registro.
- **FR-014**: Cuando una solicitud no esté autenticada o no tenga permiso, el sistema DEBE informar que el acceso fue denegado o que debe iniciar sesión, sin ejecutar consultas ni revelar datos protegidos.

### Key Entities

- **Cuenta de usuario**: Identidad reconocida por el proveedor externo, asociada al perfil mínimo que Tiza.ia necesita para distinguir a la persona y aplicar sus permisos.
- **Perfil**: Nombre e institución educativa vinculados a una cuenta. No contiene credenciales locales ni datos de pago.
- **Rol**: Conjunto de permisos asignado a una cuenta. Los roles iniciales son usuario suscriptor y administrador.
- **Sesión autenticada**: Estado temporal que permite reconocer una identidad verificada durante el uso de Tiza.ia y que deja de ser válida al cerrar sesión o al perder vigencia.
- **Conversación**: Intercambio de consultas y respuestas vinculado a una única identidad propietaria; sus mensajes y contexto no se comparten con otras cuentas.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El 100% de los intentos no autenticados de abrir, iniciar o continuar una consulta protegida se deniega antes de procesar la consulta o revelar una conversación.
- **SC-002**: El 100% de las identidades inválidas, vencidas, canceladas o asociadas a cuentas desactivadas queda sin acceso a las funciones protegidas.
- **SC-003**: En todas las pruebas de permisos, un usuario suscriptor puede usar consultas propias y no puede gestionar usuarios o roles; un administrador puede gestionar cuentas y roles, pero no leer conversaciones ajenas.
- **SC-004**: El 100% de los intentos de leer o continuar conversaciones de otra cuenta se deniega, incluso si ambas cuentas pertenecen a la misma institución o se conoce el identificador de la conversación.
- **SC-005**: Después de cerrar sesión o revocar un rol, el 100% de las solicitudes protegidas posteriores se evalúa sin conservar la sesión o el permiso revocado.
- **SC-006**: Una persona con identidad válida puede completar el acceso a las consultas sin volver a introducir en Tiza.ia las credenciales gestionadas por el proveedor externo.
- **SC-007**: El 100% de los nuevos registros completos obtiene el rol inicial de usuario suscriptor y no requiere entregar datos de pago a Tiza.ia.

## Assumptions

- La identidad se delega a un único proveedor externo ya seleccionado por el proyecto; esta especificación define el comportamiento sin fijar su marca ni protocolo.
- El registro crea una cuenta con rol de usuario suscriptor por defecto. Un administrador, o una persona de confianza durante la habilitación inicial, asigna el rol administrativo; el usuario no puede autoasignárselo.
- El proveedor gestiona las credenciales y el perfil de nombre e institución; Tiza.ia usa solo lo necesario para reconocer la identidad, aplicar permisos y asociar conversaciones. No se recopilan datos de pago ni se admiten casos con datos personales de terceros o contenido jurídico sensible. Las obligaciones generales del proyecto sobre protección de cualquier dato retenido siguen vigentes; esta funcionalidad no incorpora un mecanismo adicional de cifrado. Tiza.ia no ofrece recuperación de contraseña.
- El rol de usuario suscriptor describe permisos de acceso en esta funcionalidad y no implica cobro, plan pago ni validación de suscripción.
- El administrador puede administrar cuentas y roles, pero no obtiene una excepción al aislamiento de conversaciones.
- Solo las conversaciones iniciadas bajo una identidad autenticada quedan asociadas a esa cuenta. Las conversaciones anónimas previas no se reasignan automáticamente ni se vuelven accesibles por iniciar sesión.
- No se añade una experiencia nueva de historial persistente; se aplican las reglas de propiedad a las conversaciones que estén disponibles en las funciones existentes.
- Quedan fuera de esta funcionalidad los pagos y suscripciones, el cifrado, el diseño visual de marca, la recuperación de contraseña y los proveedores de identidad adicionales.
