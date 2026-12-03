# Investigación: Integración PayU para suscripciones

**Fecha de consulta**: 2026-12-03  
**Ámbito**: documentación oficial de PayU LATAM. Las referencias enlazadas se consultaron en esa fecha; los endpoints y las credenciales se describen solo cuando aparecen explícitamente en la documentación.

## Decisiones técnicas

### 1. Modalidad de pago: WebCheckout hospedado por PayU

**Decisión**: Usar WebCheckout para enviar desde el servidor un formulario de pago firmado y dirigir al usuario al checkout hospedado. La aplicación no recopila ni procesa números de tarjeta.

**Justificación**: PayU describe WebCheckout como una modalidad donde el cliente envía por `HTTP POST` los datos de compra, es redirigido a PayU y regresa a una URL de respuesta. PayU procesa los medios de pago en su propia página. La tabla del formulario identifica `merchantId`, `accountId`, `description`, `referenceCode`, `amount`, `tax`, `taxReturnBase`, `currency`, `signature` y `buyerEmail` entre sus campos.

**Alternativas consideradas**: La API de pagos de Colombia recibe mensajes JSON/XML, pero su documentación describe un checkout que la tienda administra. No se elige para este alcance porque se solicitó checkout hospedado, firma de formulario y evitar manejo de datos de tarjetas.

### 2. Separación de retorno y confirmación del proveedor

**Decisión**: El retorno del navegador es una vista de solo lectura. El estado presentado proviene del intento asociado a la cuenta autenticada; los parámetros `GET` enviados por el navegador no modifican el pago ni la suscripción. Un intento sin notificación final válida continúa mostrándose como pendiente.

**Justificación**: PayU describe `responseUrl` como una redirección `GET` para mostrar el resultado y advierte expresamente que no se use para lógica de backend. La URL de confirmación, por separado, recibe una notificación asíncrona servidor a servidor mediante `POST`.

### 3. Validación de notificaciones y formatos

**Decisión**: Implementar la recepción de WebCheckout como formulario `application/x-www-form-urlencoded`; validar una firma HMAC-SHA256 con comparación `hmac.compare_digest`, y comprobar el comercio, referencia, moneda y monto contra los datos persistidos del intento. El secreto HMAC de la confirmación no se elegirá hasta verificarlo con PayU: la documentación muestra el campo `apiKey` dentro de la cadena y, en un ejemplo HMAC, una clave secreta separada (`test123`), pero no aclara si esa clave es la API Key o un secreto de firma distinto. Se reserva `PAYU_CONFIRMATION_HMAC_KEY` en el entorno y no se aceptarán notificaciones si la configuración necesaria no está confirmada.

Para WebCheckout, la documentación especifica los campos de notificación `merchant_id`, `reference_sale`, `value`, `currency`, `state_pol`, `sign` y `transaction_id`, entre otros. La cadena documentada para la firma de confirmación contiene, en este orden, la API Key, `merchant_id`, `reference_sale`, el valor normalizado, `currency` y `state_pol`. Si el segundo decimal recibido es cero, PayU indica formatear el valor con un decimal; de lo contrario, con dos. El monto se parseará y formateará desde una representación decimal, nunca con `float`.

Para la firma saliente del formulario, PayU documenta la cadena `apiKey~merchantId~referenceCode~amount~currency`, y permite `MD5`, `SHA`, `SHA256` o `HMAC-SHA256`; si se usan `paymentMethods`, `iin` o `pseBanks`, la documentación ordena añadirlos al final en ese orden. Se elige HMAC-SHA256 con la API Key como secreto para el formulario, opción que PayU documenta explícitamente; el campo opcional `algorithmSignature` indica ese algoritmo. La API Key nunca aparece en los campos enviados al navegador: solo se expone el resultado firmado.

