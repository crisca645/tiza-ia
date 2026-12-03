# Guía de validación local: Suscripciones y PayU

## Objetivo y límites

Esta guía valida los planes, el formulario WebCheckout, la recepción de notificaciones, la idempotencia y el acceso a consultas. El camino local firmado se ejecuta dentro del proceso Django con `django.test.Client`: no abre un puerto, no publica el computador en Internet y no llama a PayU ni a Gemini.

Para probar el checkout real de PayU se requiere una cuenta comercial y credenciales sandbox de PayU. No usar credenciales de producción ni completar una compra real como parte de las pruebas locales.

## Configuración

1. Usa una base de pruebas o de desarrollo no productiva y ejecuta las migraciones solo en ese entorno.
2. Obtén `PAYU_MERCHANT_ID`, `PAYU_ACCOUNT_ID` y `PAYU_API_KEY` de la configuración sandbox del comercio. No los incluyas en código, Git, capturas, argumentos visibles de comandos ni registros.
3. Configura `PAYU_ENVIRONMENT=sandbox`. Para una navegación del navegador al equipo local, la URL de retorno puede apuntar a `http://127.0.0.1:8000/suscripciones/pagos/retorno/`. No configures la URL de confirmación de PayU hacia localhost: PayU documenta que su servicio no puede llamar a localhost o a una intranet.
4. En pruebas automatizadas, fija la clave PayU y las demás variables mediante `override_settings`; no dependas de valores del equipo ni de `.env`.

## Pruebas automatizadas sin servicios externos

En PowerShell, ejecuta la suite con valores sintéticos y sin cargar `.env`:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:DJANGO_SECRET_KEY = "clave-sintetica-solo-pruebas"
$env:PAYU_ENVIRONMENT = "sandbox"
.\.venv\Scripts\python.exe manage.py test
```

Las pruebas nuevas fijan con `override_settings` sus propias credenciales y URLs, generan las firmas con datos sintéticos y usan dobles de PayU. Deben cubrir:

- Planes/precios y generación de formulario con firma sin exponer la API Key.
- Notificación aprobada, rechazada, expiración, pendiente, firma inválida, monto/moneda incorrectos y notificación repetida.
- El retorno `GET` no cambia intento, suscripción ni acceso aunque sus parámetros indiquen aprobación.
- El endpoint de consultas deniega el acceso cuando no hay un periodo vigente y permite acceso únicamente al propietario con permisos existentes y suscripción activa.
- Los registros no incluyen el cuerpo de notificación ni datos de tarjeta, comprador o banco.

## Simulación local de una confirmación firmada

Para probar el endpoint sin hacer que PayU alcance el computador:

1. Inicia un intento de pago local para una cuenta de prueba y copia su referencia local desde la respuesta del entorno de pruebas; no copies secretos.
2. Define en el entorno de la consola los valores sandbox del comercio y `PAYU_ENVIRONMENT=sandbox`. El simulador usa `PAYU_API_KEY` para la firma del formulario y `PAYU_CONFIRMATION_HMAC_KEY` para firmar la notificación local; define ambas con valores sandbox/sintéticos según lo que PayU confirme para el comercio.
3. Ejecuta el comando local previsto:

   ```powershell
   .\.venv\Scripts\python.exe manage.py simular_confirmacion_payu --referencia <referencia-de-prueba> --estado aprobado
   ```

   El comando construye un POST `application/x-www-form-urlencoded`, calcula la firma con la configuración sandbox y entrega la solicitud mediante `django.test.Client` a la vista local. Debe negarse a ejecutar si el entorno no es `sandbox`. No inicia servidor, no abre un puerto y no transmite información a PayU. Si PayU confirma que el mismo secreto sirve para ambas firmas, ambas variables pueden usar el mismo valor de sandbox.

4. Comprueba que el resultado de pago queda aprobado y que se crea un único periodo para el plan y la cuenta de prueba.
5. Repite el comando con la misma referencia/transacción para confirmar que no crea otra concesión.
6. Ejecuta variantes rechazadas y expiradas según los estados documentados (`state_pol=6` y `state_pol=5`), y una firma alterada y un monto distinto. Ninguno debe conceder acceso.
7. Deja un intento sin notificación para comprobar que permanece pendiente.

**Límite importante**: PayU no documenta en las fuentes consultadas un estado final de cancelación firmado distinto de declinado o expirado. La prueba unitaria de un estado de dominio `cancelled` puede usar el doble, pero no se debe presentar una carga sintética como formato real de PayU. La integración no debe cambiar una notificación a cancelada hasta confirmar ese contrato con PayU.

El código real de PayU para un webhook aprobado documentado es `state_pol=4`; la clasificación de rechazo y expiración utiliza `6` y `5`, respectivamente. Los campos, la firma y el formato se describen en [payment-flow.md](contracts/payment-flow.md) y [research.md](research.md).

## Validación opcional del checkout sandbox

Cuando las verificaciones pendientes sobre datos de comprador, IVA y el indicador de modo de prueba estén resueltas:

1. Mantén `PAYU_ENVIRONMENT=sandbox` y configura únicamente credenciales sandbox.
2. Confirma los valores del comercio, cuenta COP, `test` y URLs contra la cuenta sandbox y la documentación/soporte de PayU; la documentación oficial consultada presenta inconsistencias en esos puntos. El formulario oficial publica `https://sandbox.checkout.payulatam.com/ppp-web-gateway-payu/` para sandbox.
3. Abre Tiza.ia localmente, elige un plan y comprueba que el navegador sale a `https://sandbox.checkout.payulatam.com/ppp-web-gateway-payu/` y que la API Key no aparece en el HTML.
4. El navegador puede regresar a `127.0.0.1`; la notificación servidor a servidor no. Sin URL pública, el resultado permanecerá pendiente y se valida localmente con el simulador firmado anterior.
5. No actives producción hasta confirmar el tratamiento tributario, campos obligatorios, indicador sandbox y URL de producción.

## Túneles públicos: riesgos

Un túnel hace que un servicio local sea alcanzable desde Internet y deja expuestas las rutas del servidor de desarrollo, no solo el endpoint PayU. Puede facilitar solicitudes maliciosas, exposición de información de prueba, errores de configuración o acceso a herramientas de desarrollo. No es necesario para la simulación local. Si se usa excepcionalmente para una prueba sandbox:

- No expongas credenciales de producción, datos personales ni conversaciones reales.
- Desactiva el modo de depuración y cualquier herramienta administrativa que no deba ser pública.
- Usa solo la URL temporal necesaria, comprueba la firma en cada notificación y detén el túnel inmediatamente al terminar.
- No confíes en la IP de origen como sustituto de la firma; si se aplica una lista de IP, manténla según la documentación oficial vigente.
- Rota las credenciales sandbox si pudieron quedar expuestas.
