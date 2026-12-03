# Plan de implementación: Gestión de usuarios y autenticación

**Rama prevista**: `002-user-auth-access` (sin crear una rama) | **Fecha**: 2026-12-02 | **Especificación**: [spec.md](spec.md)

**Entrada**: `specs/002-user-auth-access/spec.md`; épica 1 y RF-06 a RF-09 de `docs/00-requerimientos-y-stack.md`.

## Resumen

Integrar Tiza.ia con Auth0 mediante OpenID Connect (OIDC) y el flujo de código de autorización
de una aplicación web confidencial. Authlib administra el intercambio y la validación del ID
token; Django crea la sesión local, evalúa los permisos en cada solicitud y restringe las
conversaciones al usuario autenticado. Los roles suscriptor y administrador se implementan con
grupos y permisos de Django. Las conversaciones nuevas pasan de la propiedad de una sesión
anónima a la de una identidad Django; las conversaciones anónimas existentes quedan huérfanas,
inaccesibles y sujetas a su expiración, nunca se reasignan.

## Contexto técnico

**Lenguaje/versión**: Python 3.12 o superior; desarrollo local previsto con Python 3.13.

**Dependencias principales**: Django 5.2; Authlib para el cliente web OIDC; `requests` y
`python-dotenv` existentes. Agregar Authlib como dependencia gratuita compatible con la versión
de Django/Python usada y fijar su rango mayor en `requirements.txt`.

**Almacenamiento**: SQLite para desarrollo. Usuarios y perfiles mínimos en las tablas Django;
conversaciones con FK nullable a `AUTH_USER_MODEL` solo para conservar filas heredadas sin
propietario. La operación nueva exige propietario no nulo. La base de datos de producción debe
usar un almacenamiento compatible con el despliegue y cifrado en reposo.

**Pruebas**: `python manage.py test`; dobles del cliente Auth0 y fixtures criptográficas locales.
No se contacta Auth0 ni se requieren secretos reales en pruebas.

**Plataforma**: Aplicación web Django de una unidad; desarrollo local Windows/PowerShell y
navegadores modernos. En producción, HTTPS obligatorio.

**Tipo de proyecto**: Aplicación web Django existente, ampliada en el proyecto `config` y la app
`consultas`.

**Objetivos de rendimiento**: No se fija una meta de latencia no definida por los requisitos.
La autenticación debe fallar de forma cerrada si el proveedor no está disponible o el token no
se valida.

**Restricciones**:

- Leer `AUTH0_DOMAIN`, `AUTH0_CLIENT_ID` y `AUTH0_CLIENT_SECRET` de variables de entorno cargadas
  desde `.env`; incluir nombres con valores vacíos solo en `.env.example`. Nunca guardar secretos
  en código, Git, logs, respuestas ni pruebas.
- Configurar OIDC discovery desde el dominio Auth0 fijado en configuración; verificar firma del
  ID token con JWKS, `iss`, `aud`, `exp` y `nonce`. No confiar en claims o roles enviados por el
  navegador.
- No guardar contraseñas propias ni tokens OAuth/ID en base de datos o sesión Django. El usuario
  Django tendrá contraseña inutilizable; la sesión local conserva la identidad y se invalida al
  cerrar sesión o desactivar la cuenta.
- La cuenta inicial recibe el grupo suscriptor. El administrador gestiona cuentas y roles desde
  el área administrativa, sin poder concederse a sí mismo privilegios administrativos.
- La primera cuenta administradora se habilita fuera de la interfaz de usuario mediante un
  comando de gestión ejecutado por una persona operadora confiable sobre una identidad Auth0 ya
  registrada; no se crea una contraseña local ni se usa un usuario Django de acceso local.
- Un manejador idempotente `post_migrate` prepara los dos grupos y sus permisos Django. Los
  permisos personalizados se declaran en los metadatos de `Conversation`; no implican acceso
  administrativo al contenido de conversaciones.
- Toda ruta de consulta valida sesión, cuenta activa, permiso y propietario. Los administradores
  no tienen excepción para leer conversaciones ajenas.
