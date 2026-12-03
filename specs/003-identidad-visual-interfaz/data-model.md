# Modelo de datos: Identidad visual y maquetación de la interfaz

## Decisión de persistencia

Esta funcionalidad no introduce entidades, campos, migraciones ni almacenamiento de preferencias. Los colores, recursos de marca y tipografías son archivos estáticos. Los estados de espera, éxito y error son temporales y solo describen lo que la interfaz ya está mostrando.

## Datos existentes presentados

| Elemento | Información que presenta | Restricciones que se conservan |
|---|---|---|
| Cuenta autenticada | Navegación y controles que ya están disponibles para la sesión | Se mantienen los permisos y las reglas de autenticación existentes; el diseño no otorga acceso. |
| Perfil de identidad externa | Nombre e institución del perfil autenticado | Se muestran los datos de la identidad actual; no se agregan campos ni se cambia su persistencia. |
| Conversación activa | Intervenciones existentes en el orden de la conversación | Solo se representa la conversación que ya tiene la interfaz; no se agregan consultas para descubrir conversaciones ajenas o anteriores. |
| Mensaje | Rol y contenido de cada intervención | Se conserva el orden y el contenido; los cambios se limitan a su presentación visual. |

## Estados transitorios de interfaz

La consulta y el perfil ya presentan textos de estado. Se añade únicamente una señal de presentación para distinguir los estados existentes:

- **Espera**: la operación se inició y aún no termina.
- **Espera prolongada**: se muestra el aviso prolongado que ya existe para una consulta.
- **Éxito**: la operación actual terminó correctamente.
- **Error**: la operación actual no pudo completarse y se conserva la acción de reintento disponible.

Estos estados no se guardan en la base de datos ni cambian el flujo de las operaciones.
