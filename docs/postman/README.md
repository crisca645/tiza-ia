# Evidencia de API con Postman

Colección para verificar las peticiones POST del proyecto: primero contra la API de Google AI Studio (el hito de integración del documento de requerimientos) y después contra la API de Tiza.ia.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `Tiza-ia.postman_collection.json` | Las solicitudes y sus pruebas automáticas (`pm.test`) |
| `Tiza-ia.postman_environment.json` | Variables del entorno, con los secretos **vacíos** |

Los dos archivos no contienen ninguna clave. **Nunca** exportes el entorno con valores reales ni lo subas a Git.

## Preparación

1. En Postman: **Import** y selecciona los dos archivos.
2. Elige el entorno **Tiza.ia (local o Render)** arriba a la derecha.
3. Rellena las variables (columna *Current value*, que no se exporta):
   - `base_url`: `http://127.0.0.1:8000` en local o `https://tiza-ia.onrender.com` en Render.
   - `gemini_api_key`: tu clave de Google AI Studio.
   - `gemini_model`: el modelo que usas (por ejemplo `gemini-3.1-flash-lite`).
   - `sessionid` y `csrftoken`: salen del navegador (ver abajo).

### Cómo obtener `sessionid` y `csrftoken`

La API de Tiza.ia usa la sesión de Auth0 y protección CSRF, así que Postman necesita las cookies de una sesión real.

1. Inicia sesión en Tiza.ia en el navegador (con un usuario con suscripción vigente; para la carpeta de documentos, con Plan Avanzado).
2. Abre las herramientas de desarrollo (`F12`) → **Application** (Chrome) → **Cookies** → la dirección de Tiza.ia.
3. Copia el valor de `sessionid` y el de `csrftoken` a las variables del entorno.
4. Al cerrar sesión o vencer la cookie, repite el proceso.

## Qué comprueba cada carpeta

**1. Gemini directo.** Una consulta a `generateContent` con la clave `x-goog-api-key`. Espera 200 y un texto de respuesta.

**2. API de Tiza.ia.** Casos de éxito y de error de `/api/consultas/` y `/api/documentos/`:

| Solicitud | Resultado esperado |
|---|---|
| Sin sesión ni token CSRF | 403 `csrf_invalido` |
| Sin sesión (con token CSRF) | 401 `autenticacion_requerida` |
| Con sesión pero sin token CSRF | 403 `csrf_invalido` |
| Consulta vacía | 400 `consulta_vacia` |
| Campos no permitidos | 400 `solicitud_invalida` |
| JSON inválido | 400 `json_invalido` |
| Conversación inexistente | 404 `conversacion_invalida` |
| Consulta válida y continuación | 200 con `respuesta` y `conversation_id` |
| Documento con tipo inválido | 400 `tipo_invalido` |
| Generar documento (Plan Avanzado) | 200 con `conversation_id` |

Antes de **Consulta sin sesión (con token CSRF)** y **Consulta sin sesión ni token CSRF**, borra las cookies de Postman (**Cookies → Remove all**), para que no se envíe una sesión guardada.

**3. Confirmación de pago.** La confirmación de PayU llega sin sesión. Con una firma inválida debe rechazarse (400, o 503 si el servidor no tiene credenciales de PayU) sin cambiar ninguna suscripción; con tipo de contenido incorrecto, 400; por GET, 405.

## Ejecutar y guardar la evidencia

1. Pulsa **Run** sobre la colección y ejecuta las carpetas 2 y 3 (y la 1 si tienes la clave de Gemini).
2. Para la evidencia, toma capturas de la pestaña **Test Results** de cada solicitud y del resumen del *Collection Runner*, **sin que se vean las claves ni las cookies**.
3. También se puede ejecutar desde la terminal con Newman (`npm i -g newman`):

```powershell
newman run docs/postman/Tiza-ia.postman_collection.json -e docs/postman/Tiza-ia.postman_environment.json --env-var sessionid=VALOR --env-var csrftoken=VALOR --env-var gemini_api_key=VALOR
```

## Notas

- Las solicitudes "Consulta válida", "Continuar la misma conversación" y "Generar documento" llaman a Gemini y necesitan una clave válida en el servidor y suscripción vigente.
- En Render gratuito la primera solicitud puede tardar hasta un minuto porque el servicio se duerme.
- Los casos de error se probaron con Newman contra un servidor local con un servicio de IA simulado: 14 solicitudes y 33 comprobaciones, todas aprobadas.
