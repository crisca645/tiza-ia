# Modelo de datos: protección criptográfica

## Alcance

La funcionalidad protege los valores sensibles que ya persiste la aplicación. La propiedad, los permisos, el orden y las fechas siguen usando los modelos actuales de Django y no se cifran en esta fase.

## Entidades

### Message existente

Representa una consulta del usuario o una respuesta de Gemini, ordenada en una conversación.

| Campo | Tipo lógico | Regla de protección |
|---|---|---|
| `id` | Entero generado | Se mantiene sin cambio. |
| `conversation_id` | Relación | Se mantiene sin cambio; la vista filtra por el propietario antes de recuperar contenido. |
| `sequence` | Entero positivo | Se mantiene sin cambio para conservar el orden del contexto. |
| `role` | Enumeración | Se mantiene sin cambio (`user` o `assistant`). |
| `content` | Texto | En memoria contiene el texto original; en almacenamiento contiene un token autenticado versionado. Es ilegible sin una clave válida y no admite búsqueda por texto claro. |
| `created_at` | Fecha y hora | Se mantiene sin cambio; la marca de tiempo también queda visible en el token Fernet. |

### ExternalIdentity existente

Vincula la identidad Auth0 con el usuario local y conserva los datos mínimos mostrados en el perfil.

| Campo | Tipo lógico | Regla de protección |
|---|---|---|
| `id`, `user_id` | Clave y relación | Se mantienen sin cambio para identificar y vincular el registro. |
| `issuer`, `subject` | Identificadores de identidad externa | Se mantienen fuera del alcance de cifrado de campos de esta fase porque se usan para enlazar la identidad en el callback. No son datos de perfil presentados como contenido. |
| `name` | Texto de perfil, hasta 200 caracteres claros | Se cifra al persistir y se recupera en claro solo desde operaciones autorizadas. El almacenamiento debe permitir el tamaño ampliado del token. |
| `institution` | Texto institucional, hasta 200 caracteres claros | Se cifra al persistir y se recupera en claro solo desde operaciones autorizadas. El almacenamiento debe permitir el tamaño ampliado del token. |
| `created_at`, `updated_at` | Fecha y hora | Se mantienen sin cambio. |

La validación de `name` e `institution` conserva el límite de 200 caracteres sobre el valor claro, aunque la columna que guarda el token tenga espacio adicional. Ninguna consulta o pantalla nueva obtiene datos ajenos; los administradores conservan las restricciones de la funcionalidad 002.

### Configuración de claves

No se crea una entidad ni una tabla de claves.

| Valor de configuración | Uso | Regla |
|---|---|---|
| `ENCRYPTION_KEY` | Clave activa | Obligatoria para cifrar valores nuevos y la primera que se intenta al descifrar. Nunca se persiste ni se registra. |
| `ENCRYPTION_OLD_KEYS` | Lista de claves anteriores | Opcional; solo descifra los tokens creados con claves previas. Se retira una clave únicamente después de migrar sus datos y respaldos dependientes. |
| `DJANGO_HTTPS_ENABLED` | Activación de transporte seguro | Falso para desarrollo local; verdadero obligatorio cuando `DEBUG=False`. No contiene secretos. |

Los valores de ejemplo permanecen vacíos en `.env.example`. Las pruebas suministran claves sintéticas mediante `override_settings`.

## Formato y operaciones

- Los valores persistidos usan un marcador de versión no secreto seguido por un token generado por Fernet. La marca permite distinguir datos cifrados de los registros heredados durante la migración; no incluye el texto claro ni la clave.
- El campo Django presenta texto claro a la aplicación tras validar autenticidad. Al guardar, valida la presencia y formato de la clave activa antes de persistir; nunca retorna ni guarda el valor claro como fallback.
- Los valores vacíos de `ExternalIdentity.name` e `institution` se guardan vacíos porque no contienen información sensible; los valores no vacíos de esos campos y todos los mensajes persistidos deben tener el marcador versionado. Un mensaje vacío sigue rechazado por el modelo y su restricción existente.
- Si el token está truncado, alterado, tiene versión no admitida o ninguna clave configurada puede abrirlo, la recuperación falla de forma controlada y no devuelve el token como texto.
- En consultas nuevas, la verificación de configuración se realiza antes de llamar a Gemini y de guardar. Para seguimientos, se descifra el contexto autorizado antes de contactar Gemini.
- Las búsquedas por `owner`, IDs, rol, secuencia y fechas continúan disponibles. Las búsquedas y filtros por contenido claro de `content`, `name` o `institution` no se soportan.

## Rotación

1. La clave actual cifra todas las altas y actualizaciones.
2. Para una rotación, la clave nueva pasa a `ENCRYPTION_KEY` y las anteriores se agregan en `ENCRYPTION_OLD_KEYS`.
3. La herramienta de rotación vuelve a cifrar los tokens con la clave activa y solo informa cantidades y resultado.
4. Después de verificar la rotación y la recuperación desde respaldos, se elimina de la lista cada clave sin tokens ni respaldos que la necesiten.

La pérdida de todas las claves capaces de abrir un token hace irrecuperable el contenido. El respaldo de claves debe ser independiente del respaldo de la base de datos y restringido a responsables autorizados.

## Migración de datos

La migración `0004_encrypt_sensitive_data` depende de `0003_finalize_user_ownership` y transforma los valores históricos de `Message.content`, `ExternalIdentity.name` y `ExternalIdentity.institution`.

1. Valida la clave antes de modificar datos. Si no existen registros sensibles, la migración vacía puede completarse sin clave; cualquier operación real de cifrado o descifrado sí requiere una clave válida.
2. Amplía el almacenamiento de los campos de perfil para aceptar el tamaño del token, cifra los valores históricos y luego aplica los campos de modelo cifrados.
3. Reconoce los tokens con marcador de versión para evitar cifrarlos de nuevo y deja intactas las relaciones y los metadatos.
4. La migración inversa valida que haya una clave capaz de descifrar todos los tokens y restaura los valores en claro del formato previo. La reversión no debe dejar una versión nueva de la aplicación funcionando sobre esos valores en claro.
5. Si un registro está dañado o no se puede descifrar, la migración falla de forma explícita y controlada sin degradarlo a texto claro. Antes de ejecutar la migración sobre una base existente se requiere respaldo verificable de base y claves.

## Reglas de autorización y privacidad

- La aplicación solo descifra un registro después de la autenticación y comprobación de propiedad ya presentes en las vistas de consulta y perfil.
- Un administrador no recibe una excepción para acceder a conversaciones o perfiles ajenos.
- La capa de cifrado no reemplaza los permisos Django, la validación CSRF ni el aislamiento de conversaciones.
- El texto de consulta y el contexto se envían a Gemini en claro cuando se solicita una respuesta, como en el flujo actual. La protección se aplica al almacenamiento de Tiza.ia, no a la retención del proveedor.
- Excepciones, registros y mensajes al usuario omiten contenido, tokens completos, claves y respuestas crudas de servicios.
