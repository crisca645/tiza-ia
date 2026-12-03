# Contrato del flujo de pago

Este contrato separa el flujo propio de Tiza.ia de los formatos de PayU WebCheckout publicados en [research.md](../research.md). Los nombres de campos externos no deben modificarse por conveniencia local.

## Catálogo e inicio del pago

### `GET /suscripciones/`

- Presenta Básico y Avanzado con sus precios mensuales en COP y el estado de suscripción de la cuenta autenticada.
- No muestra ni permite consultar datos de pago de otras cuentas.
- Si no hay sesión, aplica el comportamiento de autenticación ya utilizado por la aplicación.

### `POST /suscripciones/pagos/iniciar/<slug>/`

- Requiere usuario autenticado y token CSRF válido.
- El servidor resuelve el plan activo y el precio desde el catálogo; ignora cualquier monto enviado por el navegador.
- Crea un intento pendiente con referencia única y monto/moneda congelados antes de generar la redirección.
- Devuelve una página/formulario que envía por HTTP POST los campos admitidos de WebCheckout al destino del entorno elegido.
- La firma se genera en el servidor. La API Key nunca se incluye en el formulario.
- Para la firma saliente, usa la cadena oficial `apiKey~merchantId~referenceCode~amount~currency`, con HMAC-SHA256 y la API Key como secreto, según la opción documentada por PayU. Si se agregan `paymentMethods`, `iin` o `pseBanks`, se incluyen al final y en ese orden en la cadena.
- Los campos opcionales que alteren la firma (por ejemplo, listas de métodos de pago) no se incluirán sin necesidad confirmada; si se agregan, se debe seguir el orden exacto documentado por PayU.
- No se crea una suscripción activa en esta ruta.

## Retorno del navegador

### `GET /suscripciones/pagos/retorno/`

- Solo presenta información de un intento que pertenece a la cuenta autenticada.
- Los parámetros `GET` de PayU o del navegador no se usan para cambiar pagos, precios, propietario ni suscripciones.
- El estado visible se lee de la información persistida por la confirmación del proveedor. Mientras no haya confirmación final, se muestra pendiente de confirmación.
- Si la persona no tiene sesión válida, se solicita iniciar sesión y luego se vuelve a comprobar la propiedad antes de mostrar el intento.
- La vista no realiza solicitudes de pago, cambios de suscripción ni efectos secundarios.

## Confirmación PayU

### `POST /suscripciones/pagos/confirmacion/`

- Endpoint servidor a servidor, sin autenticación de sesión y sin exigir token CSRF. La exención CSRF se limita a esta ruta; la autenticidad se comprueba con la firma PayU.
- Acepta el formato `application/x-www-form-urlencoded` documentado para WebCheckout.
- Campos mínimos usados por el contrato: `merchant_id`, `reference_sale`, `value`, `currency`, `state_pol`, `sign` y `transaction_id`. Otros campos del formulario se consideran no confiables y no se guardan por defecto.
- Rechaza una carga incompleta o inválida sin modificar el intento o la suscripción.
- Comprueba `merchant_id` contra `PAYU_MERCHANT_ID`, reconstruye la firma con los valores recibidos y el formato decimal especificado oficialmente, y compara la firma en tiempo constante. El secreto HMAC entrante se leerá de `PAYU_CONFIRMATION_HMAC_KEY`; su relación con `PAYU_API_KEY` queda pendiente de confirmación oficial, por lo que la configuración vacía debe fallar de forma segura.
- Después de una firma válida, encuentra el intento por `reference_sale`; exige coincidencia exacta de moneda y monto con los datos persistidos. Ningún importe se convierte a `float`.
- Solo los estados del proveedor que estén mapeados a partir de documentación verificada pueden cambiar el resultado del intento. Una notificación pendiente/no final no concede acceso.
- Registra `transaction_id` bajo restricción única y procesa los cambios de forma atómica. Una repetición válida no crea otro evento ni otro periodo.
- Una aprobación válida crea como máximo un periodo ligado al intento. Rechazo o expiración no conceden acceso; una clasificación de cancelación se mantiene pendiente de confirmación contractual.
- No registra el cuerpo recibido, la firma, la API Key ni valores de tarjeta/titular/banco. Solo registra un código interno de resultado y el identificador local del intento.
- Ante procesamiento correcto o duplicado válido, responde HTTP 200 sin HTML. Una firma inválida no produce efectos; se usará una respuesta de rechazo sin revelar detalles sensibles. La respuesta exacta para errores se validará en sandbox para evitar reintentos inútiles.

## Acceso a consultas existente

### `POST /api/consultas/`

- Conserva el contrato JSON existente.
- Exige usuario autenticado, cuenta activa, permiso `consultas.use_consultas` y un periodo propio vigente.
- Sin periodo vigente devuelve HTTP 403 y JSON con código `suscripcion_requerida` y mensaje para adquirir o renovar un plan.
- La consulta al proveedor de IA no ocurre si falla cualquiera de los controles.
- Las reglas existentes de propiedad de conversación siguen vigentes; la suscripción no autoriza leer conversaciones de otras cuentas.

## Estados de proveedor aún no confirmados

La documentación consultada asigna `4` a aprobado, `6` a declinado y `5` a expirado. No se implementará una equivalencia inventada entre esos estados y “cancelado”. Una vez que PayU confirme un estado final de cancelación autenticable, se actualizarán este contrato, `research.md` y las pruebas antes de habilitar esa transición.
