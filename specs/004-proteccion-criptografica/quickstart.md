# Inicio rápido: cifrado de campos y HTTPS

Esta guía valida el diseño de protección de datos de Tiza.ia. No usar información real en las pruebas; ninguna clave real debe ponerse en Git, mensajes, capturas o historial de terminal compartido.

## Requisitos

- Python 3.12 o superior y las dependencias de `requirements.txt`, incluida `cryptography`.
- Una copia de seguridad verificable de la base y una copia de seguridad segura de las claves antes de migrar datos existentes.
- Una clave activa disponible en el entorno local de Tiza.ia. Las pruebas Django usan claves sintéticas propias y no llaman a Auth0 ni a Gemini.

## Generar y proteger la clave

Genera una clave Fernet desde un terminal local privado:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Guarda el valor generado en el `.env` local como `ENCRYPTION_KEY`. No lo imprimas de nuevo, no lo adjuntes a la base de datos, no lo incluyas en Git y no lo compartas. Guarda una copia de respaldo en un medio independiente, cifrado y accesible solo a responsables autorizados. **Perder la clave y todas sus copias vuelve irrecuperables los datos cifrados.**

La configuración local incluye:

```dotenv
ENCRYPTION_KEY=<clave-generada-en-terminal-privado>
ENCRYPTION_OLD_KEYS=
DJANGO_HTTPS_ENABLED=false
```

Reemplaza el marcador por la clave generada solo en tu `.env` local. En `.env.example`, `ENCRYPTION_KEY` y `ENCRYPTION_OLD_KEYS` permanecen vacíos; `DJANGO_HTTPS_ENABLED` queda en `false` para desarrollo. Nunca se copia una clave real al ejemplo. `ENCRYPTION_OLD_KEYS` permanece vacío en una instalación nueva; durante una rotación contiene las claves anteriores separadas por coma y se usa solo para descifrar.

## Migrar registros existentes

1. Detén el proceso de aplicación y crea respaldos independientes de la base y de las claves.
2. Configura la clave activa y verifica que se puede recuperar desde el respaldo seguro.
3. Ejecuta las migraciones en el entorno previsto:

   ```powershell
   python manage.py migrate
   ```

4. Ejecuta las pruebas de almacenamiento directo y recuperación autorizada descritas abajo antes de volver a habilitar el tráfico.

La migración de datos necesita la clave. Si falta o no es válida, debe detenerse antes de cambiar los registros; no se permite continuar guardando texto claro. La reversión de la migración requiere una clave capaz de descifrar todos los tokens y devuelve esos valores al formato de texto claro anterior. Debe usarse únicamente en un rollback controlado, con respaldo y sin seguir sirviendo datos desde el código de cifrado.

## Rotar claves

1. Genera y respalda una clave nueva; úsala como `ENCRYPTION_KEY`.
2. Añade la clave anterior a `ENCRYPTION_OLD_KEYS` para permitir descifrar registros y respaldos existentes.
3. Ejecuta la herramienta de rotación incluida por la implementación; verifica el resultado agregado y recupera una muestra de prueba con la clave nueva.
4. Conserva la clave anterior hasta verificar la rotación y la política de respaldos. Retírala solo cuando ningún registro ni respaldo requiera esa clave.

Las claves anteriores nunca se usan para crear nuevos tokens. Si se pierde una clave que aún protege datos, esos datos no se pueden recuperar.

## HTTPS

En desarrollo local, conserva `DJANGO_HTTPS_ENABLED=false` y abre `http://127.0.0.1:8000`; las cookies no son `Secure` y no se fuerza una redirección.

En producción:

- Configura `DJANGO_HTTPS_ENABLED=true` y `DEBUG=False`.
- Confirma que el dominio y la terminación HTTPS del proxy estén listos antes de activar HSTS.
- Usa `SECURE_PROXY_SSL_HEADER` únicamente si el proxy de confianza elimina o controla la cabecera recibida y establece su propio valor; de lo contrario, no confíes en esa cabecera.
- Verifica redirección HTTPS, HSTS y cookies de sesión/CSRF seguras antes de admitir datos reales.

Con `DEBUG=False` y HTTPS desactivado, la configuración debe fallar de manera explícita para impedir una publicación insegura.

## Validación automatizada

En PowerShell, desde la raíz del proyecto:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
$env:DJANGO_SECRET_KEY = "clave-django-sintetica-local"
$env:DJANGO_DEBUG = "True"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,testserver"
$env:DJANGO_HTTPS_ENABLED = "false"
$env:AUTH0_DOMAIN = "auth0-prueba.example.test"
$env:AUTH0_CLIENT_ID = "auth0-cliente-sintetico"
$env:AUTH0_CLIENT_SECRET = "auth0-secreto-sintetico"
$env:GEMINI_API_KEY = "gemini-clave-sintetica"
$env:GEMINI_MODEL = "modelo-de-prueba"
$env:GEMINI_TIMEOUT_SECONDS = "3"
$env:CONVERSATION_TTL_MINUTES = "10"
$env:ENCRYPTION_KEY = (& ".venv\Scripts\python.exe" -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
$env:ENCRYPTION_OLD_KEYS = ""
& ".venv\Scripts\python.exe" manage.py test
```

Las pruebas relevantes son:

- `consultas.tests.test_encryption`: cifrado autenticado, alteración, ausencia de clave y rotación.
- `consultas.tests.test_encrypted_fields`: contenido crudo ilegible, recuperación ORM, falla cerrada y límites de perfil.
- `consultas.tests.test_encryption_views`: recuperación autorizada, error controlado sin clave y ausencia de datos sensibles en respuestas o registros.
- `consultas.tests.test_encryption_migrations`: migración y reversión con claves sintéticas en la base temporal de Django, incluida la falla sin modificar datos cuando falta la clave.
- `consultas.tests.test_key_rotation`: nueva clave para cifrar, claves anteriores solo para descifrar y salida agregada.
- `consultas.tests.test_https_settings`: HTTP local con el interruptor apagado y redirección/HSTS/cookies seguras con el interruptor encendido.

`PYTHON_DOTENV_DISABLED=1` impide cargar el `.env` local durante la validación. El comando usa valores sintéticos y una clave Fernet efímera; cada prueba fija sus propios valores con `override_settings`. Auth0 y Gemini se sustituyen por dobles o solicitudes simuladas: ninguna prueba contacta esos servicios. Las pruebas inspeccionan la base temporal directamente para confirmar que los campos contienen tokens y no cadenas centinela en claro, y verifican que las vistas autorizadas recuperan el texto íntegro.

## Límites conocidos

- El cifrado de campos no permite buscar consultas, respuestas, nombres o instituciones por su contenido.
- La consulta y el contexto anterior se envían en texto claro a Gemini para producir la respuesta, como en el flujo existente. Este diseño no oculta el contenido al proveedor durante esa operación.
- Los IDs, roles, secuencias, fechas, propiedad y metadatos de identidad que no forman parte de los campos cifrados continúan visibles en la base.
