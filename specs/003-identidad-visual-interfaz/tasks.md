# Tareas: Identidad visual y maquetación de la interfaz

**Entrada**: Diseño de `specs/003-identidad-visual-interfaz/` (`plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/ui.md` y `quickstart.md`).

**Organización**: cuatro grupos grandes para revisión incremental. Las pruebas Django se escriben antes de cada implementación; no se cambia la lógica del backend ni se agregan dependencias.

---

## Fase 1: Base de estilos y fuentes — Grupo 1

**Propósito**: preparar y validar la paleta, los archivos de fuente locales y la única hoja de estilos.

**Prueba independiente**: las pruebas Django localizan los recursos de fuente y la hoja de estilos, confirman licencia y uso local y comprueban las variables principales de color sin referencias a proveedores externos.

- [X] T001 Escribir primero pruebas Django para comprobar en `consultas/tests/test_visual_identity.py` que existe una sola hoja de estilos, que define las variables de paleta requeridas, que las dos familias se cargan desde recursos locales y que los archivos de fuente incluyen sus licencias OFL; estas pruebas deben fallar antes de agregar los recursos.
- [X] T002 Obtener de las fuentes oficiales Poppins y DM Sans con cobertura de caracteres latinos para español, y guardar los archivos y el `OFL.txt` correspondiente en `consultas/static/consultas/fonts/poppins/` y `consultas/static/consultas/fonts/dm-sans/`, sin añadir enlaces de carga externa ni dependencias.
- [X] T003 Crear `consultas/static/consultas/styles.css` como única hoja de estilos, con variables para `#0F7B63`, `#17382A`, `#9CC9B9`, `#F2C14E` y `#FFFFFF`; definir las fuentes locales, estilos globales, contraste, foco visible y reglas base adaptables, reservando el dorado para decoración cuando no alcance contraste de texto.

**Checkpoint — Grupo 1**: revisar fuentes, licencias y base de estilos antes de continuar.

---

## Fase 2: Plantilla base con cabecera y logo — Grupo 2

**Propósito**: compartir cabecera, navegación, hoja de estilos y logo sin alterar las interacciones existentes.

**Prueba independiente**: las páginas de consulta y perfil se renderizan con la plantilla base y contienen referencias locales al logo y a la hoja de estilos; los recursos estáticos se pueden localizar.

- [X] T004 Escribir pruebas Django en `consultas/tests/test_visual_identity.py` que comprueben que las respuestas de `/` y `/cuenta/perfil/` usan `consultas/base.html`, incluyen la cabecera con navegación y logo, y enlazan `styles.css`; comprobar también que el logo se encuentra en los archivos estáticos.
- [X] T005 Copiar `assets/tiza_logo.jpeg` sin editar el original a `consultas/static/consultas/images/tiza_logo.jpeg`, crear `consultas/templates/consultas/base.html` con cabecera, navegación y enlace a `styles.css`, y adaptar `consultas/templates/consultas/index.html` y `consultas/templates/consultas/perfil.html` para que extiendan la base conservando formularios, CSRF, IDs, enlaces y scripts existentes.

**Checkpoint — Grupo 2**: revisar la herencia de plantillas y la presentación del logo original sobre su contenedor claro.

---

## Fase 3: Historia 1 — Consulta e historial activo (Prioridad: P1)

**Objetivo**: aplicar la distribución visual al área central de consulta y al historial de la conversación activa.

**Prueba independiente**: con Django, comprobar que la consulta conserva su campo, botón, aviso de privacidad y mensajes, y que el HTML expone una estructura clara para consulta e historial.

### Pruebas de Historia 1 — escribir antes de implementar

- [X] T006 [US1] Añadir pruebas en `consultas/tests/test_visual_identity.py` para verificar la estructura semántica del área central de consulta y el panel de mensajes de la conversación activa, incluyendo que se conservan el formulario, el botón de envío y el aviso de privacidad.

### Implementación de Historia 1

- [X] T007 [US1] Adaptar `consultas/templates/consultas/index.html` y `consultas/static/consultas/styles.css` para presentar la consulta central junto al historial en computador y apilar ambos en celular; conservar los IDs, el orden de mensajes, el texto ingresado, el formulario CSRF y el comportamiento actual de `consultas/static/consultas/app.js`.

**Checkpoint — Historia 1**: verificar de forma independiente la consulta y el historial activo en la estructura renderizada.

---

## Fase 4: Historia 2 — Acceso y perfil coherentes (Prioridad: P2)

**Objetivo**: presentar el perfil y las acciones locales de acceso con la identidad visual compartida, sin alterar autenticación ni permisos.

**Prueba independiente**: comprobar que el perfil autenticado muestra sus datos y navegación existentes dentro de la plantilla base, y que el enlace de inicio de sesión conserva su flujo de redirección actual.

### Pruebas de Historia 2 — escribir antes de implementar

- [X] T008 [US2] Añadir pruebas en `consultas/tests/test_visual_identity.py` para verificar que el perfil presenta nombre e institución en la estructura visual común, mantiene su formulario y enlace de regreso, y conserva las acciones locales de cuenta sin cambiar la ruta de inicio de sesión.

### Implementación de Historia 2

- [X] T009 [US2] Adaptar `consultas/templates/consultas/perfil.html` y `consultas/static/consultas/styles.css` para presentar los campos, el guardado y la navegación del perfil con la cabecera compartida y diseño adaptable; conservar los nombres de campo, CSRF, IDs y el comportamiento de `consultas/static/consultas/perfil.js`.

