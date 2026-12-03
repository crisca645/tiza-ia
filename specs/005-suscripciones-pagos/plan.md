# Plan de implementación: Suscripciones y pagos PayU

**Branch**: `005-suscripciones-pagos` | **Fecha**: 2026-12-03 | **Spec**: [spec.md](spec.md)

**Entrada**: Especificación de `specs/005-suscripciones-pagos/spec.md`

## Resumen

Integrar PayU WebCheckout para Colombia, inicialmente en sandbox, desde la aplicación Django existente. El servidor seleccionará el precio del catálogo, creará un intento de pago y generará los datos firmados para dirigir al usuario al checkout hospedado por PayU, sin recibir ni guardar datos de tarjetas. El retorno del navegador será exclusivamente informativo. Una confirmación independiente del proveedor deberá validar firma, comercio, referencia, monto y moneda antes de cambiar el estado del pago o conceder un periodo. Los montos se procesarán con `Decimal`; las confirmaciones y los periodos tendrán restricciones de idempotencia. El acceso a las consultas requerirá además una suscripción vigente.

La documentación oficial consultada establece el formato general de WebCheckout y de sus notificaciones, pero contiene diferencias sobre impuestos y parámetros de sandbox y no define inequívocamente un estado final de cancelación. La implementación sandbox sigue los supuestos explícitos del usuario, documentados como pendientes de verificar antes de producción en [research.md](research.md).

## Contexto técnico

**Lenguaje y versión**: Python 3.12, según la constitución y el proyecto existente.

**Dependencias principales**: Django 5.2 existente. No se prevé agregar dependencias: `decimal.Decimal` y `hmac.compare_digest` están disponibles en Python; Django provee modelos, vistas, transacciones y pruebas.

**Almacenamiento**: ORM de Django y la base configurada por el proyecto (SQLite en el desarrollo actual); migración aditiva para planes, intentos, transacciones PayU y periodos de suscripción.

**Pruebas**: `python manage.py test`, con dobles de PayU, solicitudes sintéticas firmadas, `override_settings` y base de pruebas. Las pruebas nuevas y las de regresión no leerán `.env` ni contactarán PayU o Gemini; ejecutar con `PYTHON_DOTENV_DISABLED=1`.

**Plataforma destino**: Aplicación web Django existente, navegadores de escritorio y móvil; PayU LATAM WebCheckout para Colombia. La integración externa empieza en sandbox; producción queda condicionada a resolver las verificaciones comerciales y contractuales pendientes.

**Tipo de proyecto**: Aplicación web brownfield con plantillas Django y endpoint de consultas existente.

**Objetivos de rendimiento**: No hay metas cuantitativas definidas para pagos. La confirmación válida debe responder sin renderizar HTML y permitir el procesamiento normal de notificaciones duplicadas; no se establece un objetivo de latencia no respaldado por la especificación.

**Restricciones**:

- No almacenar números de tarjeta, códigos de seguridad, credenciales bancarias ni el cuerpo completo de notificaciones.
- Mantener `PAYU_API_KEY` y demás credenciales solo en variables de entorno; no exponerlas en plantillas, respuestas ni registros.
- No usar punto flotante para importes, firmas, comparación de pagos ni periodos monetarios.
- No modificar el estado de pago o suscripción desde el retorno `GET` del navegador.
- Aislar el acceso por usuario; el endpoint externo de confirmación no depende de una sesión del navegador y solo acepta datos cuya firma se verifique.
- Variables nuevas previstas: `PAYU_MERCHANT_ID`, `PAYU_ACCOUNT_ID`, `PAYU_API_KEY`, `PAYU_CONFIRMATION_SECRET`, `PAYU_ENV`, `PAYU_PRODUCTION_URL`, `PAYU_RESPONSE_URL` y `PAYU_CONFIRMATION_URL`. Las credenciales y URLs estarán vacías en `.env.example`, excepto `PAYU_ENV=sandbox`. El secreto HMAC entrante usa `PAYU_CONFIRMATION_SECRET` o `PAYU_API_KEY` como fallback, conforme al supuesto del usuario; validar con PayU antes de producción. Si `PAYU_ENV=production`, `PAYU_PRODUCTION_URL` debe estar definida explícitamente como HTTPS válida o Django no arranca.
- Pendiente de confirmar con PayU y el responsable comercial: secreto HMAC de confirmación, cancelación final verificable, datos obligatorios del comprador, tratamiento tributario de los precios publicados, indicador `test` y discrepancia de la URL de producción. Ver [research.md](research.md).

