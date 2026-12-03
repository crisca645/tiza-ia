---
description: "Tareas para implementar el núcleo de consultas jurídicas con IA"
---

# Tareas: Núcleo de consultas jurídicas con IA

**Entrada**: Documentos de diseño en `specs/001-consultas-ia/`

**Prerequisitos**: `plan.md`, `spec.md`, `research.md`, `data-model.md`,
`contracts/openapi.yaml` y `quickstart.md`

**Pruebas**: Se aplicará TDD, solicitado por el usuario: escribir primero las pruebas de cada
capa, comprobar que fallan por la funcionalidad pendiente y después implementar. Las pruebas
usan Django y dobles locales; ninguna prueba automática llama a Gemini.

**Organización**: Las tareas funcionales están agrupadas por historia de usuario. Cada fase
termina en un checkpoint de revisión y commit manual; no se automatizan commits.

## Formato

Cada tarea usa `- [ ] T### [P?] [US?] Descripción con rutas`.

- **[P]**: La tarea puede ejecutarse en paralelo con otra marcada igual, en archivos distintos.
- **[US1]**: Tarea de la historia de usuario P1.
- Las tareas de setup, fundamentos y polish no llevan etiqueta de historia.
- Todas las tareas indican los archivos que deben crearse o modificarse.

## Fase 1: Setup del proyecto Django

**Propósito**: Preparar entorno, dependencias, configuración inicial y estructura Django.