Para la notificación, la página oficial presenta HMAC-SHA256 y una clave secreta de ejemplo separada. Hasta confirmar con PayU si corresponde a `PAYU_API_KEY` o a un secreto distinto de la configuración comercial, `PAYU_CONFIRMATION_HMAC_KEY` permanecerá sin valor y el endpoint debe fallar de forma cerrada.

### 4. Referencias y procesamiento repetido

**Decisión**: Cada intento de Tiza.ia tendrá una `reference_sale` propia; cada transacción de PayU se deduplicará por `transaction_id`; se limitará a una sola concesión de periodo por intento aprobado.

**Justificación**: PayU indica que los reintentos pueden compartir la referencia de venta y la referencia de orden, pero tienen distintos `transaction_id`. También señala que, una vez que una referencia de venta fue aprobada, pueden ignorarse reportes posteriores para evitar duplicar la entrega. Por eso la idempotencia debe cubrir la notificación/transacción y la concesión del periodo, sin bloquear un reintento legítimo que primero fue rechazado y luego aprobado.

### 5. Importes exactos y moneda

**Decisión**: Guardar el precio del plan y el importe esperado en campos decimales de Django; usar `Decimal` para generar la cadena firmada y comparar el importe confirmado con el valor congelado en el intento. La moneda para ambos planes es `COP`.

**Justificación**: PayU permite valores con hasta dos decimales y requiere moneda en el formulario y la notificación. La especificación del negocio fija los precios en COP. El tratamiento de IVA se deja pendiente y no se asumirá que los valores son antes o después de impuestos.

### 6. Variables de entorno

**Decisión**: Añadir `PAYU_MERCHANT_ID`, `PAYU_ACCOUNT_ID`, `PAYU_API_KEY`, `PAYU_CONFIRMATION_HMAC_KEY`, `PAYU_ENVIRONMENT`, `PAYU_RESPONSE_URL` y `PAYU_CONFIRMATION_URL` a la configuración; mantener sin valor las credenciales y URLs en `.env.example`, y elegir `sandbox` como valor seguro de entorno. La clave HMAC entrante se agrega vacía hasta confirmar su origen. No añadir `PAYU_API_LOGIN` para WebCheckout: la documentación del formulario requiere API Key, ID de comercio e ID de cuenta, pero no API Login.

## Hechos comprobados en documentación oficial

