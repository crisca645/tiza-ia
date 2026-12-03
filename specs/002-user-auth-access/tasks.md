# Tareas: Gestión de usuarios y autenticación

**Entrada**: Diseño de `specs/002-user-auth-access/` (`plan.md`, `spec.md`, `research.md`,
`data-model.md`, `contracts/openapi.yaml` y `quickstart.md`).

**Organización**: tareas por historia de usuario, con pruebas antes del código de cada historia.
Cada checkpoint es un grupo de revisión y commit; no se ejecutan commits hasta que el equipo
revise el grupo.

## Fase 1: Preparación del proyecto

**Propósito**: preparar dependencias y configuración Auth0/Django sin exponer secretos.

- [X] T001 Escribir primero pruebas de configuración Auth0 con valores sintéticos, ajustes de sesión y middleware requerido en `consultas/tests/test_auth_settings.py`; las pruebas no deben leer `.env` ni contactar Auth0.
- [X] T002 [P] Agregar Authlib en un rango de versión compatible con Django 5.2 y Python 3.12+ en `requirements.txt`, sin instalar dependencias durante esta tarea.
- [X] T003 [P] Configurar `AUTH0_DOMAIN`, `AUTH0_CLIENT_ID` y `AUTH0_CLIENT_SECRET` desde el entorno, habilitar `django.contrib.auth`, `django.contrib.admin`, `django.contrib.messages` y sus middlewares, y revisar cookies/sesiones en `config/settings.py`; dejar las tres variables Auth0 vacías en `.env.example` y confirmar que `.gitignore` excluya `.env`, sin abrirlo ni modificarlo.

**Checkpoint — Grupo 1**: revisar dependencias y configuración; commit sugerido: `chore(auth): preparar configuración Django y Auth0`.

---

## Fase 2: Base de pruebas compartida

**Propósito**: permitir pruebas aisladas de todos los flujos sin credenciales ni tráfico real.

- [X] T004 Crear `FakeAuth0Service` configurable en `consultas/tests/fakes.py`, con resultados simulados para autorización, callback, errores, cancelación y cierre de sesión; el doble no debe hacer solicitudes HTTP ni imprimir tokens o secretos.

**Checkpoint — Grupo 2**: revisar el doble de Auth0 y sus límites; commit sugerido: `test(auth): agregar doble aislado de Auth0`.

---

## Fase 3: Historia 1 — Iniciar y cerrar sesión para consultar (Prioridad: P1)

**Objetivo**: autenticar con Auth0, establecer una sesión Django y permitir consultas solo tras validar la identidad y completar el perfil mínimo.

**Prueba independiente**: usando `FakeAuth0Service`, comprobar login/callback correctos y fallidos, perfil inicial de suscriptor, acceso protegido, rechazo antes de invocar Gemini para personas no autenticadas y cierre efectivo de la sesión.

### Pruebas de Historia 1 — escribir antes de implementar

- [X] T005 [P] [US1] Escribir pruebas del adaptador OIDC para firma, `iss`, `aud`, `exp`, `state` y `nonce`, usando JWT/JWKS locales y transporte HTTP simulado en `consultas/tests/test_auth_service.py`.
- [X] T006 [P] [US1] Escribir pruebas de alta/vinculación de identidad, callback, cancelación, errores del proveedor, sesión, cierre, perfil incompleto y logs sin tokens/claims/secretos usando `FakeAuth0Service` en `consultas/tests/test_auth.py`; comprobar también que la migración inicial conserva conversaciones antiguas con `owner=NULL` y mantiene temporalmente `session_key`.
- [X] T007 [P] [US1] Escribir pruebas de acceso anónimo a la página y `POST /api/consultas/`, exigiendo redirección o JSON `401`/`403` según contrato y verificando que el servicio de IA no se invoque, en `consultas/tests/test_auth_access.py`.

### Implementación de Historia 1