- [X] T001 [P] Crear `requirements.txt` con Django 5.2 LTS, `requests` y `python-dotenv`, sin dependencias de pago.
- [X] T002 [P] Crear `.env.example` con `DJANGO_SECRET_KEY` y `GEMINI_API_KEY` vacíos, y valores de ejemplo para `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` y `CONVERSATION_TTL_MINUTES`; verificar en `.gitignore` que `.env`, `.venv/` y `db.sqlite3` sigan excluidos.
- [X] T003 Crear y activar el entorno virtual `.venv\` e instalar las dependencias desde `requirements.txt`; no copiar secretos al entorno ni al repositorio.
- [X] T004 Inicializar el proyecto y la app Django según `plan.md`: crear `manage.py`, `config/settings.py`, `config/urls.py`, `config/wsgi.py`, `consultas/apps.py`, `consultas/urls.py` y los paquetes `consultas/services/` y `consultas/tests/`; cargar `.env` en desarrollo, configurar SQLite, sesiones, CSRF, plantillas y archivos estáticos sin fijar secretos.

**Checkpoint — Grupo 1**: Revisar el entorno, dependencias, `.env.example`, exclusiones de Git y estructura Django; hacer commit manual antes de continuar.

## Fase 2: Fundamentos para pruebas

**Propósito**: Habilitar pruebas de API sin llamadas reales ni consumo de cuota.

- [X] T005 Crear `consultas/tests/fakes.py` con un doble sustituible del servicio de IA que permita configurar respuesta, error y timeout, y registrar las llamadas/contextos recibidos sin hacer solicitudes de red.

**Checkpoint — Grupo 2**: Revisar el doble de prueba y su aislamiento de red; hacer commit manual antes de implementar la historia.

## Fase 3: User Story 1 — Consultar y dar seguimiento a un caso jurídico (P1) 🎯 MVP

**Objetivo**: Enviar consultas no vacías, recibir respuestas de Gemini y continuar el contexto
aislado por conversación, con estados claros de espera y error.

**Prueba independiente**: Desde la página, enviar una consulta general, ver la respuesta,
enviar una pregunta de seguimiento y confirmar que mantiene el contexto; comprobar también
entrada vacía, fallo/timeout y aislamiento al usar otra sesión.

### Pruebas TDD de US1 — escribir antes de implementar

- [X] T006 [P] [US1] Escribir en `consultas/tests/test_models.py` pruebas para UUID y campos obligatorios de conversación/mensaje, contenido no vacío, roles `user`/`assistant`, relación, secuencia única y ordenada, marcas de tiempo y renovación de expiración según `data-model.md`.
- [X] T007 [P] [US1] Escribir en `consultas/tests/test_cleanup.py` pruebas para que la limpieza elimine conversaciones vencidas y sus mensajes relacionados, pero conserve conversaciones vigentes, según `data-model.md`.
- [X] T008 [P] [US1] Escribir en `consultas/tests/test_gemini_service.py` pruebas con HTTP mock para método POST, modelo y clave desde configuración, encabezado `x-goog-api-key`, timeout configurable, conversión del historial y respuestas fallidas; prohibir llamadas reales a Gemini.
- [X] T009 [P] [US1] Escribir en `consultas/tests/test_api.py` pruebas Django para `POST /api/consultas/`: éxito que persiste el turno y crea conversación, seguimiento con contexto aislado, entrada vacía sin llamar al servicio, sesión ajena/ID inválido, errores del proveedor, timeout y rechazo CSRF; usar el doble de `consultas/tests/fakes.py`.
- [X] T010 [P] [US1] Escribir en `consultas/tests/test_page.py` pruebas Django para que `GET /` sirva el formulario accesible, el aviso de no ingresar datos sensibles y la carga del JavaScript que consume el endpoint.

### Implementación de US1 — después de las pruebas

- [X] T011 [US1] Implementar `Conversation` y `Message` en `consultas/models.py` y su migración en `consultas/migrations/0001_initial.py`, aplicando las definiciones canónicas de `data-model.md#conversation` a `Conversation.id`, `Conversation.session_key`, `Conversation.created_at`, `Conversation.updated_at` y `Conversation.expires_at`, y de `data-model.md#message` a `Message.id`, `Message.conversation_id`, `Message.sequence`, `Message.role`, `Message.content` y `Message.created_at`; conservar UUID, enum, secuencia única por conversación y borrado en cascada.
- [X] T012 [US1] Implementar `consultas/management/commands/clean_expired_conversations.py` para borrar conversaciones vencidas y mensajes relacionados, usando `Conversation.expires_at` según `data-model.md#conversation` sin borrar conversaciones vigentes.
- [ ] T013 [US1] Implementar la interfaz desacoplada `consultas/services/base.py` y el adaptador `consultas/services/gemini.py`: enviar HTTP POST a GenerateContent, leer `GEMINI_API_KEY`, `GEMINI_MODEL` y `GEMINI_TIMEOUT_SECONDS` de configuración, mapear `Message.role` y `Message.content` según `data-model.md#message` (el rol interno `assistant` se traduce a `model` para Gemini), conservar el orden contextual y normalizar errores sin filtrar clave ni respuesta cruda.
- [ ] T014 [US1] Implementar la vista y ruta de `POST /api/consultas/` en `consultas/views.py`, `consultas/urls.py` y `config/urls.py` conforme a `contracts/openapi.yaml`: parsear JSON, rechazar consulta vacía, iniciar o continuar conversación, validar `Conversation.id`, `Conversation.session_key` y `Conversation.expires_at` conforme a `data-model.md#conversation`, ordenar `Message.sequence` conforme a `data-model.md#message`, guardar el turno solo tras respuesta válida y devolver errores JSON con estados 400/403/404/502/504.
- [ ] T015 [US1] Implementar la página mínima en `consultas/templates/consultas/index.html` y `consultas/static/consultas/app.js`: consumir el endpoint con `fetch` same-origin y CSRF, mantener el ID solo en memoria de página, impedir envío vacío, mostrar espera inmediata y aviso tras 10 segundos, conservar el texto para reintento y presentar respuesta/error sin estilo de marca ni almacenamiento local.

**Checkpoint — Grupo 3**: Ejecutar las pruebas Django de US1, recorrer los criterios de aceptación y revisar el contrato; hacer commit manual si el incremento está completo.

## Fase 4: Polish y validación transversal

**Propósito**: Alinear documentación con la implementación y comprobar el MVP completo.