| Hecho | Implicación de diseño | Fuente oficial |
|---|---|---|
| WebCheckout redirige al cliente a la página hospedada de PayU; el formulario se envía por HTTP POST. | La firma y el catálogo se calculan en el servidor; Tiza.ia no recibe datos de tarjeta. | [Integración WebCheckout](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration.html) |
| La página de respuesta recibe una navegación GET. PayU indica no usarla para procesar pedidos o actualizar datos. | El retorno solo lee el estado almacenado para el propietario autenticado. | [URL de Respuesta](https://developers.payulatam.com/latam/es/docs/integrations/response-url.html) |
| La confirmación llega como POST asíncrono `application/x-www-form-urlencoded`; el endpoint debe ser público y devolver HTTP 200 al procesar correctamente. | La vista de confirmación debe aceptar formulario del proveedor, estar separada del retorno y dar respuesta sin HTML. | [URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html) |
| La confirmación debe verificar `sign`; los ejemplos de PayU construyen la cadena con `apiKey~merchant_id~reference_sale~new_value~currency~state_pol`. | Usar los nombres en minúsculas del POST de confirmación y la regla de formato de `value` indicada en esa misma página. | [Validación de firma en URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html#validacion-de-la-firma-signature) |
| Los estados finales documentados en la confirmación incluyen `state_pol=4` aprobada, `6` declinada y `5` expirada. La notificación se envía cuando la transacción llega a un estado final. | Un intento local comienza pendiente; “pendiente” no se presume como una confirmación PayU enviada al endpoint. | [Códigos de respuesta](https://developers.payulatam.com/latam/es/docs/getting-started/response-codes-and-variables.html) y [URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html) |
| PayU requiere una URL de confirmación públicamente accesible; documenta que no se use localhost o una intranet. | Para pruebas locales sin exposición se usará un script que hace POST firmado mediante Django Test Client dentro del proceso local; no se requiere túnel. | [Consideraciones de URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html) |
| El formulario de pago lista algoritmo de firma `MD5`, `SHA`, `SHA256` o `HMAC-SHA256` y muestra los endpoints sandbox y producción. | HMAC-SHA256 es una opción soportada. Las URLs se configuran por ambiente y se verificará la discrepancia documentada antes de producción. | [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html) |
| El formulario documenta como destino de sandbox `https://sandbox.checkout.payulatam.com/ppp-web-gateway-payu/` y producción `https://checkout.payulatam.com/ppp-web-gateway-payu/`. La guía de despliegue publica producción sin la barra final. | Usar la URL sandbox documentada para la configuración sandbox; mantener producción deshabilitada hasta verificar la diferencia de URL. | [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html) y [Desplegar a Producción](https://developers.payulatam.com/latam/es/docs/getting-started/deploy-to-production.html) |

Las páginas de respuesta y confirmación indican última modificación el 1 de febrero de 2026; el formulario de pago, el 8 de mayo de 2025. La fecha es la de consulta indicada arriba.

## Verificación documental oficial vigente (2026-12-03)

Se revisaron las páginas oficiales PayU LATAM enlazadas abajo. Se distingue lo que la documentación afirma explícitamente de las decisiones que aún dependen de la cuenta del comercio o de confirmación de PayU.

| Tema solicitado | Confirmado en documentación oficial | Pendiente / límite |
|---|---|---|
| Firma de confirmación | La URL de Confirmación publica la cadena `apiKey~merchant_id~reference_sale~new_value~currency~state_pol`, reglas de formato de `value` y ejemplos HMAC-SHA256. También publica un ejemplo de implementación MD5. | El ejemplo HMAC usa `test123` como clave secreta separada mientras la cadena contiene `apiKey`; no aclara si la clave HMAC real es la API Key o un secreto distinto del comercio. Mantener `PAYU_CONFIRMATION_HMAC_KEY` vacía y no aceptar notificaciones hasta confirmarlo. [URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html) |
| Estado de cancelación | La tabla de notificaciones documenta `state_pol=4` aprobada, `6` declinada/rechazada y `5` expirada. `ABANDONED_TRANSACTION` aparece en la tabla de códigos de la URL de Respuesta, no como estado de cancelación de la notificación de confirmación. | No se encontró un estado final de cancelación definido para la confirmación firmada. No mapear abandono de navegador ni expiración como cancelación. [URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html), [Códigos de Respuesta](https://developers.payulatam.com/latam/es/docs/getting-started/response-codes-and-variables.html) |
| IVA | WebCheckout marca `tax` y `taxReturnBase` como obligatorios. La página indica que el cálculo por defecto depende del régimen colombiano: Régimen Común, 19 % si no se envía `tax`; Régimen Simplificado, 0 si se omite. La notificación describe `tax` y advierte que en Colombia `tax=0` puede aplicar el IVA estándar. | No se conoce el régimen del comercio ni si los precios publicados ($20.000 y $100.000 COP) son precio final o base antes de impuestos. Resolver con el responsable comercial/tributario y PayU; no inventar valores tributarios ni habilitar cargos reales sin esa decisión. [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html), [URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html) |
| Datos obligatorios del comprador/pagador | La tabla del formulario marca como requeridos `payerFullName`, `payerEmail`, `payerPhone`, `payerDocumentType`, `payerDocument`, además de `buyerFullName`, `buyerEmail`, `buyerDocumentType` y `buyerDocument`. También marca `description`, `referenceCode`, `amount`, `tax`, `taxReturnBase`, `currency` y `signature` como requeridos. | La documentación presenta campos `payer*` y `buyer*` solapados y no aclara si la cuenta del comercio permite que el checkout hospedado los capture sin que Tiza.ia los envíe. Confirmar el conjunto exigido para la cuenta; no añadir persistencia de esos datos. [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html) |
| Indicador sandbox | La tabla del formulario define `test=1` como modo de prueba y `test=0` como producción; la guía de despliegue también pide `0` para WebCheckout de producción. | El ejemplo de formulario que se describe como sandbox muestra `test=0`. Por esa contradicción, no fijar el indicador efectivo para una transacción sandbox hasta confirmarlo con PayU/la cuenta. [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html), [Desplegar a Producción](https://developers.payulatam.com/latam/es/docs/getting-started/deploy-to-production.html) |
| URL de producción | El formulario publica `https://checkout.payulatam.com/ppp-web-gateway-payu/`; la guía de producción incluye `https://checkout.payulatam.com/ppp-web-gateway-payu` sin barra final. | Las dos páginas oficiales difieren en la barra final. Verificar la URL canónica efectiva antes de habilitar producción; no derivar comportamiento de redirección. [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html), [Desplegar a Producción](https://developers.payulatam.com/latam/es/docs/getting-started/deploy-to-production.html) |

El formulario publica la URL sandbox `https://sandbox.checkout.payulatam.com/ppp-web-gateway-payu/`. Esto confirma el destino documentado, pero no resuelve el valor contradictorio de `test` para la cuenta sandbox. La confirmación del proveedor es un POST `application/x-www-form-urlencoded`, servidor a servidor, y su endpoint debe responder HTTP 200 sin HTML; no se reciben notificaciones para estados aún en proceso. [URL de Confirmación](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html), [Formulario de Pago](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html)

## Pendientes de verificación; no completar por inferencia

1. **Secreto de la firma de confirmación**: confirmar con PayU Colombia si el secreto HMAC que usa el receptor es `PAYU_API_KEY` o una clave separada. Mantener `PAYU_CONFIRMATION_HMAC_KEY` vacía y fallar de forma cerrada hasta resolverlo.
2. **Cancelación final autenticable**: confirmar si PayU envía un estado de cancelación en una notificación firmada. `ABANDONED_TRANSACTION` está documentado para la respuesta al navegador; no se debe usar para actualizar el pago desde el retorno.
3. **IVA y precio**: confirmar régimen tributario del comercio y si los precios de negocio incluyen impuestos; solo entonces fijar `tax` y `taxReturnBase`.
4. **Campos de comprador**: confirmar qué campos `payer*`/`buyer*` requiere la cuenta sandbox y si PayU los recoge en el checkout; no guardar datos personales financieros por defecto.
5. **Indicador de prueba**: confirmar el valor efectivo de `test` para WebCheckout sandbox porque la tabla y el ejemplo sandbox no coinciden.
6. **URL de producción**: confirmar la variante canónica con/sin barra final antes de permitir ambiente de producción.

## Referencias oficiales consultadas

- [Integración WebCheckout](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration.html)
- [Formulario de Pago: parámetros y firma](https://developers.payulatam.com/latam/es/docs/integrations/webcheckout-integration/payment-form.html)
- [URL de Respuesta](https://developers.payulatam.com/latam/es/docs/integrations/response-url.html)
- [URL de Confirmación: webhook, campos y firma](https://developers.payulatam.com/latam/es/docs/integrations/confirmation-url.html)
- [Códigos de Respuesta y Variables](https://developers.payulatam.com/latam/es/docs/getting-started/response-codes-and-variables.html)
- [Desplegar a Producción](https://developers.payulatam.com/latam/es/docs/getting-started/deploy-to-production.html)
- [Integraciones: API Key, API Login y firma](https://developers.payulatam.com/latam/es/docs/integrations.html)

La guía oficial de pruebas enlazada desde “Empezando...” respondió con error 503 durante la consulta; por tanto, no se derivan de ella campos, URLs o valores de prueba.
