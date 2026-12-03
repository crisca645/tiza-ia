# Tareas: Protección criptográfica de la información

## Convenciones y alcance

- Las pruebas y revisiones automatizadas usan valores sintéticos propios; no leen `.env`, no llaman a Gemini ni requieren la cuenta real del usuario.
- Cada prueba establece los valores necesarios mediante `override_settings`; las pruebas que comprueban la carga del entorno usan además un proceso aislado con variables sintéticas y `PYTHON_DOTENV_DISABLED=1`.
- No se ejecutan migraciones sobre la base de desarrollo durante las fases automatizadas. La clave real y las acciones contra esa base quedan reservadas al usuario en las últimas tareas.
- Toda respuesta o registro de error debe excluir el contenido de mensajes, datos institucionales, claves y tokens.

## Fase 1: Preparación

**Objetivo:** habilitar la configuración necesaria sin incorporar secretos al código ni al repositorio.

- [X] T001 [P] Añadir en `consultas/tests/test_encryption_settings.py` pruebas para comprobar la lectura de `ENCRYPTION_KEY`, `ENCRYPTION_OLD_KEYS` y `DJANGO_HTTPS_ENABLED` desde variables sintéticas; aislar cada caso con `override_settings` y, al verificar la carga del entorno, usar un proceso de prueba con `PYTHON_DOTENV_DISABLED=1`.
- [X] T002 Incorporar `cryptography>=45,<52` a `requirements.txt`; definir en `config/settings.py` la lectura de `ENCRYPTION_KEY`, `ENCRYPTION_OLD_KEYS` y `DJANGO_HTTPS_ENABLED`, y agregar esas variables vacías o apagadas a `.env.example`, sin leer ni modificar `.env`.

## Fase 2: Base de pruebas

**Objetivo:** asegurar que la suite existente pueda crear y consultar datos sensibles usando claves efímeras.

- [X] T003 Crear `consultas/tests/crypto_test_settings.py` con un helper que aplique valores criptográficos efímeros mediante `override_settings`, y adaptar las pruebas que crean o leen mensajes e identidades en `consultas/tests/test_api.py`, `test_auth_access.py`, `test_auth.py`, `test_cleanup.py`, `test_migrations.py`, `test_models.py`, `test_admin.py`, `test_ownership.py`, `test_permissions.py`, `test_provision_admin.py`, `test_page.py` y `test_visual_identity.py`; fijar también valores sintéticos de configuración en `consultas/tests/test_auth_settings.py`.

## Fase 3: US1 — Recuperación autorizada y segura de datos (P1)

**Objetivo:** cifrar los campos sensibles al almacenarlos y permitir que la aplicación los recupere solo en el contexto autorizado del usuario.

**Criterios de prueba independientes:** pruebas Django demuestran que los valores de la base de datos no contienen el texto original, que el acceso permitido recupera el texto, que otro usuario no puede leerlo, y que una clave ausente o una falla criptográfica no produce almacenamiento en claro ni expone secretos o datos sensibles.

- [X] T004 [P] [US1] Añadir en `consultas/tests/test_encryption.py` pruebas del servicio para cifrado y descifrado autenticados, alteración del texto cifrado, clave inválida o ausente, compatibilidad de claves antiguas de solo lectura y cifrado nuevo únicamente con la clave activa; usar claves efímeras bajo `override_settings`.
- [X] T005 [US1] Implementar `consultas/services/encryption.py` con `cryptography` Fernet y `MultiFernet`, lectura de la clave activa y las claves antiguas desde configuración, y errores controlados que no incluyan claves, texto plano ni tokens.
- [X] T006 [P] [US1] Añadir en `consultas/tests/test_encrypted_fields.py` pruebas de persistencia que comparen el contenido almacenado en la base con valores centinela, validen recuperación ORM, rechacen escrituras cuando falte la clave y cubran límites de entrada del perfil; aislar cada caso con `override_settings`.
- [X] T007 [US1] Implementar los campos cifrados y actualizar `consultas/models.py` y las migraciones de esquema requeridas; aplicar las restricciones canónicas de `specs/004-proteccion-criptografica/data-model.md` a `Message.content`, `ExternalIdentity.name` y `ExternalIdentity.institution`, conservando para los campos de perfil el límite de 200 caracteres en claro y ampliando el almacenamiento para el texto cifrado.
- [X] T008 [P] [US1] Añadir en `consultas/tests/test_encryption_views.py` pruebas de la API y el perfil para recuperación solo del propietario, rechazo de acceso cruzado, error JSON 503 si no se puede cifrar antes de invocar el servicio de IA, y errores o registros sin texto sensible; fijar el servicio de IA falso y los ajustes criptográficos con `override_settings`.
- [X] T009 [US1] Actualizar `consultas/views.py` y las vistas de perfil para comprobar la disponibilidad del cifrado antes de procesar o guardar datos, recuperar campos solo tras las verificaciones de autenticación y propiedad existentes, y responder con errores controlados sin registrar contenido sensible ni respuestas crudas de proveedores.

## Fase 4: US2 — Protección de los datos existentes y rotación (P1)

**Objetivo:** cifrar los registros heredados de forma reversible con las claves autorizadas y permitir su rotación sin dejar datos en claro.

**Criterios de prueba independientes:** pruebas Django verifican que la migración convierte los registros preexistentes, que una reversión solo es posible con las claves necesarias, que una falla no deja una migración parcial y que la rotación vuelve a cifrar con la clave activa mientras conserva la recuperación de datos.

