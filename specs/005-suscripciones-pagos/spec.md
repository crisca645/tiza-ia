# Especificación de funcionalidad: Suscripciones y pagos

**Feature Branch**: N/A (sin rama)

**Creada**: 2026-12-03

**Estado**: Borrador

**Entrada**: Ofrecer dos planes mensuales colombianos mediante PayU; permitir elegir un plan, completar el pago externo y volver con un resultado claro; activar el acceso solo tras verificar una confirmación auténtica del proveedor; impedir el doble procesamiento de confirmaciones; controlar el acceso a consultas con IA según la suscripción; registrar resultados sin datos financieros sensibles y documentar pruebas locales.

## Escenarios de usuario y pruebas *(obligatorio)*

### Historia de usuario 1: Elegir un plan y realizar el pago (Prioridad: P1)

Como usuario autenticado, quiero elegir entre los planes Básico y Avanzado y completar el pago en PayU, para obtener el nivel de acceso que corresponde a mi compra.

**Por qué esta prioridad**: La selección de un plan y el inicio de pago son el recorrido principal para convertir a un usuario en suscriptor.

**Prueba independiente**: Con una respuesta simulada de PayU, comprobar que el catálogo muestra ambos planes con su precio mensual correcto, que el usuario puede iniciar el pago y regresar a Tiza.ia, y que iniciar el proceso no activa una suscripción.

**Escenarios de aceptación**:

1. **Dado** un usuario autenticado que consulta los planes, **cuando** revisa el catálogo, **entonces** ve Básico por $20.000 COP al mes y Avanzado por $100.000 COP al mes.
2. **Dado** un usuario autenticado que elige un plan, **cuando** inicia el pago, **entonces** Tiza.ia lo dirige a PayU con el plan y el valor correctos, registra el intento como pendiente y no habilita acceso por el solo hecho de iniciar el flujo.
3. **Dado** un usuario no autenticado que intenta iniciar un pago, **cuando** solicita iniciar el proceso de pago externo, **entonces** Tiza.ia exige iniciar sesión antes de asociar el intento con una cuenta.
4. **Dado** un usuario que regresa desde PayU antes de que exista una confirmación verificable, **cuando** consulta el resultado, **entonces** ve que el pago está pendiente de confirmación y su acceso no cambia.

---

### Historia de usuario 2: Aplicar solo confirmaciones auténticas (Prioridad: P1)

Como responsable de la plataforma, quiero que cada resultado de pago se acepte únicamente tras verificar la confirmación de PayU, para evitar activar suscripciones por información falsa, incompleta o repetida.

**Por qué esta prioridad**: La confiabilidad de los estados financieros determina quién recibe acceso y evita habilitaciones indebidas o extensiones duplicadas.

**Prueba independiente**: Simular confirmaciones auténticas aprobadas, rechazadas, canceladas y pendientes; además, enviar resultados falsos desde el navegador y confirmaciones duplicadas, y comprobar que la suscripción solo cambia ante una confirmación válida y una sola vez.

**Escenarios de aceptación**:

1. **Dado** un intento pendiente y una confirmación auténtica de pago aprobado que coincide con la cuenta, el plan, el valor y la moneda, **cuando** Tiza.ia la verifica, **entonces** registra el pago como aprobado y concede el periodo de suscripción correspondiente.
2. **Dado** un intento pendiente y una confirmación auténtica de pago rechazado o cancelado, **cuando** Tiza.ia la verifica, **entonces** muestra ese resultado y no crea ni extiende una suscripción.
3. **Dado** un intento pendiente y una confirmación auténtica que indica que el resultado sigue pendiente, **cuando** Tiza.ia la verifica, **entonces** conserva el estado pendiente y no concede acceso nuevo.
4. **Dado** un navegador que regresa indicando que el pago fue aprobado, **cuando** no existe confirmación auténtica del proveedor, **entonces** Tiza.ia no activa ni extiende la suscripción y muestra el pago como pendiente de confirmación.
5. **Dado** que una misma confirmación auténtica se recibe más de una vez, **cuando** Tiza.ia procesa las repeticiones, **entonces** mantiene un único resultado y no duplica el periodo de suscripción.

---

### Historia de usuario 3: Usar las consultas según el plan vigente (Prioridad: P1)

Como suscriptor, quiero que mi acceso a las consultas jurídicas con IA corresponda a mi plan y a su vigencia, para saber cuándo puedo usar el servicio y qué nivel tengo contratado.

**Por qué esta prioridad**: El pago solo aporta valor si el acceso refleja de manera consistente una suscripción vigente y el nivel adquirido.

**Prueba independiente**: Comprobar el acceso de cuentas sin suscripción, con pago pendiente, con suscripción activa y con periodo vencido; verificar además que el nivel Avanzado se reconoce como plan sin habilitar funciones fuera del alcance.

**Escenarios de aceptación**:

