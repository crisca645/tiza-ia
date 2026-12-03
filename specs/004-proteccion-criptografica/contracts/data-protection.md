# Contrato: protección de datos sensibles

## Alcance del contrato

No se agregan rutas públicas. Se conservan las rutas y formas de éxito existentes de consultas y perfil definidas por las funcionalidades 001 y 002. Este contrato añade el comportamiento visible cuando la aplicación no puede proteger o recuperar información.

## API de consultas

### `POST /api/consultas/`

- La autenticación, permisos, CSRF, propiedad de conversación y formato JSON siguen rigiéndose por el contrato existente.
- Cuando la clave está disponible, los cuerpos de éxito conservan la forma actual. La API puede mostrar al propietario su consulta y la respuesta en claro; al persistir, ambos valores se almacenan cifrados.
- Antes de llamar a Gemini, la aplicación comprueba que puede cifrar y recuperar los valores necesarios. Si la clave falta o es inválida, no llama a Gemini, no guarda el turno y devuelve `503 Service Unavailable` con:

```json
{
  "error": "proteccion_no_disponible",
  "mensaje": "No se puede procesar la información protegida en este momento."
}
```

- Un fallo de autenticidad/descifrado de un mensaje existente devuelve el mismo error seguro y no incluye el contenido ni los detalles de la clave.
- La página de consulta (`GET /`) y las vistas de perfil que no puedan descifrar los datos devuelven un error `503` controlado; no renderizan tokens ni texto legado.
- Ninguna respuesta JSON incorpora datos guardados de otra persona, tokens cifrados, claves, trazas o respuestas crudas del proveedor.

## Perfil

- `GET /cuenta/perfil/` presenta en claro únicamente el nombre y la institución del propietario autenticado. Si no se puede descifrar el perfil, muestra una respuesta controlada `503` sin el valor almacenado.
- `POST /cuenta/perfil/` conserva el JSON y CSRF existentes. Si no puede cifrar, devuelve `503` con el código `proteccion_no_disponible` y mensaje genérico, sin actualizar a texto claro.
- Los permisos y la propiedad siguen comprobándose antes de mostrar o actualizar el perfil. El acceso administrativo no habilita una excepción para leer perfiles ajenos.

## Persistencia, registros y transporte

- Una lectura directa de los campos de contenido en la base de datos no permite reconstruir el texto sin una clave válida.
- Los errores operativos solo registran una categoría estable y datos de diagnóstico no sensibles; no registran consultas, respuestas, perfiles ni claves.
- En producción, el canal no seguro se redirige a HTTPS o se rechaza antes de transferir datos sensibles. En desarrollo local, con `DJANGO_HTTPS_ENABLED=false`, continúa disponible `http://127.0.0.1:8000`.

## Pruebas de contrato

- Confirmar que una escritura válida almacena tokens y que las vistas autorizadas recuperan el valor original.
- Confirmar que el error por clave ausente es `503`, no revela contenido y no invoca Gemini.
- Confirmar que otro usuario no recibe el contenido aunque conozca el identificador de la conversación.
- Confirmar que los mensajes/registros de error no incluyen cadenas centinela introducidas en los datos.
