<!--
Sync Impact Report
- Version change: ninguna (plantilla sin versión) -> 1.0.0
- Modified principles: ninguna; se creó la constitución inicial
- Added sections: Principios fundamentales; Restricciones adicionales; Flujo de desarrollo
- Removed sections: ninguna
- Follow-up TODOs: Confirmar la fecha original de ratificación
-->

# Tiza.ia Constitution

## Core Principles

### I. Stack Tecnológico Python y Django
El proyecto DEBE implementarse con Python 3.12 o superior y Django. Todas las librerías, frameworks,
entornos de desarrollo y bases de datos seleccionados DEBEN tener licencia gratuita o una
capa gratuita funcional. No se permite introducir costos de licenciamiento antes del despliegue
comercial. Esta regla satisface RNF-07 y mantiene compatible la evolución del producto con
las herramientas disponibles del equipo.

### II. Identidad Delegada y Sin Secretos en Texto Plano
Tiza.ia NO DEBE almacenar contraseñas en texto plano ni implementar credenciales propias cuando
pueda delegarse la identidad. La identidad DEBE delegarse a Auth0 mediante OAuth 2.0.
Los secretos, claves de API y demás credenciales DEBEN residir únicamente en variables de
entorno cargadas desde `.env`, y nunca en el código fuente ni en Git. Estas reglas satisfacen
RNF-01 y RNF-02.

### III. Aislamiento de Datos y Exclusión de Datos Bancarios
El sistema NO DEBE almacenar números de tarjeta ni datos bancarios sensibles. El procesamiento
de pagos DEBE delegarse a proveedores externos y utilizar sus canales cifrados. Además, cada
usuario solo DEBE poder acceder a sus propias consultas, archivos e institución; todo acceso
DEBE validar la propiedad o autorización efectiva del recurso. Estas reglas satisfacen RNF-03
y RNF-04.

### IV. API REST JSON con Arquitectura por Capas
La comunicación entre cliente, servidor y servicios externos DEBE realizarse mediante API REST
con cuerpos y respuestas JSON. El código DEBE organizarse en capas con responsabilidades
claras y desacopladas, siguiendo patrones MVC o equivalentes, sin acoplamiento fuerte ni código
espagueti. Estas reglas satisfacen RNF-05 y RNF-06.

### V. Pruebas Obligatorias para Cada Funcionalidad
Cada funcionalidad nueva o modificada DEBE incluir pruebas automatizadas que validen el
comportamiento esperado. Las pruebas de contratos HTTP y los flujos de seguridad que estén
afectados DEBEN incluirse además de las pruebas unitarias pertinentes. Ninguna funcionalidad
DEBE considerarse completa sin pruebas ejecutables y reproducibles.

## Restricciones adicionales
- El uso de servicios externos DEBE mantenerse limitado a proveedores compatibles con el
  presupuesto gratuito o free-tier del proyecto.
- Los datos personales y contenidos jurídicos sensibles DEBEN protegerse mediante cifrado,
  control de acceso y registros sujetos a revisión de seguridad.
- Toda interfaz o integración DEBE conservar la trazabilidad con los requerimientos RNF
  identificados en `docs/00-requerimientos-y-stack.md`.

## Flujo de desarrollo
- Toda especificación DEBE derivar requisitos medibles y casos de aceptación verificables.
- Los cambios de arquitectura o dependencias DEBEN documentarse y justificarse en el plan
  correspondiente antes de implementar.
- Cada propuesta DEBE pasar revisión de cumplimiento constitucional; las contradicciones entre
  una implementación y esta constitución DEBEN bloquear la aprobación hasta resolverse.
- Las pruebas constituyen una puerta obligatoria de calidad antes de considerar terminado un
  incremento funcional.

## Governance
Esta constitución gobierna todos los requisitos, planes y tareas del proyecto Tiza.ia. Cualquier
enmienda DEBE documentarse, aprobarse explícitamente y actualizar el número de versión. Los
principios existentes no pueden diluirse mediante reinterpretación o por omisión de revisión.

- Las adiciones de principios o cambios materiales requieren incremento **MAJOR** o **MINOR**
  según introduzcan nuevas reglas incompatibles o amplíen de forma sustancial la gobernanza.
- Las aclaraciones no semánticas requieren incremento **PATCH**.
- Toda revisión DEBE verificar las cinco obligaciones principales: stack gratuito, identidad
  Auth0, prohibición de datos financieros, aislamiento por usuario y cobertura de pruebas.
- La conformidad DEBE revisarse en `/speckit-analyze` y antes de `/speckit-implement`.

**Version**: 1.0.0 | **Ratified**: 2026-12-02 | **Last Amended**: 2026-12-02
