# Guía de validación local: Suscripciones y PayU

## Objetivo y límites

La suite automatizada cubre catálogo, formulario firmado, retorno informativo, confirmaciones, idempotencia y acceso a consultas. La confirmación local se envía dentro del proceso Django mediante `django.test.Client`; no inicia un servidor, no abre puertos, no usa sockets y no llama a PayU, Auth0 ni Gemini.

El comando manual descrito abajo requiere una base local ya migrada y un intento sandbox pendiente. No se ejecutó ni se migró la base de desarrollo como parte de esta implementación. Para una prueba real de checkout se necesitan credenciales sandbox del comercio; no usar credenciales de producción.

## Configuración

- `PAYU_ENV` vale `sandbox` por defecto. El formulario sandbox se envía al destino oficial publicado en [research.md](research.md) y usa `test=1` conforme al supuesto de implementación.
- `PAYU_MERCHANT_ID`, `PAYU_ACCOUNT_ID`, `PAYU_API_KEY`, `PAYU_CONFIRMATION_SECRET`, `PAYU_RESPONSE_URL` y `PAYU_CONFIRMATION_URL` se leen de variables de entorno. Los secretos no deben ir al código, Git, capturas, argumentos visibles ni registros.
- Para una navegación del navegador al equipo local, la URL de retorno puede apuntar a `http://127.0.0.1:8000/suscripciones/pagos/retorno/`. PayU no puede llamar a localhost o a una intranet; no configures ahí la URL de confirmación.
- Si `PAYU_ENV=production`, Django exige `PAYU_PRODUCTION_URL` explícita, HTTPS y verificada. No hay un destino de producción predeterminado en el código.

## Pruebas automatizadas sin servicios externos

