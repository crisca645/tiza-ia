# Investigación: Identidad visual y maquetación de la interfaz

**Fecha**: 2026-12-02

## Fuentes tipográficas: alojamiento local o servicio externo

**Decisión**: Incluir los archivos web de Poppins y DM Sans en los archivos estáticos de Tiza.ia, junto con los avisos `OFL.txt` de cada familia. Las páginas los solicitarán desde el mismo origen de la aplicación y no desde Google Fonts u otro servidor externo.

**Justificación**:

- La prioridad de esta funcionalidad es no enviar solicitudes de tipografía de los usuarios a terceros. Servir los archivos desde Tiza.ia evita una petición del navegador a un proveedor de fuentes y no expone a ese proveedor los metadatos de esa petición, como la dirección IP y los encabezados del navegador.
- La distribución oficial de ambas familias en el repositorio de Google Fonts incluye un `OFL.txt`. La SIL Open Font License 1.1 permite usar, incrustar y redistribuir las fuentes sin costo, con la condición de acompañar las copias con el aviso y la licencia.
- Mantener las fuentes en el proyecto evita depender de la disponibilidad del proveedor de fuentes durante el uso de la aplicación y no requiere añadir dependencias de ejecución.
- Se incluirán solo los pesos y subconjuntos necesarios para las pantallas, con cobertura de caracteres latinos usados en español. Los archivos se servirán localmente; no se insertará una hoja de estilos remota ni una URL de fuentes externas.

**Alternativas consideradas**:

- **Cargar desde Google Fonts u otro CDN**: fácil de integrar y de mantener, pero cada cliente debe solicitar archivos a un tercero. Se descarta por la prioridad de privacidad indicada por el usuario.
- **Usar únicamente fuentes del sistema**: evita transferir archivos, pero no garantiza la tipografía solicitada ni una identidad visual consistente. Se conserva solo como alternativa de respaldo si una fuente local no llega a cargar.

**Fuentes consultadas**:

- [Repositorio oficial de Poppins y su licencia](https://github.com/google/fonts/tree/main/ofl/poppins) y [texto OFL](https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/OFL.txt).
- [Repositorio oficial de DM Sans y su licencia](https://github.com/google/fonts/tree/main/ofl/dmsans) y [texto OFL](https://raw.githubusercontent.com/google/fonts/main/ofl/dmsans/OFL.txt).
- [Preguntas frecuentes de Google Fonts](https://fonts.google.com/faq#privacy), como referencia del modo de carga alojado remotamente.

## Paleta y contraste

**Decisión**: Usar las cinco variables acordadas por el usuario: verde principal `#0F7B63`, verde oscuro `#17382A`, verde claro `#9CC9B9`, dorado `#F2C14E` y blanco `#FFFFFF`. Mantener toda la paleta en una sola hoja de estilos.

**Justificación**: Los cálculos de luminancia arrojan 5.21:1 para blanco sobre verde principal, 12.84:1 para blanco sobre verde oscuro, 7.01:1 para verde oscuro sobre verde claro y 7.65:1 para dorado sobre verde oscuro. Esas combinaciones superan los mínimos AA de 4.5:1 para texto normal y 3:1 para texto grande establecidos por WCAG 2.2. El dorado sobre verde principal da 3.10:1 y no se usará para texto normal; se reservará para destellos decorativos u otros usos que mantengan contraste suficiente.

**Fuentes consultadas**:

- [WCAG 2.2, criterio 1.4.3: contraste mínimo](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).
- [WCAG 2.2, criterio 2.4.7: foco visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html).

## Plantilla y presentación

**Decisión**: Utilizar herencia de plantillas Django ya disponible para compartir cabecera, logo y navegación entre la página de consulta y el perfil. Mantener una única hoja de estilos con variables CSS y adaptar con reglas de presentación la distribución de consulta e historial.

**Justificación**: El código actual ya usa plantillas Django, archivos estáticos, formularios CSRF y JavaScript para las respuestas y estados de la consulta. La herencia de plantillas evita duplicar la cabecera; una única hoja de estilos cumple la decisión del usuario y permite ajustar la paleta en un único lugar. No se añaden frameworks, librerías ni dependencias de pago.

**Logo**: El archivo `assets/tiza_logo.jpeg` permanece intacto. Se copia a los estáticos de la aplicación y se presenta dentro de un contenedor claro redondeado para separarlo del fondo verde oscuro.

**Estados**: Los elementos de estado ya existen en el HTML y los scripts. Los scripts actuales solo expondrán qué estado visual se está mostrando; no se cambiarán las solicitudes, los mensajes, el intervalo de espera ni la lógica de manejo de respuestas.

**Límites observados**:

- La ruta local de inicio de sesión redirige directamente al proveedor de identidad; no existe una página de inicio de sesión controlada por Tiza.ia. El diseño no añadirá una pantalla ni cambiará el flujo externo.
- El historial que ya presenta la interfaz corresponde a la conversación activa. No existe un listado de conversaciones anteriores dentro del alcance ni se modificará el backend para agregarlo.
- Las respuestas de error de texto plano generadas por las vistas de autenticación quedan fuera del cambio visual para respetar la restricción de no editar la lógica del backend.
