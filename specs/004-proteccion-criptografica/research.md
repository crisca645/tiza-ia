# Investigación: protección criptográfica de la información

**Fecha de consulta**: 2026-12-03

## Decisión: `cryptography` con Fernet y MultiFernet

**Decisión**: Incorporar la biblioteca Python `cryptography` y usar su receta de alto nivel Fernet para cifrar y autenticar los valores de `Message.content`, `ExternalIdentity.name` y `ExternalIdentity.institution`. Usar MultiFernet para leer con la clave activa y las anteriores, escribir únicamente con la clave activa y rotar tokens existentes sin crear un algoritmo propio.

**Fundamento**:

- La documentación oficial presenta Fernet como cifrado simétrico autenticado: el contenido cifrado no se puede leer ni modificar sin la clave. Los datos se validan antes de devolver el texto descifrado.
- MultiFernet escribe usando la primera clave configurada e intenta descifrar con las claves de la lista; agregar una clave nueva al inicio permite que las anteriores sigan siendo de solo lectura durante la transición.
- PyPI registra la versión 51.0.0, verificada el 2026-12-02, con soporte de Python 3.9 o superior —incluye Python 3.12— y expresión de licencia `Apache-2.0 OR BSD-3-Clause`. Es una dependencia gratuita, de uso extendido y mantenida por Python Cryptographic Authority.
- Una receta de alto nivel reduce el riesgo de diseñar formatos, nonces y verificaciones criptográficas manualmente. El rango previsto para `requirements.txt` es `cryptography>=45,<52`; el incremento mayor se revisará antes de actualizarlo.

**Manejo de claves**:

- `ENCRYPTION_KEY` contiene la clave activa y única clave usada para cifrar valores nuevos.
- `ENCRYPTION_OLD_KEYS` contiene, separadas por coma, las claves anteriores que siguen autorizadas únicamente para descifrar. Se añade esta variable para implementar la rotación solicitada; ambas variables quedan vacías en `.env.example`.
- Las claves Fernet son valores URL-safe Base64 generados por la propia biblioteca. Se generan fuera del código, se guardan localmente en `.env` y se respaldan por separado de la base de datos en un medio protegido y con acceso limitado.
- Perder todas las claves capaces de abrir un token hace irrecuperable su contenido. Quien tenga una clave válida puede leer y producir tokens autenticados, por lo que la clave no debe registrarse, adjuntarse a respaldos de datos ni incluirse en Git.
- Para rotar: generar una clave nueva; configurarla como `ENCRYPTION_KEY`; mover la anterior a `ENCRYPTION_OLD_KEYS`; desplegar y reescribir los tokens con la clave activa; verificar la cantidad de registros rotados y una restauración de respaldo; retirar la clave antigua solo cuando ningún token ni respaldo operativo dependa de ella.

**Alternativas consideradas**:

- Usar directamente un primitivo de bajo nivel como AES-GCM: descartado para esta primera versión porque requeriría mantener manualmente el formato, los nonces, la autenticación y la estrategia de rotación.
- Confiar solo en el cifrado del volumen o del archivo de base de datos: descartado como control único porque no impide leer los campos mediante una consulta directa a la base ya abierta.
- Implementar un algoritmo o formato criptográfico propio: descartado explícitamente por el alcance y por aumentar el riesgo de errores.

## Límites y decisiones de privacidad

- Fernet agrega tamaño al texto almacenado y su token incluye en claro una marca de tiempo de creación; no protege metadatos como propietario, secuencia, fechas, roles, IDs, `issuer` o `subject`. El alcance de esta entrega es el contenido de mensajes y los datos de nombre e institución del perfil, no esos metadatos.
- El contenido cifrado no se puede buscar por su texto original. La aplicación conservará consultas por campos no cifrados, como propietario, identificador y fecha, pero no búsquedas de texto, filtros, índices ni ordenamientos por `Message.content`, nombre o institución.
- En el flujo existente, la consulta del usuario y el contexto previo de mensajes se envían a Gemini para generar la respuesta. El cifrado en la base de Tiza.ia no oculta ese contenido al proveedor durante esa operación y no constituye cifrado de extremo a extremo.
- La biblioteca descifra el valor en el proceso de Django para que las vistas autorizadas lo presenten. El control de propiedad existente debe ejecutarse antes de devolver contenido; el cifrado de campos no reemplaza autenticación ni autorización.
- El modelo actual no persiste adjuntos. Si Tiza.ia incorpora archivos o imágenes posteriormente, se requerirá una decisión de cifrado específica para esos elementos en lugar de tratar archivos grandes como simples campos de texto.
- El rollback de la migración de datos requiere una clave válida y restaura los valores en texto claro para que el código previo pueda leerlos. Es una operación de rollback controlada, no un estado de despliegue aceptable con datos reales.

