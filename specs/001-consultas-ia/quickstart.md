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

Con el archivo `.env` configurado:

```powershell
python manage.py migrate
python manage.py test
python manage.py runserver
```

Abrir `http://127.0.0.1:8000/`. Escribir una consulta general, enviarla y verificar que aparece
la respuesta. Enviar una pregunta de seguimiento y confirmar que continúa el contexto de la
conversación. Abrir una sesión distinta y confirmar que no recibe ese contexto.

La interfaz consume `POST /api/consultas/` desde el mismo origen. El formato de solicitud,
respuesta y errores está en [contracts/openapi.yaml](contracts/openapi.yaml). La suite automática
usa un doble del servicio Gemini: no necesita API key ni realiza llamadas facturables.

## Escenarios de validación

- Consulta vacía o con espacios: mensaje correctivo y ninguna llamada a Gemini.
- Respuesta exitosa: estado de espera inmediato y respuesta visible.
- Seguimiento: contexto de una conversación, sin mensajes de otra.
- Demora: mensaje de espera después de 10 segundos; timeout controlado por configuración.
- Error del proveedor, respuesta bloqueada o respuesta sin texto: mensaje claro, consulta
  conservada para reintento y contexto previo intacto.
- Expiración: después del TTL configurado, la conversación no puede consultarse y se elimina
  con la limpieza de vencidos.
