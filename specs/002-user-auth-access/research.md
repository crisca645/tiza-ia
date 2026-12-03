# Investigación: autenticación y control de acceso

**Fecha de consulta**: 2026-12-02

## Decisión: Authlib como cliente OIDC de Django

**Decisión**: Usar `authlib.integrations.django_client.OAuth` para integrar Auth0 con OIDC y el
flujo de código de autorización. Registrar el servidor a partir de su documento
`/.well-known/openid-configuration` y solicitar `openid profile` más los claims de perfil que
sean estrictamente necesarios.

**Fundamento**: Authlib publica una integración web para Django y OIDC; el quickstart oficial de
Auth0 para Django también usa Authlib. En el cliente Django, `authorize_access_token()` intercambia
el código y, si el token contiene `id_token`, llama a `parse_id_token()` con el `nonce` guardado
en la sesión de autorización. Authlib obtiene JWKS de la metadata del proveedor, verifica la
firma y valida los claims OIDC; se fijará explícitamente el issuer esperado y el `client_id` como
audiencia. La decisión evita implementar OAuth/JWT criptográfico a mano.

**Licencia y mantenimiento**: Authlib es un paquete Python de código abierto (licencia BSD-3-Clause
en su repositorio), compatible con Python 3.10+ según PyPI; su integración Django y documentación
OIDC están publicadas. El proyecto satisface el requisito de dependencias gratuitas. Se fijará un
rango compatible y se revisarán notas de versión antes de actualizar la versión mayor; Authlib
promociona también licencias comerciales para servicios/soporte, que no son necesarias para el
cliente libre elegido.

**Alternativas consideradas**:

- Implementar OIDC y validación JWT directamente con HTTP/JWKS: se descarta porque duplica
  lógica criptográfica sensible y aumenta el riesgo de errores.
- Guardar el token del proveedor y reutilizarlo para decidir permisos: se descarta; los roles son
  de Django y se consultan en backend en cada acción.
- Mantener solo una sesión Auth0 sin usuario Django: se descarta porque no permite usar los
  grupos, permisos ni FK de propietario de Django.

## Decisión: Auth0 Authorization Code para aplicación web confidencial

**Decisión**: Usar el flujo de código de autorización con secreto mantenido solo en el servidor.
Auth0 Discovery aporta endpoints y llaves; `state` y `nonce` se asocian al flujo iniciado por
Tiza.ia. Tras callback válido, identificar a la persona mediante la pareja inmutable `(iss, sub)`,
crear o recuperar la cuenta local y ejecutar `django.contrib.auth.login()`.

**Validación obligatoria**: Verificar firma con el JWKS del issuer, `iss` esperado, `aud` igual al
`AUTH0_CLIENT_ID`, expiración `exp`, `nonce` y la correspondencia del flujo `state`. Rechazar si
falta un claim requerido, el intercambio falla o Auth0 no responde. Nunca crear sesión desde
claims no verificados. La identidad OIDC (`sub`) no se sustituye por email, que puede cambiar.

**Alternativas consideradas**: Implicit Flow se descarta para la aplicación web servidor; entrega
tokens al navegador y no se necesita. Un endpoint de usuario-info no sustituye la validación del
ID token ni la clave primaria estable `(iss, sub)`.

## Decisión: identidad local mínima y roles Django

**Decisión**: Usar el modelo `User` estándar de Django con contraseña inutilizable y un modelo
`ExternalIdentity` que mapea de forma única `issuer + subject` a un usuario. Persistir solo nombre
e institución necesarios para la cuenta; no persistir ID token, access token, secreto de Auth0 ni
contraseña local. En el primer login asignar `usuario_suscriptor`; configurar grupos/permisos
de forma idempotente y comprobar `is_active` y `has_perm()` en cada acción.

Auth0 no expone institución como claim OIDC estándar. Para cumplir el requisito de completar ese
dato sin asumir un claim privado no configurado, Tiza.ia presentará un formulario de perfil
mínimo después del primer acceso y antes de permitir consultas. La institución queda guardada en
el perfil local; el nombre se obtiene del claim verificado `name` y puede corregirse en el perfil.

