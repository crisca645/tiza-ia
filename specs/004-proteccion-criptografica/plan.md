# Plan de implementación: Protección criptográfica de la información

**Rama prevista**: `004-proteccion-criptografica` (sin crear una rama) | **Fecha**: 2026-12-03 | **Especificación**: [spec.md](spec.md)

**Entrada**: `specs/004-proteccion-criptografica/spec.md`, la constitución, las funcionalidades existentes 001, 002 y 003, y las decisiones técnicas suministradas por el usuario.

## Resumen

Proteger con cifrado autenticado el contenido de `Message.content` y los datos de perfil `ExternalIdentity.name` y `ExternalIdentity.institution`, manteniendo su recuperación transparente solo en las vistas autorizadas. Se usará la receta Fernet de la biblioteca gratuita `cryptography`, con `ENCRYPTION_KEY` como clave activa y `ENCRYPTION_OLD_KEYS` para claves anteriores de solo lectura. Una migración de datos transformará de forma controlada los registros existentes; una herramienta de gestión permitirá reescribir los datos con la clave activa durante una rotación. La falta de clave debe bloquear las operaciones sensibles de forma controlada, sin persistir texto claro ni invocar Gemini cuando no sea posible guardar el turno. Una variable de entorno separada habilitará HTTPS, HSTS y cookies seguras en producción, manteniendo HTTP local disponible.

## Contexto técnico

**Lenguaje/versión**: Python 3.12 o superior; Django 5.2 existente.

**Dependencias principales**: Django 5.2 y `cryptography` (rango previsto `>=45,<52`) para Fernet y rotación MultiFernet. No se implementan algoritmos criptográficos propios.

**Almacenamiento**: SQLite en desarrollo y el almacenamiento ya configurado en los entornos desplegados. No se agrega otro almacén. Los campos protegidos se guardan como texto cifrado autenticado; las claves no se guardan en la base de datos.

**Pruebas**: Herramientas de Django mediante `python manage.py test`; dobles existentes para Gemini/Auth0. Las pruebas de cada clase o método fijarán valores sintéticos propios con `override_settings`. La ejecución general usará `PYTHON_DOTENV_DISABLED=1` y valores sintéticos de inicio; ninguna prueba necesitará leer `.env` ni contactar servicios reales.

**Plataforma**: Aplicación web Django existente; desarrollo local en Windows y `http://127.0.0.1:8000`; publicación detrás de una conexión HTTPS.

**Tipo de proyecto**: Aplicación web Django de una unidad con las vistas y API de consultas, perfil autenticado, modelos existentes y plantilla compartida.

**Objetivos de rendimiento**: No existe un objetivo cuantitativo definido. El acceso normal debe conservar las respuestas actuales de consulta y perfil; no se añade búsqueda por contenido cifrado.

**Restricciones**:

- Leer `ENCRYPTION_KEY` y las claves de descifrado anteriores desde variables de entorno cargadas localmente desde `.env`; mantener valores vacíos en `.env.example`. `ENCRYPTION_OLD_KEYS` se añade como lista opcional para poder descifrar datos antiguos durante la rotación.
- Nunca guardar claves en código, Git, base de datos, registros, respuestas ni fixtures de producción. Las pruebas usan claves exclusivamente sintéticas y `override_settings`.
- Si no se puede cifrar o descifrar, no devolver el valor almacenado como alternativa. Una operación de consulta valida la disponibilidad de cifrado antes de llamar a Gemini y antes de persistir contenido.
- Cifrar `Message.content`, `ExternalIdentity.name` y `ExternalIdentity.institution`. Conservar sin cifrar las relaciones y metadatos estructurales requeridos para propiedad, orden y expiración.
- Los campos cifrados se pueden recuperar desde la aplicación autorizada, pero no se pueden buscar por contenido. El texto y el contexto de la conversación se siguen enviando a Gemini según el flujo existente.
- La migración de datos requiere una clave válida cuando existen filas sensibles; debe validar la clave antes de modificarlas, identificar el formato cifrado, operar de forma atómica cuando el motor lo permita y tener una reversión que necesite las claves.
- Añadir `DJANGO_HTTPS_ENABLED` como interruptor de producción. Por defecto permanece desactivado para el desarrollo local. Cuando `DEBUG=False`, la publicación requiere que HTTPS esté activado; `SecurityMiddleware` aplica redirección, HSTS y cookies seguras. Solo confiar en cabeceras de proxy si el proxy está controlado y configurado.
- Los logs y errores deben contener códigos y contexto operativo mínimo, nunca el contenido, claves ni excepciones que incorporen esos valores.
- No modificar la autenticación Auth0, el contrato de éxito de la API, la identidad visual ni introducir pagos, documentos adjuntos nuevos o cifrado de extremo a extremo.

