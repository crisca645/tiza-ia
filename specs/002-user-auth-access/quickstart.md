# Inicio rápido: Auth0, sesión Django y pruebas

Guía de configuración y validación local para la funcionalidad 002. No se requiere ni se debe
compartir ninguna credencial con el equipo o con Git. No usar información real o sensible en las
pruebas locales.

## Requisitos

- Python 3.12 o superior (Python 3.13 previsto localmente).
- Dependencias instaladas desde `requirements.txt`, incluida Authlib.
- Cuenta Auth0 Free. La página de precios consultada anuncia un nivel gratuito de USD 0 y hasta
  25.000 usuarios activos mensuales; revisar límites y condiciones vigentes antes de registrar
  datos o desplegar.

## Crear la aplicación en Auth0

1. Inicia sesión en el [dashboard de Auth0](https://manage.auth0.com/) con un tenant del plan Free.
2. En **Applications**, crea una aplicación de tipo **Regular Web Application**. El flujo usa
   `client_secret`, por lo que la aplicación es confidencial y el secreto solo vive en el servidor.
3. En **Settings**, registra estas URLs para el entorno local:

   | Campo de Auth0 | URL |
   |---|---|
   | Allowed Callback URLs | `http://127.0.0.1:8000/callback/` |
   | Allowed Logout URLs | `http://127.0.0.1:8000/` |
   | Allowed Web Origins | `http://127.0.0.1:8000` |

4. Guarda el **Domain**, **Client ID** y **Client Secret** de esa aplicación. No los incluyas en
   capturas, colecciones Postman, mensajes ni commits.
5. Auth0 Universal Login permite registrar identidades en el proveedor. En Tiza.ia se solicitará
   la institución si aún no está en el perfil local; el rol inicial será suscriptor.

## Preparar el entorno local

En PowerShell, desde la raíz del proyecto:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edita `.env` localmente y completa los nombres indicados. No leas ni imprimas sus valores en
comandos o logs:

```dotenv
DJANGO_SECRET_KEY=
AUTH0_DOMAIN=
AUTH0_CLIENT_ID=
AUTH0_CLIENT_SECRET=
GEMINI_API_KEY=
```

`AUTH0_DOMAIN` es el dominio del tenant (sin `https://` ni barra final). `settings.py` construye
el issuer/discovery a partir de ese dominio. La clave de Django es obligatoria; las opciones de
Gemini controlan el proveedor de IA y la vigencia de las conversaciones. `GEMINI_MODEL`,
`GEMINI_TIMEOUT_SECONDS` y `CONVERSATION_TTL_MINUTES` tienen valores de configuración no secretos
en `.env.example`. El archivo `.env` debe permanecer ignorado por Git; `.env.example` mantiene
vacíos los valores secretos.

Aplica las migraciones e inicia el servidor:

```powershell
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Abre `http://127.0.0.1:8000/login/` con la cuenta elegida para administración. Tras un callback
válido, Django crea la sesión; si falta la institución, se solicita antes de mostrar las
consultas. Rutas principales:

| Ruta | Función y acceso |
|---|---|
| `/login/` | Inicia el flujo de autenticación con Auth0. |
| `/callback/` | Callback OIDC registrado para desarrollo local. |
| `/logout/` | Cierra la sesión mediante un formulario protegido por CSRF. |
| `/cuenta/perfil/` | Permite a la persona autenticada completar su institución. |
| `/` | Página de consultas; requiere usuario activo con permiso de consulta. |
| `/api/consultas/` | API JSON de consultas; requiere autenticación, permiso y CSRF. |
| `/admin/` | Gestión restringida de cuentas para administradores activos. |

El rol inicial es `usuario_suscriptor`: permite consultar, pero no administrar cuentas. El grupo
`administrador` concede el permiso de gestión; el Admin solo permite activar/desactivar otras
cuentas y asignar/revocar roles. No permite altas locales, borrados, edición del propio rol ni
acceso a conversaciones.

Para el primer administrador, inicia sesión con la identidad elegida y, una vez que su identidad
externa esté vinculada, una persona operadora confiable ejecuta
`python manage.py provision_auth0_admin --subject "<Auth0-sub>"` usando el `sub` de esa identidad.
El comando requiere una identidad única ya registrada; habilita la cuenta y asigna el grupo
administrador. No crea una contraseña local, un superusuario ni una ruta de autoasignación desde
la interfaz. Un cambio o revocación del rol se aplica en solicitudes posteriores.

Cada conversación nueva queda asociada al usuario autenticado. La API solo carga o continúa
conversaciones cuyo propietario sea la cuenta actual; administradores incluidos. Los registros
anónimos heredados conservan `owner=NULL`, no se reasignan y no se pueden consultar. Las
migraciones mantienen esas filas y eliminan la asociación antigua por sesión. Para terminar la
sesión, envía el formulario CSRF-protegido de cierre de sesión.

## Validación automatizada

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
# Proveer valores sintéticos a las variables requeridas por settings.py en el entorno de prueba.
python manage.py test
```

Las pruebas usan dobles del cliente Auth0, JWKS/JWT firmados de fixture y consultas sintéticas.
Para que sean independientes del equipo, define valores sintéticos para la clave de Django, las
tres variables de Auth0 y la configuración de Gemini antes de ejecutarlas; `PYTHON_DOTENV_DISABLED`
impide cargar el `.env` local. No requieren tenant real ni llaman a Auth0 o Gemini. Cubren como
mínimo:

- `state`, `nonce`, firma, issuer, audiencia y expiración correctos e incorrectos;
- creación de usuario suscriptor, rechazo de identidad inválida y error del proveedor;
- cierre de sesión y denegación posterior;
- redirección de no autenticados y errores JSON `401`/`403` del endpoint;
- permiso de consulta para suscriptor y administrador, sin acceso para cuentas inactivas o sin rol;
- aislamiento de conversaciones entre dos usuarios, incluso para administradores;
- migración de conversaciones anónimas a `owner=NULL` sin reasignación y propiedad obligatoria
  para conversaciones nuevas;
- protección CSRF de cierre de sesión y operaciones administrativas sensibles.
- bootstrap inicial administrativo solo mediante comando operativo, sin autoasignación desde la UI.
- ninguna prueba requiere una contraseña local utilizable, token persistido ni credenciales reales.

## Contratos relacionados

- [Contrato OpenAPI](contracts/openapi.yaml): rutas OIDC, perfil, administración y API de consultas.
- [Modelo de datos](data-model.md): identidad, grupos, propiedad y tratamiento de filas heredadas.
- En el entorno de Auth0, configura el callback exactamente como
  `http://127.0.0.1:8000/callback/`; no mezcles `localhost` y `127.0.0.1`, porque son orígenes
  diferentes.

## Condición de despliegue

El desarrollo local usa SQLite y solo datos sintéticos. Antes de producción deben configurarse
HTTPS, cookies seguras y cifrado en reposo del almacenamiento, además de revisar que los logs no
incluyan tokens, secretos, claims completos ni consultas. Las contraseñas no se almacenan en
Tiza.ia: Auth0 es el proveedor de identidad, las cuentas locales tienen contraseña inutilizable y
los tokens no se persisten. Esta guía no habilita el uso de datos reales mientras esas condiciones
no estén satisfechas.