- [X] T008 [US1] Implementar `ExternalIdentity`, los permisos `consultas.use_consultas` y `consultas.manage_accounts`, y la inicialización idempotente de grupos suscriptor/administrador mediante `post_migrate` en `consultas/models.py`, `consultas/apps.py` y `consultas/migrations/0002_user_ownership.py`; seguir `data-model.md` para `ExternalIdentity.id`, `ExternalIdentity.user_id`, `ExternalIdentity.issuer`, `ExternalIdentity.subject`, `ExternalIdentity.name`, `ExternalIdentity.institution`, `ExternalIdentity.created_at`, `ExternalIdentity.updated_at` y la unicidad de `ExternalIdentity.(issuer, subject)`. Añadir `Conversation.owner_id` nullable para conservar las conversaciones antiguas sin asignarlas; mantener temporalmente `session_key` hasta la Historia 3.
- [X] T009 [US1] Implementar la interfaz sustituible del proveedor y `Auth0OIDCService` en `consultas/services/base.py` y `consultas/services/auth0.py`, usando discovery de Auth0 y Authlib para intercambio del código y validación de firma/JWKS, `iss`, `aud`, `exp`, `state` y `nonce`; rechazar respuestas sin nonce válido y no guardar tokens.
- [X] T010 [US1] Implementar `/login/`, `/callback/`, `/logout/` y el endpoint de perfil autenticado conforme a `contracts/openapi.yaml` en `consultas/auth_views.py`, `consultas/urls.py` y `config/urls.py`; crear o recuperar la cuenta solo desde `(issuer, subject)` verificados, iniciar sesión con Django y asignar el grupo suscriptor. Aplicar `data-model.md` a `Usuario Django.id`, `Usuario Django.username`, `Usuario Django.password`, `Usuario Django.is_active`, `Usuario Django.is_staff`, `Usuario Django.groups`, `ExternalIdentity.issuer` y `ExternalIdentity.subject`; la contraseña debe quedar inutilizable y los tokens no deben persistirse. Registrar solo el resultado y código del evento, nunca tokens, secretos, claims completos ni consultas.
- [X] T011 [US1] Proteger la página y `POST /api/consultas/` en `consultas/views.py`: validar usuario autenticado/activo y permiso antes de consultar o llamar a Gemini; devolver JSON `401`/`403` para la API, redirigir a login desde HTML y conservar CSRF.
- [X] T012 [US1] Añadir enlaces de login y formulario CSRF de logout a `consultas/templates/consultas/index.html`, y crear el formulario accesible de perfil y su consumo JSON con `fetch` en `consultas/templates/consultas/perfil.html` y `consultas/static/consultas/perfil.js`; conectarlos al endpoint de perfil de T010 y presentar los campos `ExternalIdentity.name` y `ExternalIdentity.institution` definidos en `data-model.md`, sin duplicar la persistencia en JavaScript.

**Checkpoint — Grupo 3**: revisar y demostrar la historia con el doble, sin Auth0 real; commit sugerido: `feat(auth): habilitar inicio de sesión OIDC y acceso protegido`.

---

## Fase 4: Historia 2 — Usar las funciones permitidas por el rol (Prioridad: P1)

**Objetivo**: distinguir suscriptor y administrador, permitir administración de cuentas a quien corresponda y aplicar cambios de permisos en la siguiente solicitud.

**Prueba independiente**: comprobar que el suscriptor consulta, pero no administra; el administrador activa cuentas y asigna/revoca roles a otras personas, pero no puede elevarse a sí mismo; cuentas inactivas o sin permiso reciben denegación.

### Pruebas de Historia 2 — escribir antes de implementar

- [X] T013 [P] [US2] Escribir pruebas de permisos para suscriptor, administrador, cuenta inactiva, cuenta sin rol y revocación efectiva en la siguiente solicitud en `consultas/tests/test_permissions.py`.
- [X] T014 [P] [US2] Escribir pruebas de administración de usuarios/grupos, activación/desactivación, asignación de roles, protección CSRF y prevención de autoasignación administrativa en `consultas/tests/test_admin.py` y `consultas/tests/test_provision_admin.py`.