1. **Dado** un usuario autenticado con suscripción activa y permisos vigentes, **cuando** usa las consultas, **entonces** puede acceder al nivel contratado.
2. **Dado** un usuario sin suscripción activa, con un pago pendiente, rechazado o cancelado, **cuando** intenta usar las consultas, **entonces** Tiza.ia deniega el acceso y le informa que necesita una suscripción vigente.
3. **Dado** un periodo de suscripción vencido, **cuando** el usuario intenta usar las consultas, **entonces** Tiza.ia restringe el acceso hasta que exista una nueva aprobación válida.
4. **Dado** un registro de pago o un error durante el proceso, **cuando** Tiza.ia informa o registra el resultado, **entonces** omite números de tarjeta, códigos de seguridad, datos bancarios, credenciales y contenido financiero sensible.
5. **Dado** el entorno local de pruebas, **cuando** el equipo sigue la guía de validación, **entonces** puede comprobar pagos aprobados, rechazados, cancelados y pendientes sin realizar cargos reales.

---

### Casos límite

- No se puede verificar la autenticidad de una confirmación: se rechaza, no altera el pago ni la suscripción y no expone el contenido recibido.
- El valor, la moneda, el plan, la cuenta o la referencia de la confirmación no coinciden con el intento registrado: no se concede acceso y se deja una señal operativa segura.
- El usuario modifica el precio, el plan o el resultado en el navegador: Tiza.ia conserva los datos del plan elegido en su catálogo y no confía en ese cambio.
- Una confirmación pendiente llega antes que una confirmación final válida: el intento permanece pendiente hasta que se verifique el resultado final.
- Una confirmación duplicada llega después de que el periodo ya fue concedido: no se vuelve a extender la suscripción.
- El usuario abandona el proceso de pago externo o cierra la ventana: el acceso no cambia; sin resultado auténtico del proveedor, el intento permanece pendiente.
- Una suscripción anterior sigue vigente mientras se tramita una renovación que es rechazada, cancelada o queda pendiente: conserva el acceso ya pagado hasta su vencimiento, pero no recibe una extensión.
- El usuario regresa sin una sesión autenticada vigente: Tiza.ia solicita iniciar sesión y solo muestra el resultado asociado a esa misma cuenta.
- PayU no está disponible o no puede verificarse una confirmación: el pago no se considera aprobado y no se concede acceso nuevo.

## Requisitos *(obligatorio)*

### Requisitos funcionales

- **FR-001**: Tiza.ia debe ofrecer exactamente los planes mensuales Básico, con precio de $20.000 COP, y Avanzado, con precio de $100.000 COP.
- **FR-002**: Tiza.ia debe permitir que solo un usuario autenticado inicie un pago para su propia cuenta.
- **FR-003**: Tiza.ia debe presentar el plan y el valor seleccionados desde su catálogo vigente; no debe aceptar el precio o el plan enviados por el navegador como autoridad para cobrar o conceder acceso.
- **FR-004**: Tiza.ia debe dirigir al usuario a PayU para completar el pago y permitirle regresar a Tiza.ia con un resultado comprensible.
- **FR-005**: Tiza.ia debe distinguir el resultado del intento de pago —pendiente, aprobado, rechazado o cancelado— de la vigencia de la suscripción del usuario.
- **FR-006**: Tiza.ia debe cambiar el resultado financiero confirmado y conceder, renovar o cambiar una suscripción únicamente después de verificar la autenticidad y coherencia de la confirmación del proveedor.
- **FR-007**: La información de estado que provenga únicamente del navegador no debe aprobar, rechazar, cancelar, renovar ni activar una suscripción.
- **FR-008**: Si todavía no hay una confirmación auténtica verificable, Tiza.ia debe mostrar el pago como pendiente de confirmación y no debe conceder acceso nuevo.
- **FR-009**: Una confirmación aprobada y verificada debe conceder el plan comprado durante un periodo mensual; una confirmación rechazada, cancelada o pendiente no debe activar ni extender ese periodo.
- **FR-010**: Tiza.ia debe reconocer las confirmaciones auténticas repetidas y evitar que creen un pago duplicado o concedan o extiendan más de una vez el mismo periodo.
- **FR-011**: Tiza.ia debe conservar el acceso ya pagado hasta su vencimiento cuando un nuevo intento de pago se rechace, cancele o siga pendiente.
- **FR-012**: El acceso a las consultas con IA debe requerir autenticación, los permisos existentes y una suscripción activa; un plan vencido o inexistente debe impedir nuevas consultas.
- **FR-015**: Tiza.ia debe mostrar a la persona autenticada su plan vigente, su fecha de vencimiento, los días restantes y el plan siguiente si hay uno programado, y avisar en la página de consultas cuando falten 7 días o menos para vencer sin un periodo siguiente que lo cubra.
- **FR-016**: Un plan de mayor precio comprado durante un periodo vigente debe empezar de inmediato; la renovación del mismo plan o un plan de menor precio debe empezar al terminar el periodo en curso.
- **FR-013**: Tiza.ia debe asociar cada resultado de pago y cada periodo de suscripción a la cuenta propietaria, sin permitir que otra cuenta vea o use ese estado como propio.
- **FR-014**: Tiza.ia debe registrar la información mínima necesaria para identificar el intento y su resultado, detectar confirmaciones repetidas y explicar el acceso otorgado; los registros y mensajes deben omitir datos sensibles.
- **FR-015**: Tiza.ia no debe guardar números completos de tarjeta, códigos de seguridad, credenciales bancarias ni otros datos de pago que el proveedor procesa en sus propios canales.
- **FR-016**: En esta versión, el plan Avanzado debe poder seleccionarse, pagarse y reconocerse como nivel de suscripción, aunque sus funciones diferenciadoras no estén disponibles.
- **FR-017**: La documentación debe describir cómo validar localmente pagos aprobados, rechazados, cancelados y pendientes sin efectuar cargos reales ni requerir datos financieros reales.