- No hay pagos, tarjetas, recuperación de contraseñas, diseño de marca, proveedor alternativo ni
  cifrado de campos implementado en Django.
- La constitución requiere cifrado, control de acceso y revisión de logs para datos personales y
  contenido jurídico sensible. La implementación de esta funcionalidad añade controles de
  acceso, minimización y logs sin contenido; el despliegue real queda condicionado a HTTPS y
  cifrado en reposo provisto por el almacenamiento/plataforma. SQLite local se limita a datos
  sintéticos. No habilitar producción con datos reales si esas protecciones no están disponibles.

**Alcance**: Inicio/callback/cierre OIDC; sesión Django; alta local al primer acceso; grupos y
permisos; acceso protegido a la página y API existentes; migración de propiedad de conversaciones;
perfil mínimo con nombre e institución; área administrativa; pruebas y guía Auth0. No se crea
historial persistente nuevo ni se amplían las funciones jurídicas.

## Revisión constitucional

**Puerta inicial**:

- **Stack y costo**: PASS — Python 3.12+, Django 5.2, SQLite local y Authlib gratuito.
- **Identidad/secretos**: PASS — Auth0 OIDC; secretos solo desde entorno; no se usan contraseñas
  locales ni se persisten tokens de proveedor.
- **Aislamiento**: PASS — las conversaciones se consultan y actualizan por FK al usuario actual;
  administrador incluido. La autorización se comprueba en backend.
- **Finanzas**: PASS — no se solicitan ni almacenan datos bancarios o de tarjeta.
- **REST, capas y pruebas**: PASS — API de consultas sigue JSON; cliente OIDC, vistas, modelos y
  permisos permanecen separados; se prueban flujos permitidos y denegados con dobles.
- **Protección de datos**: PASS CONDICIONAL — el código no agrega cifrado de campos porque no es
  parte de esta funcionalidad; producción debe aportar HTTPS, cifrado en reposo, control de
  acceso y logs revisables antes de guardar datos reales. Desarrollo usa datos sintéticos.

**Revisión posterior al diseño**: PASS CONDICIONAL, con la misma condición de despliegue. Los
tokens no se conservan; los logs no contienen consultas ni credenciales; los datos históricos
anónimos quedan sin propietario. Si no se puede garantizar cifrado en reposo para producción,
la puesta en producción se bloquea por la constitución.

## Estructura del proyecto

### Documentación de esta funcionalidad

```text
specs/002-user-auth-access/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.yaml
└── tasks.md                 # Se generará con /speckit-tasks
```

### Código fuente (proyecto existente)

```text
config/
├── settings.py               # Auth, sesiones, Auth0 env, middleware
└── urls.py                   # Rutas globales y admin
consultas/
├── models.py                 # Conversación, mensajes e identidad externa
├── views.py                  # Página y API de consultas protegidas
├── auth_views.py             # Login, callback, logout y perfil
├── admin.py                  # Gestión segura de cuentas/roles
├── management/commands/
│   └── provision_auth0_admin.py
├── services/
│   └── auth0.py              # Adaptador Authlib/OIDC
├── migrations/
│   └── 0002_user_ownership.py
├── templates/consultas/
│   └── perfil.html
├── static/consultas/
│   └── perfil.js
└── tests/
    ├── test_auth.py
    ├── test_permissions.py
    ├── test_ownership.py
    └── test_migrations.py
.env.example                  # Solo nombres/valores vacíos para Auth0
requirements.txt              # Authlib
```

**Decisión de estructura**: Conservar el monolito Django y la app `consultas`; no introducir
microservicios ni un nuevo framework. El adaptador Auth0 encapsula OIDC para que las vistas
dependan de una interfaz sustituible en pruebas. La página y el endpoint REST existentes se
mantienen; la gestión de roles usa el área administrativa de Django con validación adicional.

## Complejidad

No se introduce una arquitectura distribuida. Authlib se limita al adaptador OIDC; los modelos
Django y grupos existentes proporcionan identidad local, permisos y sesiones.