### Implementación de Historia 2

- [X] T015 [US2] Personalizar el área de Django Admin para que solo administradores activos con `consultas.manage_accounts` puedan activar cuentas y asignar/revocar grupos, y para impedir cambios de rol propios, en `consultas/admin.py`; aplicar las reglas de `data-model.md` para `Usuario Django.is_active`, `Usuario Django.is_staff`, `Usuario Django.groups` y los grupos/permissions `usuario_suscriptor` y `administrador`. No registrar conversaciones en el admin.
- [X] T016 [US2] Implementar `provision_auth0_admin` en `consultas/management/commands/provision_auth0_admin.py` para que una persona operadora confiable habilite como administrador una identidad externa ya vinculada, identificada por su `sub`; no crear superusuarios, contraseñas locales ni una ruta de autoasignación.

**Checkpoint — Grupo 4**: revisar matriz de permisos y cambios de rol; commit sugerido: `feat(auth): gestionar roles y cuentas con permisos Django`.

---

## Fase 5: Historia 3 — Mantener privadas las conversaciones propias (Prioridad: P1)

**Objetivo**: vincular las conversaciones a la cuenta autenticada y bloquear lecturas o seguimientos ajenos, incluso para administradores o personas de la misma institución.

**Prueba independiente**: con dos usuarios y un administrador, comprobar que cada cual solo puede continuar sus propias conversaciones; solicitudes ajenas, huérfanas o vencidas no revelan contenido ni llaman al servicio de IA.

### Pruebas de Historia 3 — escribir antes de implementar

- [X] T017 [P] [US3] Escribir pruebas de creación, seguimiento y aislamiento de conversaciones entre dos usuarios y un administrador, incluyendo denegación anterior a Gemini y respuesta indistinguible para ID ajeno/inexistente, en `consultas/tests/test_ownership.py`.
- [X] T018 [P] [US3] Escribir pruebas de migración desde la propiedad por sesión: conservar filas anónimas con `owner=NULL`, no reasignarlas y eliminar `session_key` solo al completar el cambio, en `consultas/tests/test_migrations.py`.

### Implementación de Historia 3

- [X] T019 [US3] Completar el modelo de propiedad en `consultas/models.py` y generar `consultas/migrations/0003_finalize_user_ownership.py`: quitar `session_key`, conservar las filas antiguas sin dueño y exigir `owner_id` en toda conversación nueva; seguir `data-model.md` para `Conversation.id`, `Conversation.owner_id`, `Conversation.created_at`, `Conversation.updated_at` y `Conversation.expires_at`.
- [X] T020 [US3] Cambiar creación, carga del contexto y seguimiento en `consultas/views.py` para filtrar siempre por `owner=request.user`, asociar nuevas conversaciones al usuario activo y devolver `404` sin contenido para ajenas, huérfanas o vencidas; mantener la secuencia de mensajes y la persistencia solo tras una respuesta válida.

**Checkpoint — Grupo 5**: revisar migración y aislamiento de suscriptor y administrador; commit sugerido: `feat(consultas): vincular conversaciones a su propietario autenticado`.

---

## Fase 6: Cierre, guía y validación manual

**Propósito**: integrar historias, actualizar la guía y dejar la comprobación real del proveedor como último paso.

- [X] T021 Ejecutar la suite automatizada completa con Auth0 simulado, `PYTHON_DOTENV_DISABLED=1` y valores sintéticos en `consultas/tests/`; confirmar que las pruebas no contactan Auth0/Gemini ni imprimen o necesitan secretos reales.
- [X] T022 Actualizar `specs/002-user-auth-access/quickstart.md` para que coincidan rutas, callback, roles, bootstrap, pruebas y límites de datos con la implementación; no agregar credenciales ni ejemplos de valores secretos.
- [X] T023 Validar manualmente el flujo completo con una cuenta real de Auth0 y el callback `http://127.0.0.1:8000/callback/`, siguiendo `specs/002-user-auth-access/quickstart.md`: alta, perfil, login, página protegida, logout y denegación posterior. No enviar consultas a Gemini durante esta validación ni mostrar/registrar credenciales, códigos o tokens; anotar únicamente el resultado sin datos personales en `specs/002-user-auth-access/quickstart.md`.