## Decisión: HTTPS condicional en Django

**Decisión**: Introducir `DJANGO_HTTPS_ENABLED`, desactivada por defecto para desarrollo local y obligatoria con `DEBUG=False`. Cuando está activada, configurar redirección HTTPS, HSTS por un año (`SECURE_HSTS_SECONDS=31536000`) y cookies de sesión/CSRF seguras mediante las protecciones existentes de Django y `SecurityMiddleware`. No incluir subdominios ni activar precarga HSTS hasta confirmar que todos los nombres de dominio implicados usan HTTPS.

**Fundamento**: La guía de seguridad de Django recomienda HTTPS, la redirección de tráfico HTTP, cookies `Secure` y HSTS. Django advierte que `SECURE_PROXY_SSL_HEADER` solo debe configurarse cuando se comprende y confía en el proxy que establece esa cabecera; el despliegue debe verificar la terminación TLS y evitar bucles de redirección.

**Alternativas consideradas**:

- Activar redirección y cookies seguras incondicionalmente: descartado porque impediría el desarrollo local solicitado sobre `http://127.0.0.1:8000`.
- Dejar HTTPS únicamente al servidor frontal sin configurar Django: descartado porque no cubriría la exigencia de configuración en Django ni cookies seguras.
- Activar HSTS antes de confirmar HTTPS en el dominio: descartado porque el navegador puede recordar la política; HSTS se activa solo junto al interruptor de publicación verificada.

## Revisión de la implementación

- `consultas.services.encryption` centraliza el marcador `enc:v1:`, Fernet, MultiFernet, la clave activa y las anteriores de solo lectura.
- `consultas.fields` cifra los valores no vacíos al escribir y los descifra al leer. Los valores vacíos de nombre e institución se mantienen vacíos porque no contienen información que proteger; el contenido de mensajes vacío continúa rechazado por las validaciones existentes.
- `consultas/migrations/0004_encrypt_sensitive_data.py` amplía primero las columnas de perfil, protege los registros históricos en una operación atómica y después instala los campos cifrados. Las operaciones de ida y vuelta requieren una clave válida cuando existen datos que transformar.
- `consultas/management/commands/rotate_encryption_keys.py` reescribe los tokens con la clave activa, falla sin modificar registros si la configuración es inválida y solo informa el total procesado.
- Las vistas validan la disponibilidad criptográfica antes de invocar Gemini o guardar un turno; los errores de protección responden con un mensaje genérico y registran únicamente un código operativo.

## Fuentes consultadas

- [Fernet y MultiFernet, documentación oficial de `cryptography`](https://cryptography.io/en/latest/fernet/) — cifrado autenticado, validación de tokens, generación y pérdida de claves, rotación con clave primaria y claves anteriores.
- [`cryptography` en PyPI](https://pypi.org/project/cryptography/) — mantenimiento, compatibilidad Python, versión publicada y licencia.
- [Seguridad en Django 5.2](https://docs.djangoproject.com/en/5.2/topics/security/#ssl-https) — HTTPS, redirección, cookies seguras, HSTS y precaución con proxies.
- [Ajuste `SECURE_SSL_REDIRECT` en Django 5.2](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-ssl-redirect) — redirección de HTTP a HTTPS.
- [Ajuste `SECURE_PROXY_SSL_HEADER` en Django 5.2](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header) — advertencias al confiar en cabeceras de un proxy.
- Código existente de `consultas.views.api_consultas` y `consultas.services.gemini.GeminiService` — el texto de consulta y los mensajes de contexto se envían a Gemini antes de guardar el turno.