- [ ] T016 Actualizar `specs/001-consultas-ia/quickstart.md` para que comandos, variables de entorno, prueba Postman y escenarios coincidan con los archivos implementados; mantener la advertencia de no usar datos personales/sensibles ni publicar claves.
- [ ] T017 Validar `manage.py` con `python manage.py check` y `python manage.py test`, confirmar que las pruebas no contacten Gemini y completar los escenarios manuales de `specs/001-consultas-ia/quickstart.md` con datos sintéticos.

**Checkpoint — Grupo 4**: Revisar resultados de validación y cambios de documentación; hacer commit manual final.

## Dependencias y orden de ejecución

### Dependencias entre fases

- **Fase 1 — Setup**: T001 y T002 son independientes; T003 depende de T001; T004 depende de T002 y T003.
- **Fase 2 — Fundamentos**: T005 depende de T004 y bloquea las pruebas de integración con el proveedor.
- **Fase 3 — US1**: depende de T005. Las pruebas T006–T010 se escriben primero y pueden prepararse en paralelo porque usan archivos distintos. Las implementaciones se ejecutan después de sus pruebas.
- **Fase 4 — Polish**: T016 y T017 dependen de que US1 esté implementada; T017 depende además de que quickstart esté actualizado.

### Orden interno de US1

1. T006–T010: escribir pruebas independientes y observar su fallo esperado antes de implementar.
2. T011: modelos y migración; T012: expiración/limpieza; ambos siguen a sus pruebas.
3. T013: adaptador Gemini después de la prueba de proveedor y de los modelos.
4. T014: endpoint después de sus pruebas, modelos y adaptador.
5. T015: interfaz después de su prueba y del endpoint.
6. Completar T016–T017 para validar el incremento de extremo a extremo.

### Dependencias de historias

- **US1 (P1)**: única historia de esta especificación; comienza tras Setup y Fundamentos. No depende de otras historias.

## Oportunidades de paralelismo

- **Setup**: T001 y T002 pueden prepararse en paralelo (archivos distintos).
- **Pruebas US1**: T006, T007, T008, T009 y T010 pueden escribirse en paralelo después de T005; cada una tiene un archivo de prueba distinto.
- **Implementación**: mantener el orden modelo → limpieza → proveedor → endpoint → página para respetar dependencias. No paralelizar tareas que compartan `config/settings.py`, `consultas/models.py` o rutas.

### Ejemplo de trabajo paralelo para US1

```text
Después de T005, preparar en paralelo:
- T006: pruebas de Conversation/Message en consultas/tests/test_models.py
- T008: pruebas de Gemini en consultas/tests/test_gemini_service.py
- T009: pruebas del endpoint en consultas/tests/test_api.py
- T010: pruebas de página en consultas/tests/test_page.py

No comenzar T011–T015 hasta que las pruebas correspondientes estén escritas;
cada implementación debe demostrar primero el fallo esperado y luego pasar.
```

## Estrategia de implementación

### MVP

El MVP es **US1**: una consulta nueva, respuesta visible, contexto aislado de seguimiento,
rechazo de entrada vacía y mensajes de demora/error. No se incluyen login, historial por
usuario, marca, pagos ni cifrado.

1. Completar y revisar el grupo Setup; hacer commit manual.
2. Completar y revisar los fundamentos de pruebas; hacer commit manual.
3. Completar las pruebas TDD y la implementación de US1; verificarla de forma independiente.
4. Completar polish y validación documentada; hacer commit manual.

### Guía de commits

Los checkpoints de cada grupo son pausas de revisión para la persona usuaria. No crear commits
automáticamente ni agrupar cambios posteriores dentro de un checkpoint ya aprobado.

## Notas de cumplimiento

- El modelo Gemini gratuito puede usar el contenido para mejorar productos de Google. Limitar
  pruebas y uso a consultas generales sintéticas, sin datos personales ni jurídicos sensibles.
- Mantener `.env` fuera de Git; `.env.example` solo contiene nombres y valores no secretos.
- Las pruebas de servicio y endpoint usan dobles; las pruebas automatizadas no requieren API key
  ni consumen cuota de Gemini.
