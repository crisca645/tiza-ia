# Contrato del flujo de pago

Este contrato separa el flujo propio de Tiza.ia de los formatos de PayU WebCheckout publicados en [research.md](../research.md). Los nombres de campos externos no deben modificarse por conveniencia local.

## Catálogo e inicio del pago

### `GET /suscripciones/`

- Presenta Básico y Avanzado con sus precios mensuales en COP a la cuenta autenticada.
- No muestra ni permite consultar datos de pago de otras cuentas.
- Si no hay sesión, aplica el comportamiento de autenticación ya utilizado por la aplicación.

### `POST /suscripciones/pagos/iniciar/<slug>/`

- Requiere usuario autenticado y token CSRF válido.
- El servidor resuelve el plan activo y el precio desde el catálogo; ignora cualquier monto enviado por el navegador.
- Crea un intento pendiente con referencia única y monto/moneda congelados antes de generar la redirección.
- Devuelve una página/formulario que envía por HTTP POST los campos admitidos de WebCheckout al destino del entorno elegido.
- La firma se genera en el servidor. La API Key nunca se incluye en el formulario.
- Envía solo el nombre y correo de la identidad Auth0 autenticada; el correo se almacena cifrado y debe estar disponible en el perfil.
- La implementación actual sigue el supuesto de precios finales con impuestos incluidos (`tax=0`, `taxReturnBase=0`) y envía `test=1` en sandbox. Ambos valores deben validarse con PayU/el comercio antes de producción.
- Para la firma saliente, usa la cadena oficial `apiKey~merchantId~referenceCode~amount~currency`, con hash SHA256 simple (no HMAC) y `algorithmSignature=SHA256`; el resultado coincide con el ejemplo oficial de PayU (actualizado el 2026-12-08). Si se agregan `paymentMethods`, `iin` o `pseBanks`, se incluyen al final y en ese orden en la cadena.
- Los campos opcionales que alteren la firma (por ejemplo, listas de métodos de pago) no se incluirán sin necesidad confirmada; si se agregan, se debe seguir el orden exacto documentado por PayU.
- No se crea una suscripción activa en esta ruta.

## Retorno del navegador

### `GET /suscripciones/pagos/retorno/`

- Solo presenta información de un intento que pertenece a la cuenta autenticada.
- Los parámetros `GET` de PayU o del navegador no se usan para cambiar pagos, precios, propietario ni suscripciones.
- Si el navegador informa `ABANDONED_TRANSACTION`, se muestra un mensaje informativo de cancelación/abandono; el intento permanece sin cambios hasta la confirmación del proveedor.
- El estado visible se lee de la información persistida por la confirmación del proveedor. Mientras no haya confirmación final, se muestra pendiente de confirmación.
- Si la persona no tiene sesión válida, se solicita iniciar sesión y luego se vuelve a comprobar la propiedad antes de mostrar el intento.
- La vista no realiza solicitudes de pago, cambios de suscripción ni efectos secundarios.

## Confirmación PayU

### `POST /suscripciones/pagos/confirmacion/`

- Endpoint servidor a servidor, sin autenticación de sesión y sin exigir token CSRF. La exención CSRF se limita a esta ruta; la autenticidad se comprueba con la firma PayU.
- Acepta el formato `application/x-www-form-urlencoded` documentado para WebCheckout.
- Campos mínimos usados por el contrato: `merchant_id`, `reference_sale`, `value`, `currency`, `state_pol`, `sign` y `transaction_id`. Otros campos del formulario se consideran no confiables y no se guardan por defecto.
- Rechaza una carga incompleta o inválida sin modificar el intento o la suscripción.
- Comprueba `merchant_id` contra `PAYU_MERCHANT_ID`, reconstruye la firma con los valores recibidos y el formato decimal especificado oficialmente, y compara la firma en tiempo constante. Acepta la firma como hash simple MD5 (32 hex, el valor por defecto de PayU) o SHA256 (64 hex), y también HMAC-SHA256 con `PAYU_CONFIRMATION_SECRET` (o `PAYU_API_KEY` si no está definido); la API Key también ocupa el primer componente de la cadena oficial. Si falta la API Key o el secreto, falla de forma cerrada. Esta elección sigue el supuesto explícito del usuario y requiere confirmación con PayU antes de producción.
- Después de una firma válida, encuentra el intento por `reference_sale`; exige coincidencia exacta de moneda y monto con los datos persistidos. Ningún importe se convierte a `float`.
- `state_pol=4` aprueba y concede un periodo, `6` rechaza y `5` expira. Cualquier otro código firmado se registra como pendiente y no concede acceso. Esta clasificación es el supuesto explícito del usuario y no implica un estado final de cancelación.
- Registra `transaction_id` bajo restricción única y procesa los cambios de forma atómica. Una repetición válida no crea otro periodo; una transacción nueva para una referencia previamente rechazada puede aprobar una sola vez.
- Una aprobación válida crea como máximo un periodo ligado al intento. Rechazo o expiración no conceden acceso; una clasificación de cancelación se mantiene pendiente de confirmación contractual.
- No registra el cuerpo recibido, la firma, la API Key ni valores de tarjeta/titular/banco. Solo registra un código interno de resultado.
- Ante procesamiento correcto o duplicado válido, responde HTTP 200 sin HTML. Una firma inválida no produce efectos; se usará una respuesta de rechazo sin revelar detalles sensibles. La respuesta exacta para errores se validará en sandbox para evitar reintentos inútiles.

## Acceso a consultas existente

### `POST /api/consultas/`

- Conserva el contrato JSON existente.
- Exige usuario autenticado, cuenta activa, permiso `consultas.use_consultas` y un periodo propio vigente.
- Sin periodo propio vigente devuelve HTTP 403 y JSON con código `suscripcion_requerida` y mensaje para adquirir o renovar un plan. El mismo requisito se aplica a la página web de consultas y a administradores.
- La consulta al proveedor de IA no ocurre si falla cualquiera de los controles.
- Las reglas existentes de propiedad de conversación siguen vigentes; la suscripción no autoriza leer conversaciones de otras cuentas.

## Supuestos que deben verificarse antes de producción

La documentación consultada asigna `4` a aprobado, `6` a declinado y `5` a expirado. La implementación no inventa un estado firmado de cancelación: cualquier código distinto se registra como pendiente, y una cancelación informada por el navegador solo cambia el mensaje mostrado. También deben confirmarse con el comercio/PayU el secreto HMAC, los campos de comprador, el tratamiento de IVA, el indicador `test=1` y la URL de producción. Véase [research.md](../research.md).
