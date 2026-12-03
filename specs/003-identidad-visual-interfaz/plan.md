# Implementation Plan: Identidad visual y maquetación de la interfaz

**Branch**: `003-identidad-visual-interfaz` | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: RF-10 y RF-11, épica 2 y decisiones técnicas del usuario.

## Summary

Aplicar una identidad visual coherente a las plantillas existentes de consulta y perfil mediante una plantilla base compartida y una sola hoja de estilos con variables CSS. Servir Poppins y DM Sans desde archivos estáticos locales con licencia gratuita, copiar el logotipo sin modificar el original y conservar las interacciones, permisos y contratos existentes. Las pruebas Django comprobarán la herencia de plantilla, las referencias a estilos y logotipo, los recursos estáticos y la regresión de la suite actual.

## Technical Context

**Language/Version**: HTML y CSS; JavaScript ya existente; aplicación sobre Python 3.12+ y Django existentes. No se incorpora JavaScript de terceros.

**Primary Dependencies**: Django y su sistema actual de plantillas/archivos estáticos; ninguna dependencia nueva.

**Storage**: Sin cambios en almacenamiento de datos. El logotipo y las fuentes son recursos estáticos locales.

**Testing**: `python manage.py test consultas.tests.test_page` y `python manage.py test`, con configuración de prueba sintética y sin cargar `.env`.

**Target Platform**: Navegadores actuales en computador y celular.

**Project Type**: Aplicación web Django renderizada desde el servidor.

**Performance Goals**: Sin objetivo de latencia de servicio especificado. Las fuentes y el logotipo se sirven desde el mismo origen de la aplicación para evitar dependencias remotas de presentación.

**Constraints**: Una sola hoja de estilos; variables CSS centralizadas para la paleta; únicamente HTML, CSS y el JavaScript que ya existe; ninguna dependencia nueva o de pago; sin cambios en la lógica del backend, rutas, permisos, API, persistencia o autenticación. El archivo original del logotipo no se modifica.

**Scale/Scope**: Plantilla base compartida para las páginas de consulta y perfil; una hoja de estilos; ajustes visuales limitados en `app.js` y `perfil.js` para identificar los estados existentes; logotipo y fuentes locales. No se agrega una página de inicio de sesión ni navegación para recuperar conversaciones anteriores.

## Constitution Check

### Antes de la investigación

- **I. Stack gratuito y compatible — PASS**: se mantienen Django, HTML, CSS y JavaScript existentes; las fuentes se distribuyen bajo licencia SIL Open Font License y no se agrega una dependencia de ejecución.
- **II. Identidad y secretos — PASS**: no se agregan credenciales, almacenamiento de contraseñas ni llamadas externas de fuentes.
- **III. Aislamiento y datos financieros — PASS**: no se cambia qué datos presenta cada usuario ni su autorización; no se incorporan pagos o datos financieros.
- **IV. REST JSON y capas — PASS**: las solicitudes y respuestas existentes no cambian; el trabajo se limita a presentación y marcadores visuales de estados ya existentes.
- **V. Pruebas — PASS**: se extienden las pruebas Django de páginas y se ejecutará la suite completa en la fase de implementación.
- **Privacidad y datos sensibles — PASS**: las fuentes se sirven localmente; no se agregan solicitudes del navegador a proveedores de fuentes.

### Después del diseño

- **PASS**: la plantilla compartida, los recursos estáticos y los marcadores de presentación no modifican modelos, rutas, lógica de autorización, contratos JSON ni persistencia.
- **PASS**: la tipografía, las imágenes y la hoja de estilos se alojan en el origen de Tiza.ia. Se conservan las llamadas existentes a los proveedores de identidad e IA sin cambios.
- **PASS**: los contrastes de texto propuestos superan el mínimo AA para texto normal donde se usan como combinaciones de texto/fondo. El dorado se limita a elementos decorativos sobre fondos oscuros.
- **Riesgo de alcance registrado**: `/login/` redirige directamente al proveedor de identidad y no existe una página de login local. Su interfaz alojada queda bajo el control del proveedor; este plan no agrega una pantalla de login ni altera esa redirección. Las pantallas locales y los estados de consulta/perfil sí reciben la identidad visual.