El área de administración permite activar/desactivar cuentas y asignar roles a otras cuentas.
Las validaciones impiden al administrador asignarse a sí mismo el grupo administrador o cambiar
sus propios permisos mediante el formulario. La ausencia de rol, `is_active=False` o permiso
ausente produce denegación. Ser administrador no permite consultar conversaciones ajenas.

## Decisión: migración de propiedad de conversaciones

**Decisión**: Añadir `Conversation.owner` como FK nullable al usuario Django, eliminar `session_key`
y filtrar todas las operaciones por `owner=request.user`. La FK queda nullable únicamente para
las filas anónimas anteriores a esta funcionalidad. Esas filas permanecen sin dueño, no aparecen
en listado alguno y no pueden leerse ni continuarse; la limpieza existente las elimina al vencer
su TTL. Las conversaciones nuevas siempre requieren dueño. Eliminar un usuario elimina en cascada
sus conversaciones y mensajes.

**Alternativas consideradas**:

- Asignar las conversaciones previas al primer usuario que inicie sesión: se descarta porque
  podría transferir datos entre personas.
- Conservar `session_key` como mecanismo alterno: se descarta porque perpetúa el acceso anónimo
  y no expresa propiedad de una cuenta autenticada.
- Borrar todos los datos anónimos durante la migración: se descarta en esta fase; mantenerlos sin
  propietario preserva datos efímeros sin exponerlos hasta su expiración normal.

## Decisión: sesiones, cierre de sesión y datos protegidos

Django mantiene la sesión local y su cookie `HttpOnly`, `SameSite=Lax`, `Secure` en HTTPS; el
callback invalida la clave anterior antes de autenticar. El cierre de sesión termina la sesión
local y redirige al endpoint de cierre de Auth0 con retorno fijo a Tiza.ia. No se guardan tokens
para prolongar la sesión. La duración seguirá la política de sesión Django configurada y se
documentará en implementación.

La constitución exige cifrado, control de acceso y revisión de logs para datos personales y
consultas sensibles, aunque la especificación excluya cifrado de campos. Esta fase no agrega
cifrado de aplicación: el despliegue debe proporcionar HTTPS y cifrado en reposo en el medio de
almacenamiento; se bloquea el uso con datos reales hasta verificarlo. En desarrollo se usan datos
sintéticos. Los logs de autenticación registran resultado/código y hora sin tokens, consultas,
claims completos ni secretos.

## Evidencia consultada

- [Authlib: integración Django](https://docs.authlib.org/en/stable/oauth2/client/web/django.html) —
  registro del cliente, autorización y manejo de callbacks.
- [Authlib: código del cliente Django](https://github.com/authlib/authlib/blob/main/authlib/integrations/django_client/apps.py) —
  recuperación de `state`, intercambio del código y validación de ID token/nonce.
- [Authlib: validación OIDC](https://github.com/authlib/authlib/blob/main/authlib/integrations/base_client/sync_openid.py) —
  JWKS, firma, audience, issuer y validación de claims.
- [Auth0: Django Quickstart](https://auth0.com/docs/quickstart/webapp/django) — integración
  recomendada de aplicación web Django con Authlib y configuración de callback/logout.
- [Auth0: Authorization Code Flow](https://auth0.com/docs/get-started/authentication-and-authorization-flow/authorization-code-flow) —
  flujo apropiado para aplicaciones confidenciales servidoras.
- [Auth0: validar ID tokens](https://auth0.com/docs/secure/tokens/id-tokens/validate-id-tokens) —
  validación de firma, claims estándar, audiencia y nonce.
- [Auth0: precios](https://auth0.com/pricing) — plan Free anunciado a USD 0, hasta 25.000 MAU
  según la página consultada; los límites y condiciones pueden cambiar y deben verificarse al
  crear el tenant.
- [Django 5.2: autenticación](https://docs.djangoproject.com/en/5.2/topics/auth/default/) —
  usuarios, grupos y permisos integrados.
- [Django 5.2: migraciones](https://docs.djangoproject.com/en/5.2/topics/migrations/) —
  migraciones versionadas para propagar cambios de esquema.
- [Authlib en PyPI](https://pypi.org/project/Authlib/) y [repositorio](https://github.com/authlib/authlib) —
  paquete mantenido, compatibilidad Python y licencia del proyecto.
