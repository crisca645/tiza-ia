# Implementation Plan: Núcleo de consultas jurídicas con IA

**Branch**: `master` (rama activa; no se creó una rama de feature) | **Date**: 2026-12-02 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-consultas-ia/spec.md`

## Summary

Crear una aplicación web Django con una página HTML sencilla y un endpoint REST JSON para
consultas jurídicas generales. El servidor enviará las consultas al endpoint GenerateContent
de Gemini mediante HTTP POST. Una conversación efímera se asociará a la sesión anónima del
navegador; sus mensajes se guardarán en SQLite mientras permanezca activa, sin crear cuentas
ni historial persistente por usuario. El servicio de IA, las vistas y los modelos se mantendrán
en capas separadas. La clave, el modelo y el tiempo de espera se configurarán en `.env`.

## Technical Context

**Language/Version**: Python 3.12 como mínimo; Python 3.13 es la versión local prevista.

**Primary Dependencies**: Django 5.2 LTS; `requests` para HTTP POST al proveedor y
`python-dotenv` para cargar `.env` en desarrollo. Se usará `JsonResponse` de Django para el
endpoint, evitando una dependencia adicional para una API de un solo recurso.

**Storage**: SQLite para desarrollo. Las conversaciones y mensajes se almacenan temporalmente
con fecha de expiración; no son historial persistente ligado a cuentas.

**Testing**: Ejecutor integrado de Django, `django.test.TestCase` y `Client`; dobles/mocks del
servicio Gemini en las pruebas para no contactar el proveedor ni consumir cuota.

**Target Platform**: Servidor web Python y navegador moderno; desarrollo local en Windows y
PowerShell.

**Project Type**: Aplicación web Django de una sola unidad desplegable.

**Performance Goals**: Mostrar el estado de procesamiento en menos de 1 segundo; mostrar la
respuesta en menos de 2 segundos después de recibirla; detener la espera al superar el timeout
configurado. El estado de demora definido en la especificación aparece después de 10 segundos.

**Constraints**: `GEMINI_API_KEY`, `GEMINI_MODEL` y `GEMINI_TIMEOUT_SECONDS` se leen del entorno;
el valor secreto nunca se incluye en el código, HTML, respuestas, trazas ni Git. `.env` ya está
incluido en `.gitignore`. Usar un modelo con nivel gratuito disponible; verificar límites y
condiciones vigentes antes de cada prueba. No enviar información personal ni contenido jurídico
sensible a Gemini. No incluir inicio de sesión, historial de usuario, marca, pagos ni cifrado.

**Scale/Scope**: Una página HTML con JavaScript mínimo, un endpoint POST JSON, una capa de
vistas, una capa de servicio de proveedor y modelos de conversación/mensaje. Sin cuentas,
streaming, RAG, adjuntos, proveedor alternativo implementado ni persistencia de largo plazo.

## Constitution Check

**Puerta inicial (antes de Phase 0):**

- **Stack y costo**: PASS — Python 3.12 o superior, Django y SQLite; las dependencias elegidas
  son gratuitas. El nivel gratuito de Gemini tiene modelos y cuotas limitados.
- **Secretos e identidad**: PASS — clave y configuración en variables de entorno desde `.env`,
  ignorado por Git. No se implementa identidad ni se almacenan contraseñas; Auth0 queda fuera
  hasta que una funcionalidad incorpore cuentas.
- **Aislamiento**: PASS — cada conversación se vincula a la sesión anónima que la creó; las
  operaciones de lectura/escritura no aceptan conversaciones ajenas a esa sesión.
- **Datos sensibles**: PASS CON LÍMITE — el uso se limita a consultas generales sin datos
  personales ni contenido jurídico sensible identificable. La capa gratuita de Gemini puede
  utilizar el contenido para mejorar productos de Google. La aceptación de contenido sensible
  queda bloqueada hasta diseñar e implementar cifrado y protecciones adicionales.
- **REST, capas y pruebas**: PASS — API JSON; vista, proveedor y modelos separados; pruebas
  automáticas con dobles del proveedor.

No se identifica una violación constitucional dentro del alcance limitado anterior. Si el
producto necesita consultas de casos reales que incluyan información sensible, esta puerta debe
reabrirse antes de habilitar ese uso.

## Project Structure

### Documentation (this feature)

```text
specs/001-consultas-ia/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.yaml
└── tasks.md                 # Se genera con /speckit-tasks
```

### Source Code (repository root)

```text
manage.py
config/
├── settings.py
├── urls.py
└── wsgi.py
consultas/
├── models.py
├── views.py
├── urls.py
├── services/
│   ├── __init__.py
│   ├── base.py
│   └── gemini.py
├── templates/
│   └── consultas/
│       └── index.html
├── static/
│   └── consultas/
│       └── app.js
└── tests/
    ├── test_models.py
    ├── test_views.py
    └── test_services.py
.env.example
.gitignore
requirements.txt
```

**Structure Decision**: El repositorio no contiene actualmente un proyecto Django. Se propone
una única aplicación Django `consultas` y el paquete de configuración `config`. La vista valida
la solicitud y devuelve JSON; `services/gemini.py` adapta el contrato común del proveedor a
Gemini; los modelos persisten los mensajes temporales. La página y su JavaScript se sirven
desde Django para mantener la llamada `fetch` en el mismo origen.

## Complexity Tracking

No hay excepciones constitucionales que requieran justificación.

## Implementation Notes

- Obtener o crear la sesión anónima antes de asociar una conversación y exigir cookie de sesión
  y protección CSRF para la llamada desde el mismo origen.
- Al crear una conversación, devolver un identificador opaco; en seguimientos, comprobar que
  pertenece a la sesión actual antes de construir el contexto.
- Enviar a Gemini la secuencia completa de mensajes de esa conversación y la consulta actual.
  Mapear el rol interno `assistant` al rol `model` esperado por Gemini. No mezclar
  conversaciones ni truncar silenciosamente el contexto.
- Persistir el nuevo par de mensajes solo cuando se reciba una respuesta no vacía. Ante error o
  timeout, conservar el texto para reintento en el navegador y no alterar el contexto guardado.
- Usar una expiración por inactividad configurable (`CONVERSATION_TTL_MINUTES`, valor inicial
  60) y eliminar conversaciones vencidas; esto limita la retención del contexto temporal.
- Los errores externos se normalizan a mensajes claros; no se devuelven cuerpos del proveedor,
  claves ni trazas al navegador.
- La vista API debe devolver errores JSON también para fallos CSRF; cookies seguras y HTTPS se
  activan en despliegues HTTPS.
- En la página, advertir que no se ingresen datos personales, identificables o confidenciales.