**Checkpoint — Grupo 6**: revisar el resultado manual y la guía sin secretos; commit sugerido: `docs(auth): registrar validación local de Auth0`.

## Dependencias y orden de ejecución

### Dependencias entre fases

- **Preparación (Fase 1)**: independiente; las pruebas de configuración preceden cambios de dependencias/configuración.
- **Base de pruebas (Fase 2)**: depende de la preparación y precede las pruebas de historias que usan el doble Auth0.
- **Historia 1 (Fase 3)**: depende de Fases 1 y 2; habilita identidad local, sesión y consultas autenticadas.
- **Historia 2 (Fase 4)**: depende de Historia 1 para gestionar usuarios autenticados.
- **Historia 3 (Fase 5)**: depende de Historia 1 para la identidad propietaria y de Historia 2 para verificar que el administrador tampoco elude el aislamiento.
- **Cierre (Fase 6)**: depende de las tres historias; la validación con Auth0 real es la última tarea.

### Orden dentro de cada historia

- Completar y revisar todas las pruebas de la historia antes de sus cambios de producción.
- En Historia 1, implementar modelo/permisos antes del adaptador y de las vistas; proteger rutas antes de terminar la interfaz.
- En Historia 3, probar la migración y el aislamiento antes de quitar `session_key` o modificar la persistencia.
- Nunca permitir tráfico real a Auth0/Gemini en la suite automatizada.

## Oportunidades de paralelismo

- **Preparación**: T002 y T003 pueden avanzar en paralelo después de T001 porque afectan archivos distintos.
- **Historia 1**: T005, T006 y T007 pueden prepararse en paralelo una vez que exista T004; las pruebas preceden a T008–T012.
- **Historia 2**: T013 y T014 pueden escribirse en paralelo; las implementaciones T015 y T016 son archivos distintos, pero deben integrarse y probarse en serie antes del checkpoint.
- **Historia 3**: T017 y T018 pueden escribirse en paralelo; T019 debe preceder a T020.
- Las historias no son paralelas: US2/US3 dependen de la identidad y sesión creadas en US1, y US3 valida además el aislamiento del administrador.

### Ejemplos de ejecución paralela por historia

```text
US1, después de T004: T005 (pruebas OIDC), T006 (pruebas de sesión/perfil) y
T007 (pruebas de acceso) pueden escribirse en paralelo; luego implementar T008–T012 en orden.

US2: T013 (pruebas de permisos) y T014 (pruebas de administración) pueden escribirse
en paralelo; luego implementar T015 y T016.

US3: T017 (pruebas de aislamiento) y T018 (pruebas de migración) pueden escribirse
en paralelo; luego implementar T019 antes de T020.
```

## Estrategia de implementación

### MVP

1. Completar preparación y doble de pruebas.
2. Terminar US1 para probar login Auth0 simulado, sesión Django y acceso protegido.
3. Validar US1 independientemente y detenerse en el checkpoint del Grupo 3.
4. No habilitar producción con conversaciones reales hasta completar US2/US3 y verificar cifrado en reposo, HTTPS y revisión de logs.

### Entrega incremental

1. Fases 1–2: configuración aislada y doble de Auth0.
2. Fase 3: autenticación y acceso protegido.
3. Fase 4: roles y gestión de cuentas.
4. Fase 5: propiedad de conversaciones y migración.
5. Fase 6: suite completa, guía y validación manual Auth0 real.

La validación manual real queda al final y no reemplaza las pruebas automatizadas.
