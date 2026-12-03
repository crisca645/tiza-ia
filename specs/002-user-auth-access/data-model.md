# Modelo de datos: Gestión de usuarios y autenticación

## Alcance

Identidad y autorización se delegan parcialmente a Auth0 y Django, respectivamente. Auth0
verifica credenciales; Tiza.ia guarda un usuario local mínimo para aplicar permisos y establecer
propiedad de conversaciones. No se guarda ninguna contraseña utilizable, token OAuth/ID ni dato
de pago.

## Entidades

### Usuario Django

Representa la cuenta local autenticada. Se utiliza el modelo de usuario configurable de Django
(`AUTH_USER_MODEL`, inicialmente el modelo estándar).

| Atributo | Regla |
|---|---|
| `id` | Clave primaria local; nunca se expone como prueba de identidad. |
| `username` | Identificador local generado, no es la clave Auth0 ni el correo. |
| `password` | Debe establecerse con contraseña inutilizable; no se habilita autenticación local. |
| `is_active` | Si es falso, toda ruta protegida deniega el acceso. |
| `is_staff` | Solo habilita el acceso a la interfaz administrativa; no concede permisos por sí solo. |
| `groups` | Asignación de rol mediante grupos Django; las acciones además requieren el permiso backend. |

### ExternalIdentity

Vincula sin ambigüedad una cuenta Django con el sujeto OIDC.

| Campo | Tipo lógico | Reglas |
|---|---|---|
| `id` | Entero generado | Clave primaria local. |
| `user_id` | FK uno a uno | Obligatoria; al borrar usuario, se elimina la identidad asociada. |
| `issuer` | URL | Obligatorio; issuer Auth0 exacto validado (`iss`). |
| `subject` | Cadena | Obligatorio; claim `sub` verificado, no editable por el usuario. |
| `(issuer, subject)` | Restricción única | Evita asociar la misma identidad externa a más de una cuenta. |
| `name` | Cadena | Nombre mínimo proveniente del claim firmado o corregido por su titular. |
| `institution` | Cadena | Institución necesaria para el perfil; se solicita en Tiza.ia si falta. |
| `created_at`, `updated_at` | Fecha/hora | Trazabilidad de alta y actualización. |

No se guarda el contenido completo del perfil Auth0 ni los tokens recibidos. La pareja `(issuer,
subject)` es la única clave de correlación externa.

### Group y Permission de Django

Los grupos representan roles; los permisos concretos son verificados en backend en cada solicitud.

| Grupo | Permisos previstos |
|---|---|
| `usuario_suscriptor` | `consultas.use_consultas` |
| `administrador` | `consultas.use_consultas`, `consultas.manage_accounts`, permisos limitados de administración. |

Los permisos personalizados se declaran en los metadatos Django de `Conversation` y los grupos
se crean/asignan de forma idempotente después de las migraciones. `manage_accounts` autoriza la
gestión de cuentas, no la lectura de conversaciones.

El alta normal asigna solo `usuario_suscriptor`. El grupo administrador no se obtiene de un claim
OIDC ni de un dato del cliente. El bootstrap inicial de administración se realiza por una cuenta
operativa autorizada; el área administrativa impide que una persona se otorgue a sí misma el rol.

### Conversation existente (modificada)

| Campo | Regla |
|---|---|
| `id` | UUID opaco existente. |
| `owner_id` | FK nullable a `AUTH_USER_MODEL`; obligatorio al crear una conversación nueva. Nullable solamente para filas anónimas heredadas que no se reasignan. |
| `created_at`, `updated_at`, `expires_at` | Se mantienen como en el modelo existente. |

La migración elimina `session_key` y agrega `owner`. Filas previas quedan con `owner=NULL`, no
son accesibles por usuarios autenticados y se eliminan por la limpieza de expiración existente.
La operación de consulta filtra siempre con `owner=request.user`; los registros nulos nunca se
consideran propiedad de la sesión actual.

### Message existente

Se mantiene sin cambios en su estructura y sigue perteneciendo a exactamente una conversación.
El borrado de la cuenta propietaria elimina sus conversaciones y mensajes en cascada; no existe
excepción administrativa para leer contenido ajeno.

## Ciclos y reglas de autorización

1. Auth0 autentica y entrega un ID token; el servidor valida firma, `iss`, `aud`, `exp`, `nonce`
   y estado de autorización antes de leer `sub` o crear una sesión Django.
2. En el primer acceso se crea una cuenta con contraseña inutilizable y grupo suscriptor. La
   identidad externa se enlaza por `(issuer, subject)`.
3. Si falta institución, el usuario autenticado completa el perfil antes de usar consultas.
4. En cada solicitud protegida se comprueban `is_authenticated`, `is_active` y permiso/grupo
   requerido. La autorización no se basa en información conservada en el navegador.
5. Antes de leer o continuar una conversación, se consulta por `id` y `owner_id` del usuario
   actual. Una conversación ajena, huérfana, vencida o inexistente no revela contenido ni dueño.
6. La revocación del grupo o desactivación afecta la siguiente solicitud; no se usa un rol
   cacheado en el token de Auth0.
7. El cierre de sesión invalida la sesión Django; solicitudes posteriores no pueden reutilizarla.

## Migración

`0002_user_ownership` depende de la migración inicial de `consultas` y del usuario configurable
de Django. Añade `owner` nullable, quita la restricción/campo `session_key` y conserva el resto
de los datos. No asigna conversaciones anónimas a cuentas. Las pruebas deben demostrar que los
registros heredados son invisibles y que las nuevas conversaciones tienen propietario.

## Retención y privacidad

Se conserva el TTL existente de conversaciones. Las cuentas desactivadas pierden acceso sin
necesidad de borrar la identidad; al eliminar una cuenta, su perfil, identidad y conversaciones
se eliminan en cascada. Los tokens no se persisten. Producción requiere cifrado en reposo
proporcionado por la plataforma, HTTPS y logs sin secretos ni contenido jurídico; el desarrollo
local debe usar datos sintéticos.
