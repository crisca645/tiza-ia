# Guía rápida: Validación de identidad visual

Esta guía valida que las páginas existentes compartan la plantilla base, los recursos estáticos y la presentación adaptable. No requiere contacto con servicios externos ni inspeccionar `.env`.

## Requisitos previos

- Entorno Python del proyecto y dependencias ya instaladas.
- Variables de entorno sintéticas de prueba para las opciones requeridas por Django.
- Desactivar la carga de `.env` en el proceso de prueba con `PYTHON_DOTENV_DISABLED=1`.

## Pruebas de páginas

Desde la raíz del proyecto y con el entorno sintético ya preparado:

```powershell
python manage.py test consultas.tests.test_page
```

**Resultado esperado**: las pruebas de la página de consulta y del perfil pasan, verificando el uso de la plantilla base, las referencias al logo y a la hoja de estilos locales y la conservación de los formularios y scripts existentes.

## Regresión completa

```powershell
python manage.py test
```

**Resultado esperado**: la suite completa pasa con las dependencias externas sustituidas por dobles de prueba; no se contacta al proveedor de identidad ni al servicio de IA.

## Revisión visual manual

1. Inicia el servidor con el entorno de prueba configurado y abre la consulta y el perfil.
2. Revisa la presentación en anchos de 360 px y 1280 px.
3. Confirma la cabecera, el contenedor claro del logo, la paleta, las fuentes locales, el historial y los estados de espera/error.
4. Navega con teclado y verifica que el foco de botones y campos sea visible.
5. Comprueba que no haya solicitudes de navegador a servicios de fuentes externos y que las operaciones sigan funcionando igual.

No uses cuentas reales, datos personales ni consultas jurídicas sensibles en esta revisión.

## Registro de revisión visual manual (2026-12-03)
- Revisada la página de consulta en computador y en vista de celular: logo, colores, tipografías, cabecera y panel de historial se ven legibles. Resultado: aprobada.