**Alcance**: Campos de mensajes y perfil existentes, soporte de clave activa/anterior, conversión de datos previos, rotación, comportamiento seguro si falta la clave, configuración de HTTPS, contratos de error y pruebas Django. Las consultas y respuestas continúan disponibles al propietario autorizado en las páginas actuales.

## Revisión constitucional

### Puerta inicial

- **I. Stack gratuito y compatible — PASS**: se conserva Python 3.12+ y Django; `cryptography` es una biblioteca libre mantenida y compatible con Python 3.12.
- **II. Identidad y secretos — PASS**: Auth0 se conserva sin cambios. Las claves de datos se leen desde entorno, `.env.example` no contiene valores y `.gitignore` ya excluye `.env`.
- **III. Aislamiento y datos financieros — PASS**: las vistas existentes ya filtran conversaciones por propietario; se preservarán esas comprobaciones y no se agrega acceso administrativo a conversaciones ajenas. No se incorporan datos de pagos.
- **IV. REST JSON y capas — PASS**: la capa de cifrado se separa de vistas y modelos; el éxito de la API conserva su JSON actual y los errores de protección usan respuestas JSON seguras.
- **V. Pruebas obligatorias — PASS**: se prevén pruebas unitarias, de integración, aislamiento, migración, rotación, configuración y sanitización. Cada prueba fija settings sintéticos con `override_settings`.
- **Privacidad y datos sensibles — PASS CONDICIONAL**: el cifrado en almacenamiento reduce la exposición ante lectura directa de la base; el contenido sigue siendo visible para la aplicación autorizada y se transmite a Gemini durante la generación de respuestas. La publicación con datos reales exige clave respaldada, HTTPS y logs sin contenido.

### Revisión posterior al diseño

- **PASS**: el campo de modelo cifra al persistir y descifra al recuperar; las rutas existentes siguen comprobando identidad y propietario antes de mostrar la información.
- **PASS**: la migración requiere la clave cuando existen filas sensibles y no deja un fallback que guarde texto claro. La reversión también requiere claves y restaura el formato legado, que contiene texto claro; solo debe ejecutarse como rollback controlado, con respaldo y sin continuar operando el código cifrado sobre esa base.
- **PASS CONDICIONAL**: la clave perdida hace irrecuperables los datos; la generación, copia de seguridad, recuperación y rotación quedan documentadas antes de usar datos reales.
- **PASS CONDICIONAL**: `DJANGO_HTTPS_ENABLED` permanece falso localmente y es obligatorio con `DEBUG=False`; el despliegue no debe habilitar HSTS hasta confirmar HTTPS en el dominio y su proxy.
- **Límite documentado**: el cifrado protege los campos almacenados, no el contenido enviado a Gemini ni los datos estructurales fuera del alcance.

## Diseño técnico

