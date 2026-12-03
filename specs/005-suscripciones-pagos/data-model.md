# Modelo de datos: Suscripciones y pagos

## Plan

Representa un nivel comercial disponible.

| Campo | Tipo conceptual | Reglas |
|---|---|---|
| `slug` | Texto corto | Único; valores iniciales `basico` y `avanzado`. |
| `name` | Texto | Nombre visible del plan. |
| `price` | Decimal exacto | `DecimalField` con dos decimales; $20.000,00 y $100.000,00 COP. No usar `float`. |
| `currency` | Código de moneda | `COP` para los dos planes iniciales. |
| `period_months` | Entero positivo | `1`; renovación automática fuera del alcance. |
| `is_active` | Booleano | Solo planes activos pueden iniciar nuevos pagos. |

La implementación sigue el supuesto del usuario de que el precio mostrado es final con impuestos incluidos y envía `tax=0` y `taxReturnBase=0` en sandbox. Este supuesto no ha sido confirmado con el comercio; véase [research.md](research.md) y valídese antes de producción.

## Intento de pago

Representa una compra iniciada por una cuenta. Se crea pendiente antes de redirigir a PayU.

| Campo | Tipo conceptual | Reglas |
|---|---|---|
| `user` | Relación con usuario | Obligatoria; propietario del intento. |
| `plan` | Relación con `Plan` | Obligatoria; debe estar activo al crear el intento. |
| `reference_sale` | Texto único | Generado por Tiza.ia por compra; formato compatible con las restricciones de referencia publicadas por PayU. |
| `expected_amount` | Decimal exacto | Copia inmutable del total esperado al crear el intento; coincide con el valor del formulario y se compara con el confirmado. |
| `currency` | Texto de tres caracteres | `COP`; debe coincidir con la moneda confirmada. |
| `status` | Enumeración | `pending`, `approved`, `rejected`, `cancelled` o `expired`. `cancelled` solo se asignará a partir de una señal final cuya autenticidad y semántica hayan sido verificadas con PayU. |
| `environment` | Enumeración | `sandbox` o `production`, capturado al crear la compra para auditar el entorno. |
| `created_at`, `updated_at` | Fecha y hora | Tiempos de creación y última actualización del intento. |

El retorno del navegador no modifica estos campos. La autoridad para actualizar el resultado es una notificación del proveedor cuya firma y datos de compra se validaron.

## Transacción notificada por PayU

Registra de forma mínima las confirmaciones verificadas recibidas para un intento. Se requiere porque PayU documenta que distintos reintentos pueden compartir `reference_sale` y tener distintos `transaction_id`.

| Campo | Tipo conceptual | Reglas |
|---|---|---|
| `payment_attempt` | Relación con intento | Obligatoria; su `reference_sale` debe coincidir con la notificación. |
| `transaction_id` | Texto único | Identificador por transacción enviado por PayU; restricción única para idempotencia. |
| `reference_pol` | Texto opcional | Referencia de orden del proveedor, si llega en la notificación. |
| `provider_state` | Texto corto | Código de estado PayU validado. |
| `amount` | Decimal exacto | Importe recibido y parseado sin punto flotante. |
| `currency` | Código de moneda | Debe coincidir con el intento y el plan. |
| `signature_verified` | Booleano | Solo se persisten eventos aceptados, por lo que su valor es verdadero. |
| `received_at` | Fecha y hora | Momento de procesamiento local. |

No se almacena el POST completo ni campos como `cc_number`, titular, teléfono, dirección, mensajes de error bancarios o credenciales.

## Suscripción

Representa un periodo de acceso concedido a una cuenta después de una confirmación aprobada.

| Campo | Tipo conceptual | Reglas |
|---|---|---|
| `user` | Relación con usuario | Propietario; la propiedad se valida también al consultar el recurso. |
| `plan` | Relación con `Plan` | Nivel concedido. |
| `payment_attempt` | Relación uno a uno con intento | Único; impide conceder más de un periodo por una compra aprobada. |
| `starts_at` | Fecha y hora | Inicio del periodo pagado; una compra durante un periodo vigente se programa para después del periodo ya pagado. |
| `ends_at` | Fecha y hora | Fin del periodo mensual; debe ser posterior a `starts_at`. |
| `status` | Enumeración | `active` para un periodo confirmado y vigente en fechas, `scheduled` para un periodo ya pagado que aún no comienza. La expiración efectiva se determina por fecha, sin depender de un proceso programado. |
| `created_at` | Fecha y hora | Momento de concesión del periodo tras confirmación verificada. |

No se crea una suscripción utilizable por un intento pendiente, rechazado, expirado o no verificable. Una suscripción futura no permite consultas antes de `starts_at`; un periodo vencido no da acceso aunque su fila permanezca almacenada. No hay renovación automática.

## Relaciones y reglas de integridad

- Una cuenta puede tener varios intentos de pago y periodos históricos.
- Cada intento pertenece a una sola cuenta y a un plan; cada referencia de venta es única dentro de Tiza.ia.
- Un intento puede producir más de una transacción de PayU si hay reintentos; cada `transaction_id` se procesa como máximo una vez.
- Cada intento aprobado puede conceder como máximo un periodo. Un reintento posterior de la misma referencia no debe extenderlo de nuevo.
- El servicio de suscripción calcula el siguiente periodo a partir del final del último periodo ya pagado para evitar solapamientos y pérdida de tiempo pagado.
- La consulta autorizada debe encontrar un periodo del mismo usuario cuyo estado y rango temporal permitan el acceso actual.
- Todas las comparaciones de `amount`, precios y totales usan `Decimal`; ninguna ruta de datos monetarios usa números de punto flotante.
- Las restricciones únicas y el procesamiento transaccional deben proteger contra dos notificaciones concurrentes para la misma transacción o referencia.