**Alcance**: Dos planes mensuales, referencias únicas, intentos y notificaciones PayU, suscripción por cuenta, controles de acceso, páginas de planes/resultado, variables de entorno, migraciones y pruebas. Sin renovación automática, reembolsos, contabilidad ni capacidades RAG.

## Revisión de la constitución

| Principio | Resultado | Aplicación al plan |
|---|---|---|
| Python/Django y herramientas gratuitas | Cumple | Se reutiliza Django 5.2 y no se requieren nuevas dependencias. |
| Auth0 y secretos fuera del código | Cumple | Se conserva el inicio de sesión existente; credenciales PayU se leerán del entorno y las de prueba se fijarán por prueba. |
| Sin datos bancarios y aislamiento por usuario | Cumple | PayU aloja el pago; la app solo guarda importes, referencias y resultados mínimos, y cada intento/suscripción pertenece a una cuenta. |
| API REST JSON y código por capas | Cumple con excepción acotada | Las rutas propias mantienen el patrón del proyecto y `/api/consultas/` sigue respondiendo JSON. PayU WebCheckout exige el formulario de pago y una confirmación `application/x-www-form-urlencoded`; se documenta como protocolo externo no modificable, no como una API JSON nueva de Tiza.ia. |
| Pruebas para cada funcionalidad | Cumple | Se prueban firmas, estados, repetición, control de acceso, privacidad de registros y regresiones con dobles; no habrá llamadas de red a PayU/Gemini. |

**Gate previo a diseño**: Aprobado para un incremento sandbox, con la excepción del protocolo externo descrita arriba. No habilitar pagos reales hasta resolver los pendientes comerciales y de documentación indicados en `research.md`.

**Gate posterior al diseño**: Aprobado bajo las mismas condiciones. La verificación de firma, el monto esperado y la idempotencia son obligatorios; un dato de retorno del navegador no concede acceso.

## Estructura del proyecto

### Documentación de esta funcionalidad

```text
specs/005-suscripciones-pagos/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    └── payment-flow.md
```

### Código existente y destino previsto

```text
config/
├── settings.py                 # Lee configuración PayU desde el entorno
└── urls.py
consultas/
├── models.py                   # Plan, intento, transacción y suscripción
├── views.py                    # Gate de suscripción en consultas existentes
├── payments_views.py           # Planes, inicio, retorno y confirmación
├── urls.py                     # Rutas web y endpoint de confirmación
├── services/
│   └── payu.py                 # Firma, validación y normalización de estados
├── migrations/                 # Esquema aditivo de pagos
├── templates/consultas/
│   ├── planes.html
│   └── resultado_pago.html
├── management/commands/
│   └── simular_confirmacion_payu.py
└── tests/
    ├── test_payment_models.py
    ├── test_payu_signatures.py
    ├── test_payu_confirmation.py
    ├── test_subscription_access.py
    └── test_payment_views.py
.env.example                    # Variables PayU sin credenciales
requirements.txt                # Sin nuevas dependencias previstas
```

**Decisión de estructura**: Mantener la app `consultas` y separar vistas y servicio PayU de `consultas.views` para limitar el acoplamiento con la lógica de IA existente. Las pruebas nuevas permanecen en la suite Django de esa app.

## Complejidad y excepción justificada

| Excepción | Justificación | Alternativa más simple descartada |
|---|---|---|
| WebCheckout usa un formulario externo y la confirmación PayU usa `application/x-www-form-urlencoded`, no JSON. | Es el contrato documentado de la modalidad hospedada requerida para que PayU reciba los datos firmados y procese los medios de pago sin que Tiza.ia maneje tarjetas. El límite se reduce a esa integración; las APIs propias conservan JSON. | Convertir el cuerpo del proveedor a JSON en tránsito rompería su contrato. Usar la API de pagos con un checkout propio sería otro flujo y podría ampliar el manejo de datos de tarjeta, contrario al alcance. |
