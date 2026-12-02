# Investigación: Núcleo de consultas jurídicas con IA

## Decisiones

### Python y Django

- **Decisión**: Python 3.12 o superior; desarrollo local con Python 3.13 y Django 5.2 LTS.
- **Rationale**: La documentación oficial de Django 5.2 incluye Python 3.13 entre sus versiones
  compatibles. La línea 5.2 es LTS y reduce cambios inesperados durante el MVP.
- **Alternativas consideradas**: Django 6.x. Se mantiene la línea LTS 5.2 para priorizar soporte
  prolongado y compatibilidad verificada con el Python instalado en el equipo.
- **Fuente**: [Django 5.2 release notes](https://docs.djangoproject.com/en/5.2/releases/5.2/).

### API REST de Gemini

- **Decisión**: Integrar directamente el endpoint GenerateContent mediante HTTP POST desde el
  servidor, usando `requests`; no usar el SDK para esta primera integración.
- **Rationale**: El endpoint oficial es
  `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`.
  La solicitud acepta `contents` como una secuencia de turnos, y la documentación especifica
  que para una conversación multi-turn se envía el historial junto con la consulta actual.
  El adaptador traduce el rol interno `assistant` al rol `model` que representa una respuesta
  previa de Gemini. Esto satisface la decisión de usar HTTP POST y facilita mantener una
  interfaz desacoplada del proveedor.
- **Autenticación/configuración**: Enviar la clave en el encabezado `x-goog-api-key`; el modelo
  y timeout se leen de variables de entorno. Nunca exponer la clave al navegador.
- **Errores**: Considerar HTTP no exitoso, respuesta JSON inválida, respuesta bloqueada sin
  candidato y candidato sin texto como fallos del proveedor. Mapearlos a errores propios y no
  mostrar el cuerpo crudo de Google. Tratar el timeout como resultado distinto para presentar
  un mensaje de demora.
- **Alternativas consideradas**: SDK oficial de Gemini y nueva Interactions API. No se eligen
  porque el requerimiento pide expresamente POST REST desde el servidor; GenerateContent
  documenta explícitamente el contexto multi-turn requerido.
- **Fuentes**:
  - [GenerateContent REST reference](https://ai.google.dev/api/generate-content/generate-content)
  - [Gemini API getting started](https://ai.google.dev/gemini-api/docs/quickstart)

### Selección y gratuidad del modelo

- **Decisión**: Mantener el ID de modelo configurable con `GEMINI_MODEL`; usar
  `gemini-3.8-flash` como ejemplo de desarrollo mientras figure disponible en el nivel gratuito.
- **Rationale**: La documentación vigente enumera el modelo y su página de precios indica
  tokens de entrada/salida sin costo en nivel gratuito. La disponibilidad, cuotas y nombres
  cambian; el valor de ejemplo no debe quedar fijado en código.
- **Alternativas consideradas**: Un modelo de pago o uno fijo en la aplicación. Se descartan
  para respetar el costo cero y permitir cambios sin editar código.
- **Riesgo/privacidad**: Google indica que contenido de ciertos modelos en el nivel gratuito
  puede utilizarse para mejorar productos. Por tanto, este alcance se limita a consultas
  generales y datos sintéticos, sin información personal ni contenido jurídico confidencial.
- **Fuentes**:
  - [Gemini models](https://ai.google.dev/gemini-api/docs/models)
  - [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
  - [Gemini API terms](https://ai.google.dev/gemini-api/docs/terms)

### Persistencia temporal

- **Decisión**: Modelos Django `Conversation` y `Message` en SQLite para conservar contexto en
  el servidor mientras la conversación está activa, con propietario ligado a la sesión anónima
  y expiración por inactividad configurable.
- **Rationale**: SQLite no tiene costo y cumple el uso de desarrollo solicitado. La sesión
  diferencia conversaciones sin cuentas. La expiración evita convertir la memoria de contexto
  en historial de largo plazo.
- **Alternativas consideradas**: Mantener contexto solo en JavaScript o en memoria de proceso.
  Se descartan porque no satisfacen el almacenamiento server-side y pierden el contexto ante
  una petición a otro proceso o reinicio.
- **Límite**: Esta persistencia sin cifrado solo admite consultas generales no sensibles. No
  constituye una solución para expedientes o datos identificables.

### Configuración local y pruebas

- **Decisión**: Cargar `.env` en desarrollo con `python-dotenv`; mantener `.env` fuera de Git.
  Usar el runner, `TestCase` y `Client` de Django; sustituir la interfaz de IA por un doble de
  prueba para las pruebas automáticas.
- **Rationale**: `python-dotenv` carga valores desde `.env` al entorno y no reemplaza variables
  ya definidas por el proceso por defecto. Django incluye aislamiento transaccional, cliente
  de pruebas y descubrimiento de tests.
- **Alternativas consideradas**: Guardar secretos en settings o llamar Gemini en cada prueba.
  Se descartan por el riesgo de filtración y consumo/cuota no determinista.
- **Fuentes**:
  - [python-dotenv](https://pypi.org/project/python-dotenv/)
  - [Django testing overview](https://docs.djangoproject.com/en/5.2/topics/testing/overview/)

## Supuestos resueltos

- Timeout inicial: `GEMINI_TIMEOUT_SECONDS=30`, configurable por entorno; la interfaz informa
  que sigue esperando después de 10 segundos, según la especificación.
- Expiración inicial de una conversación inactiva: 60 minutos, configurable por
  `CONVERSATION_TTL_MINUTES`.
- El cliente conserva el identificador de conversación solo durante la página activa; recargar
  la página inicia una conversación nueva, no restaura historial.
- La capa gratuita de Gemini y sus condiciones se deben comprobar antes de usarla; no se
  incluye grounding ni otras opciones que puedan causar cobros adicionales.