- Añadir `consultas.services.encryption` como interfaz para validar claves, cifrar, descifrar y rotar tokens. El formato almacenado incluye un marcador de versión no secreto para reconocer el contenido protegido y evitar interpretarlo como texto claro.
- Añadir un campo Django reutilizable en `consultas.fields`. En memoria, ORM y plantillas reciben texto claro; al persistir, el campo siempre produce un token. Valores corruptos, versiones desconocidas o claves ausentes generan errores tipados sin incluir valores sensibles.
- Mantener `Message.content` como texto lógico y cifrarlo en almacenamiento. Cambiar `ExternalIdentity.name` e `institution` a almacenamiento de texto con un límite de validación de 200 caracteres para el valor claro, dejando espacio para el aumento de tamaño del token.
- Configurar `ENCRYPTION_KEY` como clave escritora y `ENCRYPTION_OLD_KEYS` como claves anteriores solo de descifrado. MultiFernet escribe con la primera clave y prueba las siguientes al leer. El comando `rotate_encryption_keys` reescribe los tokens usando únicamente la clave activa y registra solo cantidades y resultado.
- Crear una migración posterior a `0003_finalize_user_ownership`: validar la clave antes de modificar filas, ampliar primero las columnas de perfil para alojar tokens, cifrar los valores históricos, instalar los campos cifrados y proporcionar una reversión que descifre con la clave correcta. Las pruebas de migración usan `MigrationExecutor` y una base temporal.
- En las vistas de consulta y perfil, traducir errores de clave ausente/no válida a errores controlados (`503` para la API y el guardado del perfil; página segura para vistas HTML). La API comprueba la configuración de cifrado antes de llamar al servicio Gemini. Ninguna vista registra datos ni incluye detalles criptográficos en las respuestas.
- Añadir `DJANGO_HTTPS_ENABLED`, derivando `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000`, `SESSION_COOKIE_SECURE` y `CSRF_COOKIE_SECURE` cuando está activado; mantener `SECURE_HSTS_INCLUDE_SUBDOMAINS` y `SECURE_HSTS_PRELOAD` desactivados hasta verificar el alcance del dominio. Con el interruptor desactivado, `http://127.0.0.1:8000` sigue funcionando; en publicación se exige activarlo y verificar la terminación HTTPS del proxy.
- Mantener intactos el flujo de Auth0, los permisos, la estructura de la interfaz y el JSON de éxito. Las plantillas reciben los valores descifrados solo después de comprobar el usuario propietario.

## Estructura del proyecto

### Documentación de esta funcionalidad

```text
specs/004-proteccion-criptografica/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── data-protection.md
└── tasks.md                         # Se generará con /speckit-tasks
```

### Código fuente (raíz del repositorio)

```text
config/
└── settings.py                      # Clave de cifrado y ajustes HTTPS

consultas/
├── fields.py                        # Campo Django cifrado
├── models.py                        # Message.content y datos del perfil
├── services/
│   └── encryption.py                # Cifrado autenticado y rotación
├── management/commands/
│   └── rotate_encryption_keys.py    # Rotación controlada de datos
├── migrations/
│   └── 0004_encrypt_sensitive_data.py
├── views.py                         # Fallos controlados para consultas
├── auth_views.py                    # Fallos controlados del perfil
└── tests/
    ├── test_encryption.py
    ├── test_encryption_views.py
    ├── test_encryption_migrations.py
    ├── test_key_rotation.py
    └── test_https_settings.py

requirements.txt                     # cryptography
.env.example                         # ENCRYPTION_KEY y switches vacíos/seguros
```

**Decisión de estructura**: Conservar el monolito Django y la app `consultas`. El adaptador criptográfico queda en la capa de servicio y el campo en un módulo separado; las vistas conservan la autorización existente. No se agrega un servicio externo ni una capa de búsqueda paralela.

## Complejidad

No se identifican violaciones constitucionales ni componentes distribuidos que requieran justificación adicional. La única complejidad nueva es la transformación de filas existentes y la retención de claves anteriores durante una rotación.