En PowerShell, ejecuta la suite con un entorno sintético y sin cargar `.env`:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:DJANGO_SECRET_KEY = "django-sintetico-solo-pruebas"
$env:DJANGO_DEBUG = "true"
$env:DJANGO_ALLOWED_HOSTS = "testserver"
$env:AUTH0_DOMAIN = "auth0-pruebas.synthetic.test"
$env:AUTH0_CLIENT_ID = "auth0-id-sintetico"
$env:AUTH0_CLIENT_SECRET = "auth0-secreto-sintetico"
$env:GEMINI_API_KEY = "gemini-clave-sintetica"
$env:GEMINI_MODEL = "gemini-modelo-sintetico"
$env:GEMINI_TIMEOUT_SECONDS = "5"
$env:CONVERSATION_TTL_MINUTES = "20"
$env:ENCRYPTION_KEY = (& .\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())").Trim()
$env:ENCRYPTION_OLD_KEYS = ""
$env:DJANGO_HTTPS_ENABLED = "false"
$env:PAYU_ENV = "sandbox"
$env:PAYU_MERCHANT_ID = "123456"
$env:PAYU_ACCOUNT_ID = "654321"
$env:PAYU_API_KEY = "api-key-sintetica"
$env:PAYU_CONFIRMATION_SECRET = "secreto-hmac-sintetico"
$env:PAYU_RESPONSE_URL = "https://tiza-pruebas.synthetic.test/retorno/"
$env:PAYU_CONFIRMATION_URL = "https://tiza-pruebas.synthetic.test/confirmacion/"
$env:PAYU_PRODUCTION_URL = ""
.\.venv\Scripts\python.exe manage.py test
```

El comando genera una clave Fernet sintética solo para la consola de pruebas; nunca la uses como clave de desarrollo o producción. Cada prueba fija sus propios valores mediante `override_settings` o el entorno de la prueba. Las pruebas usan dobles y firmas sintéticas; no deben leer `.env` ni contactar servicios externos.

La cobertura comprueba:

- Precios del catálogo, formulario firmado y ausencia de API Key/datos de tarjeta en el HTML.
- Estados aprobados (`state_pol=4`), rechazados (`6`), expirados (`5`) y desconocidos (pendientes); firma, comercio, referencia, monto y moneda inválidos; duplicados e idempotencia.
- Retorno `GET` que no modifica estado ni concede acceso, incluso cuando el navegador afirma aprobación o abandono.
- API y página de consultas bloqueadas sin un periodo propio vigente; Gemini no se invoca al denegar.
- Registros sin cuerpo completo, firma, secretos o datos de tarjeta.

## Simulación local de una confirmación firmada

Esta alternativa evita exponer el equipo a Internet y no necesita que PayU alcance localhost:

1. En una base local descartable que ya tenga aplicadas las migraciones necesarias, crea mediante el flujo de compra un intento sandbox pendiente y anota su `reference_sale`. No completes ni envíes el formulario al proveedor.
2. En la misma consola, deshabilita la carga de `.env` y configura valores **sintéticos**. Esto asegura que Django no lea el archivo local ni cargue credenciales del comercio:

   ```powershell
   $env:PYTHON_DOTENV_DISABLED = "1"
   $env:DJANGO_SECRET_KEY = "django-local-sintetico"
   $env:DJANGO_DEBUG = "true"
   $env:DJANGO_ALLOWED_HOSTS = "testserver"
   $env:AUTH0_DOMAIN = "auth0-local.synthetic.test"
   $env:AUTH0_CLIENT_ID = "auth0-local-sintetico"
   $env:AUTH0_CLIENT_SECRET = "auth0-local-sintetico"
   $env:GEMINI_API_KEY = "gemini-local-sintetica"
   $env:GEMINI_MODEL = "gemini-local-sintetico"
   $env:GEMINI_TIMEOUT_SECONDS = "5"
   $env:CONVERSATION_TTL_MINUTES = "20"
   $env:ENCRYPTION_KEY = (& .\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())").Trim()
   $env:ENCRYPTION_OLD_KEYS = ""
   $env:DJANGO_HTTPS_ENABLED = "false"
   $env:PAYU_ENV = "sandbox"
   $env:PAYU_TEST_MERCHANT_ID = "909090"
   $env:PAYU_TEST_API_KEY = "api-key-local-sintetica"
   $env:PAYU_TEST_CONFIRMATION_SECRET = "secreto-local-sintetico"
   ```

   El comando solo lee `PAYU_TEST_MERCHANT_ID`, `PAYU_TEST_API_KEY` y `PAYU_TEST_CONFIRMATION_SECRET`; si se omite este último, usa la API Key sintética. Nunca toma las credenciales normales `PAYU_MERCHANT_ID`, `PAYU_API_KEY` o `PAYU_CONFIRMATION_SECRET`.

3. Envía la confirmación firmada al endpoint dentro del proceso:

   ```powershell
   .\.venv\Scripts\python.exe manage.py simular_confirmacion_payu --reference-sale <referencia-de-prueba> --state-pol 4
   ```

   Usa `--state-pol 6` para rechazo o `--state-pol 5` para expiración. El comando requiere un intento sandbox pendiente; procesa la respuesta con `django.test.Client`, no inicia servidor ni abre sockets, y muestra únicamente el resultado. No admite `PAYU_ENV=production`.

4. Comprueba el estado persistido del intento y que solo la confirmación aprobada concede un periodo. Las pruebas automatizadas cubren además firmas inválidas, montos incoherentes, duplicados y códigos desconocidos sin necesidad de crear notificaciones manualmente.

La base de desarrollo no se migró ni se usó durante la implementación. No ejecutes una migración sobre ella para probar el comando sin respaldo y autorización explícita.

## Recorrido completo con la pasarela simulada (2026-12-08)

1. Añade `PAYMENT_SIMULATOR_ENABLED=true` a `.env` (requiere `DJANGO_DEBUG=true`) y reinicia el servidor.
2. Entra a `/suscripciones/`, elige un plan y verás la página **SIMULACIÓN de pago**.
3. Pulsa *Simular pago aprobado*, *rechazado* o *expirado*. El resultado se guarda con la misma lógica de confirmación firmada que usa PayU y se muestra en la página de resultado.
4. Tras un pago aprobado, la suscripción queda activa y las consultas funcionan.

Las pruebas automáticas (`consultas/tests/test_payment_simulator.py`) cubren aprobación, rechazo, expiración, doble uso, usuario ajeno, intentos reales y el simulador desactivado o sin `DEBUG`.

## Decisiones aún por validar antes de producción

La implementación sigue supuestos indicados por el usuario: `PAYU_CONFIRMATION_SECRET` (o `PAYU_API_KEY` como fallback) para HMAC; solo `state_pol=4` aprueba; `6` rechaza y `5` expira; otros estados quedan pendientes; precios finales con `tax=0` y `taxReturnBase=0`; checkout recibe solo nombre y correo Auth0; sandbox usa `test=1`. PayU no aclara todos estos puntos para la cuenta del comercio. También debe verificarse la URL de producción con el comercio; en producción se requiere configurarla expresamente en `PAYU_PRODUCTION_URL`. Véase [research.md](research.md).

La cancelación del navegador solo muestra un mensaje y nunca cambia el intento. No se ha verificado un estado final firmado de cancelación.

## Resultado de revisión automática

Validación de implementación: `python manage.py test` pasó **152 pruebas** dos veces, con `PYTHON_DOTENV_DISABLED=1` y valores sintéticos distintos para Django, Auth0, Gemini, cifrado y PayU. `python manage.py check` no reportó problemas y `makemigrations --check --dry-run` indicó que no hay cambios pendientes.

Estas comprobaciones no ejecutaron `migrate` sobre `db.sqlite3`, no iniciaron `runserver` y no llamaron a PayU, Auth0 ni Gemini. La validación manual del checkout y las tareas manuales del usuario siguen pendientes.

## Túneles públicos: riesgos

Un túnel hace que el servidor local sea accesible desde Internet y puede exponer más rutas que la confirmación de PayU, incluidos endpoints de desarrollo y datos de prueba. No hace falta para la simulación local. Si se usa excepcionalmente para un pago sandbox:

- No expongas credenciales de producción, datos personales ni conversaciones reales.
- Desactiva el modo de depuración y herramientas administrativas no destinadas a Internet.
- Limita el tiempo de exposición, valida cada firma y apaga el túnel al terminar.
- No confíes en la IP de origen como sustituto de la firma.
- Rota las credenciales sandbox si pudieron quedar expuestas.

## Registro de validación manual (2026-12-04)
- Credenciales públicas de pruebas de PayU en .env; migraciones 0005 y 0006 aplicadas con respaldo previo.
- Inicio de pago: la app llega al checkout de pruebas de PayU; se omite responseUrl local porque el firewall de PayU devolvía 403.
- Limitación: el checkout responde Invalid Sign incluso con el ejemplo oficial de la documentación, y la API responde Credenciales inválidas al PING. No se pudo completar un pago en el sandbox.
- Confirmación simulada y firmada (state_pol=4): suscripción activada (un mes de vigencia) y consulta con IA permitida. La repetición de la confirmación la cubren las pruebas automáticas; no se probó en vivo.
- Pendiente: pago de pruebas de punta a punta con credenciales válidas de PayU y validar los supuestos de research.md antes de producción.