### Fuera del alcance

- Crear una pasarela propia, almacenar números de tarjeta o códigos de seguridad, gestionar credenciales bancarias o construir un sistema contable.
- Integrar proveedores de pago adicionales a PayU en esta versión.
- Renovación automática, cobros recurrentes, prorrateos, reembolsos, cupones, descuentos, facturación avanzada o cancelación comercial de una suscripción vigente.
- Habilitar búsqueda sobre documentos propios, generación de resoluciones u otras funciones que diferenciarían el plan Avanzado.
- Definir tecnologías, bibliotecas, protocolos de confirmación o detalles internos de implementación.

### Entidades clave

- **Plan**: Nivel ofrecido a un usuario, con nombre, precio en COP y periodo mensual. En esta versión existen Básico y Avanzado.
- **Intento de pago**: Elección de un plan y solicitud de pago asociada a una cuenta; conserva un estado pendiente, aprobado, rechazado o cancelado y una referencia que permite reconocer repeticiones.
- **Confirmación del proveedor**: Resultado comunicado por PayU cuya autenticidad, cuenta, referencia, plan, valor y moneda deben verificarse antes de afectar una suscripción.
- **Suscripción**: Derecho de acceso de una cuenta a un plan durante un periodo mensual pagado y vigente; no se activa por iniciar un pago o regresar desde el navegador.

## Criterios de éxito *(obligatorio)*

### Resultados medibles

- **SC-001**: En el 100 % de las pruebas del catálogo, los planes y precios se muestran como Básico — $20.000 COP/mes y Avanzado — $100.000 COP/mes.
- **SC-002**: En el 100 % de los casos de prueba de confirmación auténtica, los resultados aprobado, rechazado, cancelado y pendiente se reflejan correctamente en el intento de pago.
- **SC-003**: En el 100 % de las pruebas con confirmaciones duplicadas, se registra como máximo una concesión o extensión del periodo asociado al mismo pago.
- **SC-004**: El 100 % de las pruebas con estado de aprobación falsificado desde el navegador deja intacta la suscripción y no habilita consultas sin un pago confirmado.
- **SC-005**: Ninguna prueba de registros, respuestas o almacenamiento de Tiza.ia encuentra números de tarjeta, códigos de seguridad o credenciales bancarias.
- **SC-006**: El equipo puede completar y documentar pruebas locales de los cuatro resultados de pago sin cargos reales.
- **SC-007**: En todas las pruebas de acceso, las consultas están disponibles únicamente para cuentas autenticadas con permisos existentes y una suscripción activa.

## Supuestos

- Los precios indicados son finales para este alcance y se expresan en pesos colombianos (COP); no se agregan impuestos, tarifas o descuentos en la experiencia descrita.
- Cada pago aprobado cubre un periodo mensual. No se realizan cobros automáticos; cada renovación requiere una nueva compra aprobada.
- Una cuenta tiene un único plan vigente. Si renueva el mismo plan o compra uno de menor precio mientras mantiene un periodo pagado, la compra empieza al terminar ese periodo y no elimina tiempo ya pagado. Si compra un plan de mayor precio (mejora), empieza de inmediato y reemplaza el tiempo restante del plan en curso, sin prorrateo ni reembolso (decisión de diciembre de 2026, que sustituye a la regla anterior de aplicar siempre al siguiente periodo).
- El acceso depende de las fechas del periodo (inicio y fin), no del estado almacenado: un periodo programado concede acceso cuando llega su fecha de inicio. No hay periodo de gracia: al vencer el último periodo, el acceso se restringe (FR-012).
- Un pago rechazado, cancelado o pendiente no crea una suscripción ni extiende una existente. Si ya hay un periodo activo, se conserva hasta su vencimiento.
- El resultado **Cancelado** se considera final solo cuando una confirmación auténtica del proveedor lo establece. Abandonar el proceso de pago externo o regresar con un indicador del navegador no confirma una cancelación financiera.
- Las cuentas existentes no reciben una suscripción pagada automáticamente; el acceso futuro a consultas requiere un periodo concedido por un pago aprobado y verificado.
- PayU ofrece un entorno o mecanismo de pruebas que permite validar los cuatro resultados localmente sin cargos reales. Las instrucciones de validación usarán datos de prueba y no credenciales de producción.
- El plan Avanzado se habilita como nivel de suscripción, pero sus funciones exclusivas, como búsqueda sobre documentos propios o generación de resoluciones, se desarrollarán por separado.
- Los estados de reembolso, reverso, contracargo, pausa y cancelación comercial de una suscripción no se gestionan en esta versión.
