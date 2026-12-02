# CASO DE NEGOCIO LEAN


**1. Gestión de usuarios**

*Proyecto Tiza.ia · Plataforma web de consultas jurídicas asistidas por inteligencia artificial*

| **Nombre corto de la épica** Gestión de usuarios y autenticación | **Fecha de entrada al embudo** 18/11/2026 | **Responsable de la épica** Por asignar |
| --- | --- | --- |
| **Descripción de la épica** Implementar la gestión de usuarios mediante Django e integración con Auth0 usando OpenID Connect (OIDC). Incluir inicio y cierre de sesión, validación de tokens y control de acceso según los permisos de cada usuario. |  | **Actores clave involucrados** • Usuarios de Tiza.ia • Administrador de la plataforma • Equipo de desarrollo • Proveedor de identidad Auth0 |
| **Hipótesis del resultado de negocio** Se espera que una autenticación centralizada y segura permita acceder a Tiza.ia de forma confiable y limite el acceso a las funciones autorizadas. Las metas cuantitativas de éxito quedan pendientes de definir. |  | **Indicadores líderes** • Tasa de inicios de sesión completados correctamente (meta pendiente) • Porcentaje de pruebas de autenticación y autorización superadas (meta pendiente) • Cantidad de errores de autenticación detectados (meta pendiente) • Porcentaje de rutas protegidas que rechazan solicitudes no autorizadas (meta pendiente) |
| **Dentro del alcance** • Integración de Django con Auth0 mediante OIDC • Inicio y cierre de sesión • Validación de tokens y protección de rutas • Definición inicial de roles y permisos • Pruebas de acceso permitido y denegado | **Fuera del alcance** • Integración de pagos y suscripciones • Cifrado avanzado de documentos y consultas, salvo protección básica necesaria • Funcionalidades jurídicas adicionales • Proveedores de identidad adicionales, salvo requerimiento | **Requisitos no funcionales** • Usar HTTPS en producción • Validar firma, emisor, audiencia y expiración de los tokens cuando corresponda • Verificar permisos en el backend • No exponer credenciales ni secretos en el código • Proteger los datos personales y mantener código mantenible |
| **Características del producto mínimo viable (MVP)** • Configurar Auth0 • Implementar inicio y cierre de sesión • Conectar la autenticación con Django • Proteger al menos una ruta del backend • Probar tokens y accesos autorizados/no autorizados | **Características adicionales potenciales** • Recuperación de contraseña • Inicio de sesión con proveedores externos • Panel de administración de usuarios • Verificación adicional de identidad • Gestión avanzada de roles y permisos |  |
| **Resumen del análisis** La gestión de usuarios establece una base segura para las demás funcionalidades. Auth0 permite delegar la identidad, mientras Django valida las solicitudes y aplica los permisos. |  | **Decisión de continuar o no continuar (Go / No-Go)** Pendiente de aprobación del profesor. |

*Pendiente de confirmar: responsable de la épica y metas cuantitativas de los indicadores. La decisión final queda sujeta a aprobación del profesor.*

