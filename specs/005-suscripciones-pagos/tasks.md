# Tareas: Suscripciones y pagos PayU

**Entrada**: Documentos de diseño en `specs/005-suscripciones-pagos/`

**Prerequisitos**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/payment-flow.md` y `quickstart.md`

**Organización**: Verificación y preparación, base de modelos, fases por historia de usuario y cierre. Las tareas manuales del usuario quedan al final.

**Regla de pruebas**: Escribir y ejecutar las pruebas de Django antes de su implementación. Las pruebas deben fijar sus propios valores sintéticos con `override_settings` o con el entorno de la prueba, usar dobles de PayU y no depender de `.env` ni contactar PayU o Gemini. No ejecutar las tareas manuales como parte de las pruebas automatizadas.

## Fase 1: Verificación documental y preparación

**Propósito**: Confirmar primero los datos oficiales de PayU y preparar configuración y pruebas sin instalar ni ejecutar servicios externos.

- [X] T001 Verificar exclusivamente en la documentación oficial vigente de PayU la firma de confirmación, el estado de cancelación, el IVA, los datos obligatorios del comprador, el indicador sandbox y las URLs por ambiente; citar cada fuente y actualización comprobada en `specs/005-suscripciones-pagos/research.md`, y dejar expresamente pendiente cualquier punto que las fuentes no resuelvan, sin inferir valores.
- [X] T002 [P] Revisar `requirements.txt` contra `specs/005-suscripciones-pagos/plan.md` y `research.md`; conservar las dependencias actuales si la solución sigue usando `Decimal`, `hmac` y Django existentes, y no agregar SDK ni instalar paquetes sin una necesidad documentada.
- [X] T003 [P] Escribir primero pruebas de configuración PayU en `consultas/tests/test_payu_settings.py` que comprueben entorno sandbox seguro, rechazo de configuración ausente o inválida y aislamiento de valores mediante `override_settings`, sin leer `.env`.
- [X] T004 Implementar la configuración PayU en `config/settings.py` y las entradas vacías de credenciales/URLs en `.env.example` (`PAYU_MERCHANT_ID`, `PAYU_ACCOUNT_ID`, `PAYU_API_KEY`, `PAYU_CONFIRMATION_SECRET`, `PAYU_RESPONSE_URL`, `PAYU_CONFIRMATION_URL` y `PAYU_PRODUCTION_URL`), con `PAYU_ENV=sandbox`; exigir URL HTTPS explícita al seleccionar producción.

**Checkpoint**: Configuración documentada, con pruebas aisladas y sin dependencia de secretos locales.

## Fase 2: Base de modelos y persistencia

**Propósito**: Crear los planes, intentos, transacciones notificadas y periodos de suscripción antes de construir el flujo.

- [X] T005 Escribir primero pruebas de modelos y restricciones en `consultas/tests/test_payment_models.py`: planes Básico/Avanzado, importes decimales, estados, referencias únicas, identificadores de transacción únicos, propiedad de usuario y máximo un periodo concedido por intento; fijar cualquier configuración necesaria con `override_settings`.
- [X] T006 Implementar `Plan`, `PaymentAttempt`, `PayUTransaction` y `Subscription` en `consultas/models.py` y la migración `consultas/migrations/0005_payments.py`, incluyendo los dos planes iniciales con valores decimales exactos. Respetar las definiciones canónicas de `Plan.slug`, `Plan.name`, `Plan.price`, `Plan.currency`, `Plan.period_months` y `Plan.is_active` en `specs/005-suscripciones-pagos/data-model.md` → Plan; `PaymentAttempt.user`, `PaymentAttempt.plan`, `PaymentAttempt.reference_sale`, `PaymentAttempt.expected_amount`, `PaymentAttempt.currency`, `PaymentAttempt.status`, `PaymentAttempt.environment`, `PaymentAttempt.created_at` y `PaymentAttempt.updated_at` → Intento de pago; `PayUTransaction.payment_attempt`, `PayUTransaction.transaction_id`, `PayUTransaction.reference_pol`, `PayUTransaction.provider_state`, `PayUTransaction.amount`, `PayUTransaction.currency`, `PayUTransaction.signature_verified` y `PayUTransaction.received_at` → Transacción notificada por PayU; `Subscription.user`, `Subscription.plan`, `Subscription.payment_attempt`, `Subscription.starts_at`, `Subscription.ends_at`, `Subscription.status` y `Subscription.created_at` → Suscripción. No ejecutar esta migración sobre `db.sqlite3` en esta tarea.

**Checkpoint**: Los modelos y su migración pasan las pruebas en la base de pruebas; la base de desarrollo no se ha migrado.

## Fase 3: Historia de usuario 1 — Elegir plan e iniciar pago (Prioridad: P1)

**Objetivo**: Mostrar planes, crear intentos propios y permitir el retorno informativo sin activar suscripciones.

**Prueba independiente**: Con dobles de PayU, verificar precios COP, selección de plan del catálogo, inicio autenticado, intento pendiente y retorno que muestra el estado persistido sin mutarlo.

### Pruebas de US1

- [X] T007 [P] [US1] Escribir primero pruebas de catálogo e inicio en `consultas/tests/test_payment_start.py`: precios de ambos planes, autenticación, selección desde el catálogo, monto/moneda congelados, formulario dirigido al destino sandbox configurado y ausencia de suscripción; usar PayU simulado y valores sintéticos propios.
- [X] T008 [P] [US1] Escribir primero pruebas de retorno en `consultas/tests/test_payment_return.py`: un `GET` que afirme aprobado no cambia el intento, usuarios distintos no ven el resultado y una cuenta propietaria ve pendiente hasta una confirmación persistida; usar `override_settings` y datos de prueba.

### Implementación de US1

- [X] T009 [US1] Implementar en `consultas/services/payu.py` la generación del formulario WebCheckout y la firma saliente HMAC-SHA256 conforme a `research.md`; mantener la API Key solo en el servidor y usar el mismo texto decimal enviado como `amount` y para la firma. Respetar `Plan.price`, `Plan.currency`, `PaymentAttempt.expected_amount`, `PaymentAttempt.currency` y `PaymentAttempt.reference_sale` según `specs/005-suscripciones-pagos/data-model.md` → Plan e Intento de pago. Aplicar los supuestos de impuestos y sandbox indicados por el usuario, documentándolos como pendientes de validar antes de producción.
- [X] T010 [US1] Implementar las vistas, rutas y plantillas de catálogo, inicio y retorno en `consultas/payments_views.py`, `consultas/urls.py`, `consultas/templates/consultas/planes.html` y `consultas/templates/consultas/resultado_pago.html`; crear el intento propio antes de redirigir y hacer que el retorno solo lea el estado del propietario, sin actualizarlo desde parámetros GET. Respetar `PaymentAttempt.user`, `PaymentAttempt.plan`, `PaymentAttempt.reference_sale`, `PaymentAttempt.expected_amount`, `PaymentAttempt.currency`, `PaymentAttempt.status` y `PaymentAttempt.environment` de `specs/005-suscripciones-pagos/data-model.md` → Intento de pago.

**Checkpoint**: La experiencia de sandbox muestra los planes y deja un intento pendiente; todavía no concede acceso por el retorno.

## Fase 4: Historia de usuario 2 — Verificar y procesar confirmaciones (Prioridad: P1)

**Objetivo**: Aplicar solo notificaciones auténticas y coherentes, sin procesamiento duplicado ni exposición de información sensible.

**Prueba independiente**: Enviar formularios firmados sintéticos al endpoint y comprobar estados aprobados, rechazados, expirados, desconocidos pendientes, duplicados, firma inválida, importe/moneda incorrectos y ausencia de confirmación. El abandono informado por el navegador solo cambia el mensaje y nunca el estado.

### Pruebas de US2

- [X] T011 [P] [US2] Escribir primero pruebas unitarias de formato y verificación de firma en `consultas/tests/test_payu_signatures.py`, incluidos los formatos decimales oficiales, comparación inválida y comparación en tiempo constante mediante un doble; fijar `PAYU_CONFIRMATION_SECRET` y `PAYU_API_KEY` sintéticas con `override_settings` y no leer `.env`.
- [X] T012 [P] [US2] Escribir primero pruebas de contrato para la confirmación en `consultas/tests/test_payu_confirmation.py`: estados PayU documentados, intento que permanece pendiente sin notificación, firma inválida, monto/moneda/comercio/referencia no coincidentes, repetición del mismo `transaction_id`, reintento con nuevo `transaction_id` y ausencia de datos sensibles en registros. Verificar que el abandono comunicado desde el navegador no cambia el estado.

### Implementación de US2

- [X] T013 [US2] Implementar en `consultas/services/payu.py` el análisis estricto de `application/x-www-form-urlencoded`, normalización decimal oficial, reconstrucción de firma de confirmación y `hmac.compare_digest`; usar `PAYU_CONFIRMATION_SECRET` o `PAYU_API_KEY` como secreto y rechazar la operación si faltan el secreto o la API Key necesaria para la cadena. Respetar `PaymentAttempt.expected_amount`, `PaymentAttempt.currency`, `PayUTransaction.amount` y `PayUTransaction.currency` según `specs/005-suscripciones-pagos/data-model.md` → Intento de pago y Transacción notificada por PayU. No usar `float`.
- [X] T014 [US2] Implementar en `consultas/payments_views.py` y `consultas/urls.py` el endpoint público de confirmación con exención CSRF limitada a esa ruta, verificación de comercio/firma/importe/moneda, transacción atómica y deduplicación por `transaction_id`; responder sin HTML y no registrar el POST completo. Respetar `PaymentAttempt.reference_sale`, `PaymentAttempt.status`, `PayUTransaction.transaction_id`, `PayUTransaction.provider_state`, `Subscription.payment_attempt`, `Subscription.starts_at`, `Subscription.ends_at` y `Subscription.status` según `specs/005-suscripciones-pagos/data-model.md` → Intento de pago, Transacción notificada por PayU y Suscripción. Solo `state_pol=4` activa, `6` rechaza y `5` expira; cualquier otro estado queda pendiente y no concede acceso.

**Checkpoint**: Solo una confirmación válida concede como máximo un periodo; retorno GET, duplicados y señales no verificadas no cambian la suscripción.

## Fase 5: Historia de usuario 3 — Controlar consultas por suscripción (Prioridad: P1)

**Objetivo**: Permitir consultas solo a usuarios autenticados, autorizados y con un periodo propio vigente.

**Prueba independiente**: Una cuenta sin suscripción, pendiente o vencida recibe 403 y no invoca Gemini; una cuenta propietaria con permisos y periodo vigente puede consultar; una suscripción de otra cuenta no concede acceso.

### Pruebas de US3

- [X] T015 [US3] Escribir primero pruebas de acceso en `consultas/tests/test_subscription_access.py` y actualizar los fixtures de éxito de `consultas/tests/test_api.py` y `consultas/tests/test_permissions.py` para crear periodos vigentes explícitos; cubrir ausencia, vencimiento, aislamiento, código JSON de denegación y que Gemini no se invoque al denegar. Fijar datos sintéticos en cada prueba y conservar las expectativas de permisos existentes.

### Implementación de US3

- [X] T016 [US3] Añadir el control de periodo vigente en `consultas/views.py` para `pagina_consulta` y `/api/consultas/`, después de autenticación y permisos; devolver mensaje/JSON claro si no hay suscripción y no invocar Gemini. Respetar `Subscription.user`, `Subscription.status`, `Subscription.starts_at` y `Subscription.ends_at` según `specs/005-suscripciones-pagos/data-model.md` → Suscripción; los administradores tampoco omiten el requisito de suscripción activa para consultas.

**Checkpoint**: Acceso a consultas verificado para cuentas vigentes, vencidas, sin plan y de otro propietario.

## Fase 6: Simulación local, documentación y cierre

**Propósito**: Probar el endpoint sin red pública, documentar pendientes/riesgos y completar validación automatizada antes de las tareas manuales.

- [X] T017 [P] Escribir primero pruebas para el simulador local en `consultas/tests/test_simular_confirmacion_payu.py`: genera un POST firmado sintético a través de Django Test Client, no abre sockets ni llama a PayU y se niega a operar si `PAYU_ENV` no es `sandbox`; fijar claves de prueba con `override_settings`.
- [X] T018 Implementar `consultas/management/commands/simular_confirmacion_payu.py` para enviar dentro del proceso una confirmación firmada con valores sandbox, sin iniciar servidor ni usar la red; exigir `PAYU_ENV=sandbox` y no emitir ni registrar claves o payloads sensibles.
- [X] T019 Actualizar `specs/005-suscripciones-pagos/quickstart.md`, `specs/005-suscripciones-pagos/research.md` y `specs/005-suscripciones-pagos/contracts/payment-flow.md` con los resultados de T001, T017 y T018: conservar como pendientes los puntos no confirmados, documentar el uso real del simulador local sin exponer el equipo y advertir riesgos de túneles públicos. No describir como real una firma, estado o URL que siga sin confirmar.
- [X] T020 Ejecutar la suite completa Django y las comprobaciones automáticas con variables sintéticas y `PYTHON_DOTENV_DISABLED=1`; verificar que ninguna prueba depende de `.env` o llama PayU/Gemini y que las pruebas existentes siguen pasando. Registrar el resultado en `specs/005-suscripciones-pagos/quickstart.md`; no ejecutar `migrate` sobre `db.sqlite3`, no iniciar `runserver` y no efectuar pagos en navegador como parte de esta tarea.

### Tareas manuales del usuario — ejecutar solo después de completar las tareas automatizadas

- [ ] T021 MANUAL DEL USUARIO: Obtener del comercio las credenciales sandbox y configurar `PAYU_MERCHANT_ID`, `PAYU_ACCOUNT_ID`, `PAYU_API_KEY` y, si el comercio lo indica, `PAYU_CONFIRMATION_SECRET` en el `.env` local; resolver antes cualquier pendiente de T001 y no copiar las claves al código, Git, capturas ni mensajes.
- [X] T022 MANUAL DEL USUARIO: Respaldar la base de desarrollo y ejecutar las migraciones sobre `db.sqlite3` solo después de verificar las claves requeridas por la funcionalidad de cifrado existente y revisar `consultas/migrations/0005_payments.py` y `consultas/migrations/0006_externalidentity_email.py`.
- [ ] T023 MANUAL DEL USUARIO: Completar un pago de prueba en navegador con credenciales sandbox y verificar retorno/confirmación en un entorno accesible de forma segura; no apuntar la confirmación PayU a localhost. Si se considera un túnel público, seguir primero las advertencias de `specs/005-suscripciones-pagos/quickstart.md`; no realizar producción ni completar la prueba mientras sigan pendientes el IVA, los campos requeridos o el indicador sandbox.

## Dependencias y orden de ejecución

### Dependencias entre fases

- **Fase 1**: T001 es la primera tarea y antecede la configuración, generación de firmas, estados y validación de cargos. T002 y T003 pueden avanzar en paralelo después de T001; T004 depende de T003 y de las decisiones/puntos pendientes registrados en T001.
- **Fase 2**: T005 depende de la configuración de prueba; T006 depende de T005. No ejecutar la migración de desarrollo aquí.
- **US1**: T007 y T008 dependen de T006 y pueden escribirse en paralelo. T009 y T010 esperan ambas pruebas; T010 depende además de la interfaz del servicio de T009.
- **US2**: T011 y T012 dependen de T006 y de T001, y pueden escribirse en paralelo. T013 y T014 esperan las pruebas; T014 depende de T013. Los estados implementados siguen los supuestos explícitos registrados en `research.md` y deben validarse con PayU antes de producción.
- **US3**: T015 depende de T006; T016 espera T015. Se ubica después de US1/US2 para evitar conflictos durante la integración de vistas y fixtures.
- **Cierre automatizado**: T017 precede T018, T019 depende de T001, T017 y T018, y T020 espera todas las tareas automatizadas.
- **Manual del usuario**: T021, T022 y T023 son las últimas tareas. T022 requiere T021; T023 requiere configuración y migración. Si T001 mantiene pendientes que bloquean cargos, T023 permanece sin completar.

### Dependencia de historias

- **US1 (P1)**: después de la base de modelos; verificable con PayU simulado. No habilita consultas ni suscripciones por sí sola.
- **US2 (P1)**: después de los modelos y del constructor de intento/formulario; se verifica con notificaciones sintéticas firmadas. La transición de cancelación depende de que T001 la confirme.
- **US3 (P1)**: requiere el modelo de suscripción y periodos de prueba; puede probarse sin una cuenta PayU real.
- Para un MVP comercial seguro deben estar completas **US1, US2 y US3**; US1 sola sirve únicamente como demostración de sandbox y no debe habilitar acceso pagado.

### Oportunidades de paralelismo

- Preparación: T002 y T003.
- US1: T007 y T008.
- US2: T011 y T012.
- Cierre: ninguna tarea paralela prevista, porque la documentación final incorpora el simulador implementado.
- US3 no tiene tareas paralelas dentro de su historia: primero pruebas (T015), luego control de acceso (T016).

## Estrategia de implementación

1. Verificar los documentos oficiales y dejar explícitos los límites antes de configurar cualquier contrato PayU.
2. Escribir pruebas por capas antes de modelos, firma, vistas, control de acceso y simulador.
3. Completar primero el flujo de compra y retorno US1, luego confirmaciones US2 y el control de acceso US3.
4. Usar dobles y firmas sintéticas para todas las pruebas; ninguna requiere claves reales ni llamadas externas.
5. Ejecutar validación automatizada antes de las tres tareas manuales finales. No desplegar ni habilitar cargos mientras queden pendientes que afecten monto, firma o estados.

## Notas de formato

- Todas las tareas usan checkbox sin marcar, identificador secuencial, etiqueta `[P]` solo cuando aplica y etiqueta `[US1]`, `[US2]` o `[US3]` únicamente dentro de fases de historia.
- Las restricciones de campos se remiten a `data-model.md` y a sus campos `Entidad.campo`; no se duplican ni contradicen sus reglas.
- No se instalarán dependencias, ejecutarán pruebas, migraciones, servidor ni pagos durante la generación de este archivo.

## Notas de cierre (2026-12-04)
- T021 parcial: se configuraron las credenciales públicas de pruebas de PayU; siguen sin resolverse los pendientes de T001, por eso no se marca.
- T022 hecha: respaldo previo y migraciones 0005 y 0006 aplicadas.
- T023 no realizada: el sandbox de PayU rechaza incluso el ejemplo oficial (Invalid Sign) y la API responde Credenciales inválidas; se validó la activación con la confirmación simulada y las pruebas automáticas.

## Notas de cierre (2026-12-08)
- T021 y T023 siguen sin marcar a propósito: exigen credenciales sandbox válidas de una cuenta propia de PayU y un pago real de prueba. Se decidió no crear esa cuenta por ahora; no se consideran cumplidas.
- Firma corregida: el formulario firma con SHA256 simple (antes HMAC) y la confirmación acepta MD5/SHA256 simples, ver `research.md`. Con las credenciales públicas el checkout sigue respondiendo `Invalid Sign`.
- T024 hecha (añadida): pasarela de pago simulada solo para desarrollo (`consultas/services/simulador_pago.py`, `PAYMENT_SIMULATOR_ENABLED`). Recorrido plan → pago simulado → confirmación firmada → suscripción activa → consulta, verificado en navegador el 2026-12-08. Pruebas automáticas: 176 correctas.
