# Contrato de interfaz: Identidad visual y maquetación

## Alcance

El contrato cubre las pantallas locales de consulta y perfil, su navegación compartida y la presentación de los estados que ya existen. No cambia rutas, permisos, peticiones, respuestas JSON, sesiones ni persistencia.

## Estructura compartida

- Las páginas de consulta y perfil comparten una cabecera con el logotipo de Tiza.ia y la navegación que ya está disponible.
- Ambas páginas cargan una sola hoja de estilos local.
- El logo se sirve desde los archivos estáticos, se presenta dentro de un contenedor claro redondeado y conserva sus píxeles originales.
- La página de consulta conserva el formulario, el aviso de privacidad, el área de mensajes y el envío CSRF-protegido.
- El perfil conserva sus campos, su formulario CSRF-protegido y el enlace para volver a la consulta.
- La pantalla `/login/` continúa iniciando el flujo externo actual; no se agrega una pantalla local de login ni se cambia su redirección.

## Identidad y adaptación

- Las variables de color de la hoja de estilos incluyen verde principal `#0F7B63`, verde oscuro `#17382A`, verde claro `#9CC9B9`, dorado `#F2C14E` y blanco `#FFFFFF`.
- Los títulos usan Poppins y el texto de lectura/interacción DM Sans, servidas localmente; no se permiten referencias remotas de fuentes.
- Los botones principales usan verde con texto blanco; los campos y botones tienen un indicador visible de foco por teclado.
- En computador se conserva el área central de consulta junto al historial activo; en celular ambos bloques se ordenan verticalmente y no requieren desplazamiento horizontal.
- El contenido extenso puede crecer sin ocultar el campo de consulta ni el botón de envío.
- El dorado se usa como destello decorativo, no como texto normal sobre el verde principal.

## Presentación de estados

- El texto de estado existente mantiene su contenido y su orden temporal.
- Los scripts ya existentes distinguen visualmente espera, espera prolongada, éxito y error sin modificar solicitudes ni la persistencia.
- Un error de consulta mantiene el texto ingresado y el comportamiento actual de reintento.
- Las respuestas de error de texto plano de autenticación no forman parte del contrato visual; su código HTTP y contenido permanecen intactos.

## Verificación con Django

- Las respuestas de consulta y perfil usan la plantilla base compartida.
- El HTML renderizado referencia la hoja de estilos y el logotipo estáticos locales.
- Los recursos locales pueden localizarse en los descubridores de estáticos de Django.
- Las pruebas existentes siguen comprobando formularios, CSRF, enlaces, scripts y los flujos actuales.