## Project Structure

### Documentación de esta funcionalidad

```text
specs/003-identidad-visual-interfaz/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── ui.md
└── tasks.md
```

### Código fuente (raíz del repositorio)

```text
assets/
└── tiza_logo.jpeg                         # Original sin modificar

consultas/
├── static/consultas/
│   ├── app.js                             # Actualizar solo el estado visual
│   ├── perfil.js                          # Actualizar solo el estado visual
│   ├── styles.css                         # Única hoja de estilos
│   ├── fonts/
│   │   ├── poppins/                       # Fuente local y licencia OFL
│   │   └── dm-sans/                       # Fuente local y licencia OFL
│   └── images/tiza_logo.jpeg              # Copia estática del logo
├── templates/consultas/
│   ├── base.html                          # Plantilla compartida nueva
│   ├── index.html                         # Hereda la plantilla base
│   └── perfil.html                        # Hereda la plantilla base
└── tests/
    └── test_page.py                       # Pruebas de plantilla y recursos
```

**Structure Decision**: Mantener todos los cambios de interfaz en la aplicación Django `consultas`, reutilizando su sistema actual de plantillas y estáticos. La plantilla base compartirá cabecera, logo y navegación. Las páginas de consulta y perfil aportarán su contenido y conservarán sus formularios, CSRF, scripts y acciones existentes. Las fuentes locales incluirán sus licencias.

## Diseño técnico

- Centralizar los colores en variables de `styles.css`: verde principal `#0F7B63`, verde oscuro `#17382A`, verde claro `#9CC9B9`, dorado de destellos `#F2C14E` y blanco `#FFFFFF`.
- Usar el verde principal con texto blanco para acciones principales; situar el logotipo original, cuyo fondo es blanco, dentro de un contenedor claro con bordes redondeados sobre la cabecera oscura.
- La plantilla base incluirá la cabecera, el logotipo, la navegación ya existente y la referencia a la única hoja de estilos. Las plantillas hijas mantendrán sus IDs y elementos funcionales actuales.
- En computador se conservará el área central de consulta y un panel visual para el historial activo. En celular estos bloques se apilarán en orden de lectura, sin ocultar el envío ni agregar navegación para conversaciones anteriores.
- `app.js` y `perfil.js` conservarán mensajes, tiempos, solicitudes, CSRF y manejo de errores. Solo asignarán un estado visual explícito al área de estado para que CSS pueda distinguir espera, espera prolongada, éxito y error.
- Las respuestas de autenticación alojadas por el proveedor y los cuerpos de texto plano del callback no se reescriben, porque hacerlo requeriría modificar las vistas Python. La navegación local de acceso y los estados HTML propios de consulta/perfil sí se estilizan.
- Las pruebas de `test_page.py` comprobarán que consulta y perfil usan la plantilla base y referencian la hoja de estilos y el logo estáticos; además se comprobará la presencia de los recursos y se mantendrá el resto de aserciones actuales.

## Riesgos y límites

- La apariencia de la pantalla alojada de autenticación no está bajo control de las plantillas de Tiza.ia; no se alterará el proveedor ni se añadirá otra pantalla.
- El historial expuesto por la interfaz corresponde a la conversación activa. No se incorpora listado o recuperación de conversaciones anteriores ni se cambia la API.
- El color dorado sobre el verde principal ofrece contraste insuficiente para texto normal; debe limitarse a decoración o usarse sobre el verde oscuro.
- La validación automatizada no reemplaza una revisión visual en anchos de 360 px y 1280 px ni la verificación de navegación por teclado.