**Checkpoint — Historia 2**: verificar el perfil y la navegación local; la pantalla alojada por el proveedor externo permanece fuera del control de estas plantillas.

---

## Fase 5: Historia 3 — Estados de espera y error (Prioridad: P2)

**Objetivo**: distinguir visualmente los estados existentes de espera, espera prolongada, éxito y error sin cambiar su contenido ni su comportamiento.

**Prueba independiente**: comprobar que las áreas de estado existentes pueden distinguir sus estados visuales y que se mantienen el texto, los tiempos, los reintentos y las solicitudes actuales.

### Pruebas de Historia 3 — escribir antes de implementar

- [X] T010 [US3] Añadir pruebas Django en `consultas/tests/test_visual_identity.py` que comprueben las áreas de estado de consulta y perfil, y verifiquen que `consultas/static/consultas/app.js` y `consultas/static/consultas/perfil.js` identifican los estados visuales existentes sin alterar rutas o solicitudes.

### Implementación de Historia 3

- [X] T011 [US3] Actualizar `consultas/static/consultas/app.js`, `consultas/static/consultas/perfil.js` y `consultas/static/consultas/styles.css` para marcar y distinguir visualmente espera, espera prolongada, éxito y error; conservar los mensajes, el temporizador, las solicitudes, CSRF, el texto de consulta ante fallos y los reintentos existentes.

**Checkpoint — Grupo 3**: revisar la aplicación completa en consulta, perfil y estados de interfaz antes del cierre.

---

## Fase 6: Cierre — Grupo 4

**Propósito**: comprobar regresiones y validar visualmente el resultado en computador y celular.

- [X] T012 Ejecutar la suite completa con `python manage.py test` desde `manage.py`, usando `PYTHON_DOTENV_DISABLED=1` y valores sintéticos de prueba; confirmar que pasan las pruebas existentes y las de `consultas/tests/test_visual_identity.py`, sin contactar Auth0 ni Gemini.
- [X] T013 Realizar como última tarea la revisión visual manual en computador y celular conforme a `specs/003-identidad-visual-interfaz/quickstart.md`: comprobar anchos de 1280 px y 360 px, contraste, foco por teclado, logo, fuentes locales, distribución de consulta e historial y estados de espera/error; registrar el resultado en `specs/003-identidad-visual-interfaz/quickstart.md` sin datos personales.

**Checkpoint — Grupo 4**: cerrar la revisión solo después de completar la suite y la comprobación visual en ambos tamaños.

## Dependencias y orden de ejecución

### Dependencias entre grupos y fases

- **Grupo 1 (Fase 1)**: T001 precede a la obtención de fuentes y estilos; T002 precede a T003 porque la hoja referencia los archivos locales.
- **Grupo 2 (Fase 2)**: depende de los recursos CSS de T003; T004 precede a T005.
- **US1 (Fase 3)**: depende de la plantilla compartida; T006 precede a T007.
- **US2 (Fase 4)**: depende de la plantilla compartida; T008 precede a T009.
- **US3 (Fase 5)**: depende de la hoja de estilos y las páginas existentes; T010 precede a T011.
- **Grupo 4 (Fase 6)**: T012 depende de las tres historias; T013 es la tarea final y depende de la suite completa.

### Orden de historias

- **US1 (P1)**: consulta e historial activo; MVP visual tras los Grupos 1 y 2.
- **US2 (P2)**: perfil y acceso local; conserva el proveedor externo y las reglas actuales.
- **US3 (P2)**: estados visuales de los mensajes existentes.
- Las historias no cambian datos ni comportamiento del servidor. Se ejecutan en orden porque comparten `consultas/tests/test_page.py` y `consultas/static/consultas/styles.css`.

### Oportunidades de paralelismo

- No hay tareas marcadas `[P]`: las pruebas y sus implementaciones se ejecutan en orden, y los cambios de historias distintas comparten archivos de prueba y estilos.
- T002 y T003 son secuenciales porque los nombres y rutas de los archivos de fuente determinan las referencias de `styles.css`.

## Estrategia de implementación

### MVP

1. Completar el Grupo 1 (pruebas, fuentes locales y estilos base).
2. Completar el Grupo 2 (plantilla base, cabecera y logo).
3. Completar US1 (T006–T007) y validar la consulta con su historial activo.

### Entrega incremental

1. Grupo 1: base de estilos y fuentes.
2. Grupo 2: plantilla compartida, cabecera y logo.
3. Grupo 3: US1, US2 y US3 en orden, escribiendo pruebas antes de implementar cada parte.
4. Grupo 4: suite completa y revisión visual manual final en computador y celular.

## Resumen de pruebas independientes

- **US1**: Django verifica el formulario, el envío, el aviso y la estructura del historial; la adaptación visual se confirma en la revisión manual.
- **US2**: Django verifica el uso de la base, los datos del perfil, el guardado y la navegación; el flujo de inicio de sesión conserva su redirección actual.
- **US3**: Django verifica las áreas de estado y los marcadores de presentación en los scripts existentes; la revisión manual confirma su distinción visual y legibilidad.

## Validación del formato

Todas las tareas usan casilla, ID secuencial, etiqueta de historia cuando corresponde y rutas de archivo concretas. No se marcan tareas como paralelizables porque los pasos comparten archivos y tienen dependencias TDD.
