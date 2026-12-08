# Tiza.ia

Plataforma web de **asesoría legal educativa con inteligencia artificial**. Un rector o directivo docente escribe una consulta jurídica del ámbito educativo y recibe una orientación generada por IA, dentro de una cuenta con inicio de sesión, datos cifrados y suscripción mensual.

Proyecto académico construido con **desarrollo guiado por especificaciones** (GitHub Spec Kit) y un agente de IA en la terminal. Las decisiones, planes y tareas de cada parte están en `specs/`.

> **Estado (diciembre de 2026):** las cuatro épicas están implementadas y probadas en local. El checkout real de PayU **no se pudo completar** con las credenciales públicas de pruebas (ver [Limitaciones](#limitaciones-conocidas)); el recorrido de pago completo se demuestra con una **pasarela simulada** solo para desarrollo (ver [Pago simulado](#pago-simulado-solo-desarrollo)). No está listo para producción ni para datos reales.

## Funcionalidades

| Parte | Qué hace | Carpeta de especificación |
|---|---|---|
| Consultas con IA | Envía la consulta a la API de Gemini y muestra la respuesta; cada conversación conserva su propio contexto; el historial se guarda 90 días y cada persona puede reabrir o eliminar sus consultas | `specs/001-consultas-ia/` |
| Épica 1: usuarios | Inicio y cierre de sesión con Auth0 (OpenID Connect), roles de suscriptor y administrador, cada usuario ve solo sus conversaciones | `specs/002-user-auth-access/` |
| Épica 2: interfaz | Identidad visual de Tiza.ia (paleta verde, Poppins y DM Sans, logo), diseño adaptable a celular | `specs/003-identidad-visual-interfaz/` |
| Épica 3: cifrado | Cifrado de mensajes y datos del perfil en la base de datos (Fernet/MultiFernet), migración reversible, rotación de claves, HTTPS configurable | `specs/004-proteccion-criptografica/` |
| Épica 4: pagos | Planes Básico ($20.000 COP/mes) y Avanzado ($100.000 COP/mes) con PayU, confirmaciones firmadas e idempotentes, acceso según la suscripción | `specs/005-suscripciones-pagos/` |

El plan Avanzado añade la **redacción de documentos** (`/documentos/`): resolución rectoral, acta del consejo directivo, circular o respuesta a derecho de petición, generados como borrador a partir de la descripción del caso. Cada borrador se guarda cifrado en el historial e incluye un aviso de revisión jurídica. El plan Básico solo accede a las consultas. La búsqueda sobre documentos propios no está implementada.

## Tecnologías

- Python 3.12 o superior y Django 5.2
- SQLite en desarrollo
- API de Google Gemini (modelo configurable por variable de entorno)
- Auth0 para la identidad (biblioteca Authlib)
- Biblioteca `cryptography` para el cifrado de campos
- PayU Colombia (WebCheckout) para los pagos
- HTML, CSS y JavaScript sin frameworks; fuentes Poppins y DM Sans con licencia OFL, servidas desde el propio proyecto

## Estructura del repositorio

```text
config/       Configuración de Django
consultas/    Aplicación principal (modelos, vistas, servicios, pruebas, estáticos)
specs/        Especificación, plan, tareas y notas de cada épica
docs/         Requerimientos y casos de negocio Lean de partida
assets/       Logo
.specify/     Plantillas y scripts de Spec Kit, y la constitución del proyecto
.github/      Habilidades del agente de IA
```

## Puesta en marcha (Windows, PowerShell)

1. Clonar el repositorio y entrar a la carpeta del proyecto.
2. Crear el entorno virtual e instalar las dependencias:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

3. Crear el archivo de configuración a partir de la plantilla:

```powershell
Copy-Item .env.example .env
```

4. Completar `.env` (ver la tabla de abajo). El archivo `.env` está en `.gitignore` y **nunca debe subirse a Git**.
5. Aplicar las migraciones y arrancar el servidor:

```powershell
python manage.py migrate
python manage.py runserver
```

6. Abrir **http://127.0.0.1:8000/**. Usa siempre `127.0.0.1` y no `localhost`: Auth0 los trata como orígenes distintos y el inicio de sesión falla si se mezclan.

### Variables de entorno

`.env.example` lista todas las variables. Las principales:

| Variable | Para qué sirve |
|---|---|
| `DJANGO_SECRET_KEY` | Clave interna de Django. Generar una propia: `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `GEMINI_API_KEY` | Llave de la API de Gemini (se crea en Google AI Studio) |
| `GEMINI_MODEL` | Código de un modelo de Gemini estable y disponible para tu cuenta; comprueba que el del ejemplo siga disponible |
| `GEMINI_TIMEOUT_SECONDS` | Tiempo máximo de espera a la IA |
| `CONVERSATION_TTL_MINUTES` | Minutos que se conserva una consulta sin actividad antes de eliminarse (por defecto 129600, es decir 90 días) |
| `AUTH0_DOMAIN`, `AUTH0_CLIENT_ID`, `AUTH0_CLIENT_SECRET` | Datos de tu aplicación en Auth0. El dominio va sin `https://` ni barra final |
| `ENCRYPTION_KEY` | Clave de cifrado de los datos. Generar con `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `ENCRYPTION_OLD_KEYS` | Claves anteriores, solo para descifrar tras una rotación |
| `DJANGO_HTTPS_ENABLED` | Activa redirección a HTTPS, HSTS y cookies seguras (solo en despliegues con HTTPS) |
| `PAYU_*` | Datos del comercio de PayU y modo de operación (`PAYU_ENV`, por defecto `sandbox`) |
| `PAYMENT_SIMULATOR_ENABLED` | `true` activa la pasarela de pago simulada. Solo con `DJANGO_DEBUG=true`; si no, la aplicación no arranca |

> **Guarda una copia de `ENCRYPTION_KEY` fuera del computador** (por ejemplo, en un administrador de contraseñas). Si se pierde, los datos cifrados con ella **no se pueden recuperar**.

### Configurar Auth0

Crear una aplicación de tipo **Regular Web Application** y registrar:

- **Allowed Callback URLs:** `http://127.0.0.1:8000/callback/`
- **Allowed Logout URLs:** `http://127.0.0.1:8000/`

### Rutas principales

| Ruta | Qué hace |
|---|---|
| `/` | Consultas jurídicas con IA (requiere sesión y suscripción activa) |
| `/login/` | Inicia sesión con Auth0 |
| `/cuenta/perfil/` | Completar el perfil institucional |
| `/suscripciones/` | Catálogo de planes |
| `/admin/` | Gestión de cuentas, solo administradores |

## Pruebas

```powershell
python manage.py test
```

Las pruebas fijan sus propios valores de configuración y no dependen del contenido de `.env`; no llaman a Gemini, Auth0 ni PayU. Al 8 de diciembre de 2026 pasaban 176 pruebas.

## Comandos de gestión

| Comando | Para qué |
|---|---|
| `python manage.py clean_expired_conversations` | Borra las conversaciones vencidas |
| `python manage.py rotate_encryption_keys` | Rota las claves de cifrado |
| `python manage.py provision_auth0_admin --subject "<Auth0-sub>"` | Crea el primer administrador, después de que esa cuenta haya iniciado sesión una vez |
| `python manage.py simular_confirmacion_payu` | Envía al servidor local una confirmación de pago firmada con claves de prueba, para probar sin exponer el equipo |

Cada comando se explica con más detalle en el `quickstart.md` de su épica.

## Pago simulado (solo desarrollo)

Para probar el recorrido completo sin PayU, define `PAYMENT_SIMULATOR_ENABLED=true` en `.env` (con `DJANGO_DEBUG=true`) y reinicia el servidor. Al elegir un plan, la aplicación muestra una página marcada como **SIMULACIÓN** con tres botones: pago aprobado, rechazado o expirado.

La simulación **no contacta a PayU ni cobra dinero**. Genera una confirmación firmada y la procesa con el mismo código de verificación que usa la confirmación real (firma, monto, moneda, idempotencia), de modo que el recorrido plan → pago → confirmación → suscripción es el real. Solo puede afectar a intentos creados por el propio simulador (referencia `SIM-…`), nunca a un pago real de PayU, y está desactivado por defecto.

## Seguridad y datos

- Las claves y los secretos solo se leen de variables de entorno; no hay ninguna en el código ni en el historial de Git.
- Las consultas y las respuestas se guardan cifradas en la base de datos.
- Las consultas se envían a **Google Gemini** para obtener la respuesta. En el nivel gratuito, Google puede usar ese contenido para mejorar sus productos. **No ingreses datos personales, de menores ni información confidencial**; usa casos inventados.
- No se almacenan datos de tarjetas ni datos bancarios: el pago se hace en la pasarela de PayU.
- El estado de una suscripción solo cambia con una confirmación del proveedor cuya firma se verifica, y cada confirmación se procesa una sola vez.

## Limitaciones conocidas

- **PayU, sin prueba de pago real.** El checkout del sandbox respondió `Invalid Sign` incluso con el ejemplo oficial de la documentación, y la API respondió `Credenciales inválidas` con las credenciales públicas de pruebas, por lo que parece un problema de esas credenciales y no del código. El formulario firma con SHA256 simple (coincide con el ejemplo oficial); un pago real requiere una cuenta propia de PayU. Lo que sí se validó: el recorrido completo con la pasarela simulada, la activación de la suscripción con una confirmación firmada, y las pruebas automáticas de firma, monto, duplicados y acceso. Hay seis supuestos por validar con PayU antes de producción (secreto de firma de la confirmación, estado de cancelación, IVA, datos obligatorios del comprador, indicador sandbox y URL de producción). Registro detallado en `specs/005-suscripciones-pagos/`.
- **URL de retorno local.** El firewall de PayU rechazaba una `responseUrl` en `127.0.0.1`, así que en local el formulario la omite y el usuario vuelve a Tiza.ia manualmente.
- **Confirmaciones de PayU en local.** PayU no puede llamar a un equipo local; por eso se prueban con el comando `simular_confirmacion_payu`.
- **Producción.** No desplegar con datos reales mientras no estén resueltos los puntos de PayU, HTTPS y la gestión de claves.
- **Formato de las respuestas.** Se muestran negritas, cursivas y listas; los títulos Markdown y las líneas horizontales aparecen como texto.

## Desarrollo con Spec Kit

El proyecto se construyó con el flujo de GitHub Spec Kit: constitución, especificación, plan, tareas e implementación. Las reglas del proyecto están en `.specify/memory/constitution.md`:

1. Stack Python y Django con herramientas gratuitas.
2. Identidad delegada en Auth0 y ningún secreto en texto plano.
3. Aislamiento de datos por usuario y ningún dato bancario almacenado.
4. API REST con JSON y código en capas.
5. Pruebas obligatorias para cada funcionalidad.

## Licencias

Las fuentes Poppins y DM Sans se distribuyen con licencia SIL Open Font License; sus textos están junto a los archivos en `consultas/static/consultas/fonts/`.