- [X] T010 [P] [US2] Añadir en `consultas/tests/test_encryption_migrations.py` pruebas de migración hacia delante y atrás para mensajes y perfiles heredados, incluyendo ausencia de clave, reversibilidad con claves y atomicidad ante error; cada prueba debe crear su base aislada y fijar claves sintéticas mediante `override_settings`.
- [X] T011 [US2] Implementar `consultas/migrations/0004_encrypt_sensitive_data.py`, posterior a `0003_finalize_user_ownership`, para cifrar los registros existentes usando modelos históricos y las claves configuradas; hacer que el retroceso descifre solo con claves válidas y que cualquier error detenga la operación sin guardar datos en claro ni dejar cambios parciales.
- [X] T012 [P] [US2] Añadir en `consultas/tests/test_key_rotation.py` pruebas del comando de rotación que comprueben uso exclusivo de claves sintéticas, reescritura con la clave activa, legibilidad posterior desde la aplicación, ausencia de texto claro en la base y salida sin datos sensibles; usar `override_settings` en cada caso.
- [X] T013 [US2] Implementar `consultas/management/commands/rotate_encryption_keys.py` para rotar los campos sensibles con el servicio compartido, procesar registros de forma segura y emitir únicamente conteos o estado, nunca valores de campos ni claves.

## Fase 5: US3 — Transporte seguro y errores sin datos sensibles (P2)

**Objetivo:** permitir HTTP en desarrollo local y aplicar las protecciones HTTPS cuando se habiliten para producción.

**Criterios de prueba independientes:** pruebas Django comprueban que el entorno local no redirige `http://127.0.0.1:8000`, y que HTTPS habilitado establece redirección, HSTS y cookies seguras sin incluir información sensible en errores o registros.

- [X] T014 [P] [US3] Añadir en `consultas/tests/test_https_settings.py` pruebas de middleware y configuración para desarrollo HTTP y producción HTTPS, incluyendo redirección, HSTS y cookies seguras; fijar `DEBUG`, `DJANGO_HTTPS_ENABLED` y ajustes de seguridad con `override_settings`.
- [X] T015 [US3] Completar `config/settings.py` para activar redirección HTTPS, HSTS y cookies seguras cuando `DJANGO_HTTPS_ENABLED` esté activo, mantenerlos desactivados para desarrollo HTTP y exigir HTTPS cuando `DEBUG=False`; no habilitar certificados ni claves en el código.

## Fase 6: Cierre y documentación

**Objetivo:** documentar operación y riesgos, ejecutar la validación automatizada y dejar las acciones con secretos reales y la base de desarrollo en manos del usuario.

- [X] T016 [P] Actualizar `specs/004-proteccion-criptografica/research.md`, `data-model.md`, `contracts/data-protection.md` y `quickstart.md` para reflejar los campos cifrados, configuración, migración, rotación, HTTPS, errores seguros, límites de búsqueda y el envío de consultas/contexto a Gemini; documentar generación y respaldo de claves, y que perderlas vuelve irrecuperables los datos.
- [X] T017 Ejecutar la suite `python manage.py test` con `PYTHON_DOTENV_DISABLED=1` y valores sintéticos para todas las variables requeridas, revisar automáticamente las pruebas y corregir regresiones; no ejecutar `migrate` sobre la base de desarrollo ni contactar servicios reales.
- [ ] T018 [MANUAL DEL USUARIO] Generar una clave Fernet real, agregarla a `.env` como `ENCRYPTION_KEY` y respaldarla de forma segura fuera del repositorio siguiendo `specs/004-proteccion-criptografica/quickstart.md`; no delegar esta tarea al agente ni mostrar o leer `.env`.
- [ ] T019 [MANUAL DEL USUARIO] Tras confirmar el respaldo de la clave, aplicar `python manage.py migrate` a la base de desarrollo y verificar el resultado de `consultas/migrations/0004_encrypt_sensitive_data.py`; esta operación no debe ejecutarse automáticamente por el agente.
- [ ] T020 [MANUAL DEL USUARIO] Completar la validación visual y funcional de `specs/004-proteccion-criptografica/quickstart.md` en el entorno local: comprobar recuperación autorizada, aislamiento entre usuarios, ausencia de texto legible en la base y uso de HTTP local; no exponer datos sensibles en capturas, salidas ni registros.

## Dependencias y ejecución

- Preparación: T001 → T002 → T003.
- US1: T003 → T004 → T005 → T006 → T007 → T008 → T009.
- US2: US1 → (T010 → T011 y T012 → T013; las dos ramas pueden avanzar en paralelo).
- US3: T003 → T014 → T015. Es independiente de US2 y puede desarrollarse en paralelo después de la base de pruebas, siempre que se respete el orden prueba antes de implementación.
- Cierre: US1, US2 y US3 → T016 → T017 → T018 → T019 → T020.

## Oportunidades de paralelismo

- T004, T006 y T008 son pruebas de archivos distintos, pero deben preceder respectivamente a su implementación.
- Dentro de US2, T010 y T012 pueden prepararse en paralelo; una vez aprobadas, T011 y T013 pueden implementarse en paralelo.
- US3 puede trabajarse tras T003, en paralelo con US2, porque modifica la configuración HTTPS y no la migración ni el comando de rotación.

## Estrategia de entrega

- MVP técnico: completar US1 y su suite para que el almacenamiento y la recuperación autorizada funcionen correctamente. No desplegar con datos heredados hasta completar también la migración de US2.
- Completar US2 antes de migrar la base de desarrollo; completar US3 antes de publicar la aplicación.
- Mantener T018–T020 como pasos exclusivamente manuales del usuario; no ejecutar ni automatizar esas acciones durante la implementación.
