# Inicio rápido y validación

Guía de desarrollo local y pruebas para la funcionalidad. No introducir datos reales,
identificables o confidenciales. El nivel gratuito de Gemini puede usar el contenido para
mejorar productos de Google y tiene cuotas limitadas; verificar los términos y precios actuales
antes de cada uso.

## Prerrequisitos

- Python 3.12 o superior (Python 3.13 recomendado para el entorno del equipo).
- Acceso a Google AI Studio y una API key válida.
- Postman para probar directamente la API externa.

## Preparar el entorno

Desde PowerShell, en la raíz del proyecto:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Editar `.env` local y completar las variables:

```dotenv
GEMINI_API_KEY=PEGA_AQUI_TU_API_KEY
GEMINI_MODEL=gemini-3.8-flash
GEMINI_TIMEOUT_SECONDS=30
CONVERSATION_TTL_MINUTES=60
```

Obtener la clave desde [Google AI Studio API keys](https://aistudio.google.com/api-keys).
Usar únicamente un modelo disponible en el nivel gratuito de la cuenta. `.env` está excluido
de Git por `.gitignore`; nunca pegar la clave en código, Postman exportado, capturas ni commits.

## Probar Gemini directamente con Postman

1. En Postman, crear variables de entorno `gemini_api_key` (marcada como **secret**) y
   `gemini_model` (por ejemplo, `gemini-3.8-flash`).
2. Crear una solicitud **POST** con esta URL:

   ```text
   https://generativelanguage.googleapis.com/v1beta/models/{{gemini_model}}:generateContent
   ```

3. Añadir los encabezados:

   ```text
   Content-Type: application/json
   x-goog-api-key: {{gemini_api_key}}
   ```

4. Seleccionar **Body → raw → JSON** y enviar una consulta sintética:

   ```json
   {
     "contents": [
       {
         "parts": [
           {
             "text": "¿Qué principios generales orientan la convivencia escolar?"
           }
         ]
       }
     ]
   }
   ```

5. Esperar una respuesta HTTP exitosa y revisar `candidates[0].content.parts[].text`. Si no hay
   candidato, revisar `promptFeedback` y la disponibilidad/cuota del modelo. No guardar ni
   compartir el valor secreto al exportar la colección.

Referencia: [GenerateContent REST](https://ai.google.dev/api/generate-content/generate-content).

## Ejecutar y probar la aplicación

Con `DJANGO_SECRET_KEY` configurada en `.env`, inicia la aplicación:

```powershell
python manage.py migrate
python manage.py runserver
```

Abrir `http://127.0.0.1:8000/`. La página presenta un formulario accesible y advierte que no se
ingresen datos personales ni información sensible o confidencial. Al enviar una consulta,
JavaScript llama al endpoint del mismo origen con la cookie de sesión y el token CSRF. Muestra
el estado de procesamiento de inmediato y, si pasan 10 segundos, indica que sigue esperando.
Tras una respuesta válida, muestra la consulta y la respuesta; las preguntas posteriores
mantienen el contexto de esa conversación. Si ocurre un error, el texto permanece en el campo
para poder reintentarlo. El identificador de conversación se conserva solo en memoria de la
página; al recargar, comienza una conversación nueva.

### Endpoint de la aplicación

La interfaz consume `POST /api/consultas/` con `Content-Type: application/json`. Para iniciar
una conversación, enviar:

```json
{
  "consulta": "¿Qué principios generales orientan la convivencia escolar?"
}
```

Para continuarla, incluir el `conversation_id` recibido:

```json
{
  "conversation_id": "8f4bca7e-c9f6-4e31-b988-048634ac3012",
  "consulta": "¿Cómo se comunican esos principios a las familias?"
}
```

Una respuesta exitosa contiene `conversation_id` y `respuesta`. Los errores JSON usan los
códigos HTTP 400 (solicitud o consulta vacía), 403 (CSRF), 404 (conversación inexistente,
expirada o ajena a la sesión), 502 (fallo del proveedor o respuesta inutilizable) y 504
(timeout). El formato completo está en [contracts/openapi.yaml](contracts/openapi.yaml).

### Ejecutar las pruebas

```powershell
python manage.py test
```

Las pruebas usan `FakeAIService` y mocks HTTP; no llaman a Gemini ni requieren
`GEMINI_API_KEY`. Django sí requiere `DJANGO_SECRET_KEY` para cargar la configuración.

## Escenarios de validación

- Consulta vacía o con espacios: mensaje correctivo y ninguna llamada a Gemini.
- Respuesta exitosa: estado de espera inmediato y respuesta visible.
- Seguimiento: contexto de una conversación, sin mensajes de otra.
- Demora: mensaje de espera después de 10 segundos; timeout controlado por configuración.
- Error del proveedor, respuesta bloqueada o respuesta sin texto: mensaje claro, consulta
  conservada para reintento y contexto previo intacto.
- Expiración: después del TTL configurado, la conversación no puede consultarse y se elimina
  con la limpieza de vencidos.
